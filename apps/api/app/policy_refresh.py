"""Refresh public policies within a leased job and a durable spend reservation."""
import asyncio
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4, uuid5

from .domain import JobInput
from .providers import PRICE_VERSION, Page, ProviderUnavailable, Providers, Target, confirmed_cost, normalize
from .settings import ProviderSettings


def reviewed_context(page: Page, anchors: tuple[str, ...]) -> Page | None:
    ranges = []
    for anchor in anchors:
        start = page.text.find(anchor)
        if start < 0:
            return None
        ranges.append((max(0, start - 180), min(len(page.text), start + len(anchor) + 180)))
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return Page(page.url, "\n\n".join(page.text[start:end] for start, end in merged), page.fetched_at)


class PolicyRefresh:
    def __init__(self, pool, providers: Providers, limits: ProviderSettings):
        self.pool = pool
        self.providers = providers
        self.limits = limits

    async def query(self, sql: str, params: tuple):
        async with self.pool.connection() as conn:
            cursor = await conn.execute(sql, params)
            return await cursor.fetchall()

    async def refresh(self, job: UUID, fence: int, request: JobInput, rows: list) -> bool:
        targets = await self.query("""
            SELECT t.institution_id,t.role,t.canonical_url,t.language,i.display_name,t.discover_by_host,t.preferred_url,
                   CASE WHEN left(s.canonical_url,length(t.canonical_url))=t.canonical_url THEN d.checked_at END
                     AS discovery_checked_at
            FROM credevia.policy_targets t JOIN credevia.institutions i ON i.id=t.institution_id
            LEFT JOIN credevia.policy_discoveries d USING(institution_id,role,stage)
            LEFT JOIN credevia.source_versions v ON v.id=d.version_id
            LEFT JOIN credevia.sources s ON s.id=v.source_id
            WHERE t.stage=%s AND i.active AND ((t.role='issuer' AND i.id=%s) OR (t.role='recipient' AND i.id=%s))
        """, (request.stage.value, request.source_institution_id, request.destination_institution_id))
        now = datetime.now(timezone.utc)
        def fresh(checked_at):
            return checked_at is not None and now - timedelta(hours=24) <= checked_at <= now

        due = [target for target in targets if not fresh(target["discovery_checked_at"]) and not any(
            row["role"] == target["role"] and row["canonical_url"] == target["canonical_url"]
            and fresh(row["fetched_at"]) for row in rows
        )]
        if not due:
            return False
        async def refresh_due():
            async with asyncio.TaskGroup() as group:
                for target in due:
                    group.create_task(self.refresh_target(job, fence, request, target))

        task = asyncio.create_task(refresh_due())
        try:
            async with asyncio.timeout(38):
                while not task.done():
                    completed, _ = await asyncio.wait({task}, timeout=5)
                    if not completed and not (await self.query(
                        "SELECT credevia.live_job(%s,%s,true) AS ok", (job, fence),
                    ))[0]["ok"]:
                        return True
                await task
        except TimeoutError:
            pass
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        return True

    async def refresh_target(self, job: UUID, fence: int, request: JobInput, row) -> None:
        target = Target(row["display_name"], row["role"], request.stage, row["canonical_url"], row["language"],
                        discover_by_host=row["discover_by_host"], preferred_url=row["preferred_url"])
        claim = uuid4()
        identity = row["institution_id"]
        if not (await self.query("SELECT credevia.claim_policy_refresh(%s,%s,%s,%s,%s,%s) AS ok",
                                 (job, fence, identity, target.role, target.stage.value, claim)))[0]["ok"]:
            return

        async def dispatch(kind, maximum, tokens, send):
            attempt = uuid5(job, f"{identity}:{target.role}:{target.stage.value}:{kind}")
            allowed = await self.query("SELECT credevia.reserve_live_provider(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS ok",
                                       (job, fence, claim, attempt, kind, maximum, PRICE_VERSION,
                                        self.limits.limit_microusd, self.limits.rpm, self.limits.tpm, tokens))
            if not allowed[0]["ok"]:
                raise ProviderUnavailable
            response = await send()
            usage = response.get("usage")
            counts = (None, None)
            if kind == "openai" and isinstance(usage, dict):
                counts = tuple(usage.get(key) for key in ("input_tokens", "output_tokens"))
                if any(type(value) is not int or not 0 <= value <= 1_000_000 for value in counts):
                    counts = (None, None)
            tier = response.get("service_tier")
            await self.query("SELECT credevia.record_live_provider(%s,%s,%s,%s,%s)", (
                attempt, confirmed_cost(kind, response), *counts,
                tier if tier in ("fast", "priority", "default") else None,
            ))
            return response

        if target.discover_by_host:
            try:
                page = await self.providers.discover(target, dispatch)
                if page is None:
                    return
                candidates = await self.providers.extract(target, page, dispatch)
            except ProviderUnavailable:
                return
            quotes = sorted(set(normalize(candidate.passage) for candidate in candidates), key=page.text.index)
            # Preserve source order and keep a bounded excerpt in the private result and share.
            passage = "\n\n".join(quotes[:3])
            if passage and len(passage.encode()) <= 4096:
                await self.query("SELECT credevia.publish_policy_discovery(%s,%s,%s,%s,%s,%s)", (
                    job, fence, claim, page.url, passage, page.fetched_at,
                ))
            return

        reviews = await self.query("""
            SELECT id,anchor,predicates FROM credevia.policy_reviews
            WHERE institution_id=%s AND role=%s AND stage=%s AND canonical_url=%s AND active
            ORDER BY id LIMIT 9
        """, (identity, target.role, target.stage.value, target.canonical_url))
        if not 1 <= len(reviews) <= 8:
            return
        anchors = tuple(normalize(review["anchor"]) for review in reviews)
        try:
            page = await self.providers.discover(target, dispatch)
            if page is None or (context := reviewed_context(page, anchors)) is None:
                return
            candidates = await self.providers.extract(target, context, dispatch, anchors=anchors)
        except ProviderUnavailable:
            return
        matched = set()
        for candidate in candidates:
            passage = normalize(candidate.passage)
            hits = {review["id"] for review, anchor in zip(reviews, anchors, strict=True)
                    if candidate.kind == review["predicates"].get("kind")
                    and candidate.meaning == review["predicates"].get("meaning") and anchor in passage}
            if not hits:
                return
            matched.update(hits)
        if len(matched) != len(reviews):
            return
        await self.query("SELECT credevia.publish_policy_refresh(%s,%s,%s,%s,%s)", (
            job, fence, claim, list(matched), page.fetched_at,
        ))
