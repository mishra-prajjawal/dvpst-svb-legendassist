"""Process one leased job at a time using reviewed PostgreSQL evidence."""
import asyncio
import logging
from datetime import datetime, timezone

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool
from pydantic import ValidationError

from .reporting import Reporter
from .domain import Evidence, JobInput, Outcome, Rule, RuleDetail, resolve, with_discovered_sources
from .policy_refresh import PolicyRefresh
from .providers import canonical_url

LOG = logging.getLogger(__name__)


async def read_rules(pool, request: JobInput):
    async with pool.connection() as conn:
        cursor = await conn.execute("""
            SELECT p.id,v.id AS version_id,s.role,coalesce(r.scope,s.scope) AS scope,s.canonical_url,
                   coalesce(r.passage,v.excerpt) AS excerpt,greatest(v.fetched_at,pv.checked_at) AS fetched_at,
                   v.effective_at,p.predicates,i.display_name,coalesce(t.language,'en') AS language,
                   p.extraction_version='reviewed-live-1' AS live
            FROM credevia.policy_rules p JOIN credevia.source_versions v ON p.source_version_id=v.id
            JOIN credevia.sources s ON s.current_version_id=v.id
            JOIN credevia.institutions i ON i.id=s.institution_id
            LEFT JOIN credevia.policy_reviews r ON r.id=p.id
            LEFT JOIN credevia.policy_verifications pv ON pv.rule_id=p.id
            LEFT JOIN credevia.policy_targets t ON t.institution_id=i.id AND t.role=s.role AND t.stage=p.stage
            WHERE p.stage=%s AND p.review_status='reviewed' AND i.active
              AND ((s.role='issuer' AND i.id=%s) OR (s.role='recipient' AND i.id=%s))
              AND (p.extraction_version<>'reviewed-live-1' OR
                   (r.active AND r.predicates=p.predicates AND r.canonical_url=t.canonical_url
                    AND s.canonical_url=t.canonical_url AND pv.checked_at IS NOT NULL))
            ORDER BY p.id LIMIT 33
        """, (request.stage.value, request.source_institution_id, request.destination_institution_id))
        rows = await cursor.fetchall()
    live_sources = {(row["role"], row["canonical_url"]) for row in rows if row["live"]}
    if len(rows) > 32:
        return rows
    return [row for row in rows if row["live"] or (row["role"], row["canonical_url"]) not in live_sources]


async def read_institutions(pool, request: JobInput):
    async with pool.connection() as conn:
        cursor = await conn.execute(
            "SELECT id,display_name,country FROM credevia.institutions WHERE id=ANY(%s) AND active",
            ([request.source_institution_id, request.destination_institution_id],),
        )
        return {row["id"]: row for row in await cursor.fetchall()}


async def read_discovered_sources(pool, request: JobInput):
    async with pool.connection() as conn:
        cursor = await conn.execute("""
            SELECT t.role,t.canonical_url AS host_url,t.language,v.id,v.excerpt,s.canonical_url,
                   d.checked_at,i.display_name
            FROM credevia.policy_targets t JOIN credevia.policy_discoveries d USING(institution_id,role,stage)
            JOIN credevia.source_versions v ON v.id=d.version_id
            JOIN credevia.sources s ON s.id=v.source_id AND s.institution_id=t.institution_id AND s.role=t.role
            JOIN credevia.institutions i ON i.id=t.institution_id
            WHERE t.discover_by_host AND t.stage=%s AND i.active
              AND ((t.role='issuer' AND t.institution_id=%s) OR (t.role='recipient' AND t.institution_id=%s))
              AND d.checked_at BETWEEN statement_timestamp()-interval '24 hours' AND statement_timestamp()
            ORDER BY t.role DESC
        """, (request.stage.value, request.source_institution_id, request.destination_institution_id))
        rows = await cursor.fetchall()
    return [(row["role"], Evidence(id=row["id"], sourceVersionId=row["id"], title="Published university instructions",
                                  institution=row["display_name"], url=row["canonical_url"],
                                  retrievedAt=row["checked_at"], scopeLabel=request.stage.value,
                                  passage=row["excerpt"], language=row["language"]))
            for row in rows if canonical_url(row["canonical_url"]) == row["canonical_url"]
            and row["canonical_url"].startswith(row["host_url"])]


def plan_from_rows(request: JobInput, source: DictRow, destination: DictRow, rows: list[DictRow]):
    rules = [
        Rule(role=row["role"], scope=row["scope"], effective_at=row["effective_at"],
             detail=RuleDetail.model_validate(row["predicates"]),
             evidence=Evidence(id=row["id"], sourceVersionId=row["version_id"],
                               title="Degree document policy", institution=row["display_name"],
                               url=row["canonical_url"], retrievedAt=row["fetched_at"],
                               scopeLabel=row["scope"], passage=row["excerpt"], language=row["language"]))
        for row in rows if len(rows) <= 32
    ]
    return resolve(request, source["display_name"], destination["display_name"], rules,
                   datetime.now(timezone.utc), international=source["country"] != destination["country"])


async def process(pool: AsyncConnectionPool[AsyncConnection[DictRow]], job: DictRow, reporter: Reporter,
                  refresh: PolicyRefresh | None = None) -> None:
    request = JobInput.model_validate(job["request"])
    names = await read_institutions(pool, request)

    result = None
    source = names.get(request.source_institution_id)
    destination = names.get(request.destination_institution_id)
    if source and destination:
        rows = await read_rules(pool, request)
        if refresh is not None and len(rows) <= 32 and await refresh.refresh(job["id"], job["fence"], request, rows):
            rows = await read_rules(pool, request)
        try:
            plan = plan_from_rows(request, source, destination, rows)
            if plan.outcome == Outcome.ASK and not plan.clarification and len(rows) <= 32:
                plan = with_discovered_sources(plan, await read_discovered_sources(pool, request))
            result = Jsonb(plan.model_dump(mode="json"))
        except ValidationError:
            LOG.warning("Reviewed policy row failed validation")
            reporter.report("invalid_reviewed_evidence")
    async with pool.connection() as conn:
        await conn.execute("SELECT credevia.finish_job(%s,%s,%s)", (job["id"], job["fence"], result))


async def run_worker(pool: AsyncConnectionPool[AsyncConnection[DictRow]], signals, reporter: Reporter,
                     refresh: PolicyRefresh | None = None) -> None:
    loop = asyncio.get_running_loop()
    maintenance_due = 0.0
    while True:
        try:
            signals.jobs.clear()
            if loop.time() >= maintenance_due:
                async with pool.connection() as conn:
                    await conn.execute("SELECT credevia.maintain_jobs()")
                    await conn.execute("SELECT credevia.expire_shares()")
                maintenance_due = loop.time() + 15
            while True:
                async with pool.connection() as conn:
                    cursor = await conn.execute("SELECT * FROM credevia.claim_job()")
                    job = await cursor.fetchone()
                if not job:
                    break
                await process(pool, job, reporter, refresh)
                signals.wake(job["id"])
            try:
                await asyncio.wait_for(signals.jobs.wait(), timeout=15)
            except TimeoutError:
                pass
        except Exception:
            LOG.warning("Resolution worker temporarily unavailable")
            reporter.report("worker_unavailable")
            await asyncio.sleep(1)
