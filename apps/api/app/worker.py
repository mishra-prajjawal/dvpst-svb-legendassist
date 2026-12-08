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
from .domain import Evidence, JobInput, Rule, RuleDetail, resolve

LOG = logging.getLogger(__name__)


async def process(pool: AsyncConnectionPool[AsyncConnection[DictRow]], job: DictRow, reporter: Reporter) -> None:
    request = JobInput.model_validate(job["request"])
    async with pool.connection() as conn:
        cursor = await conn.execute(
            "SELECT id,display_name FROM credevia.institutions WHERE id=ANY(%s) AND active",
            ([request.source_institution_id, request.destination_institution_id],),
        )
        names = {row["id"]: row["display_name"] for row in await cursor.fetchall()}
        cursor = await conn.execute("""
            SELECT p.id,v.id AS version_id,s.role,s.scope,s.canonical_url,v.excerpt,
                   v.fetched_at,v.effective_at,p.predicates,i.display_name
            FROM credevia.policy_rules p JOIN credevia.source_versions v ON p.source_version_id=v.id
            JOIN credevia.sources s ON s.current_version_id=v.id
            JOIN credevia.institutions i ON i.id=s.institution_id
            WHERE p.stage=%s AND p.review_status='reviewed' AND i.active
              AND ((s.role='issuer' AND i.id=%s) OR (s.role='recipient' AND i.id=%s))
            ORDER BY p.id LIMIT 33
        """, (request.stage.value, request.source_institution_id, request.destination_institution_id))
        rows = await cursor.fetchall()

    result = None
    if len(rows) <= 32 and all(identity in names for identity in (
        request.source_institution_id, request.destination_institution_id,
    )):
        try:
            rules = [
                Rule(role=row["role"], scope=row["scope"], effective_at=row["effective_at"],
                     detail=RuleDetail.model_validate(row["predicates"]),
                     evidence=Evidence(id=row["id"], sourceVersionId=row["version_id"],
                                       title="Degree document policy", institution=row["display_name"],
                                       url=row["canonical_url"], retrievedAt=row["fetched_at"],
                                       scopeLabel=row["scope"], passage=row["excerpt"]))
                for row in rows
            ]
            plan = resolve(request, names[request.source_institution_id],
                           names[request.destination_institution_id], rules, datetime.now(timezone.utc))
            result = Jsonb(plan.model_dump(mode="json"))
        except ValidationError:
            LOG.warning("Reviewed policy row failed validation")
            reporter.report("invalid_reviewed_evidence")
    async with pool.connection() as conn:
        await conn.execute("SELECT credevia.finish_job(%s,%s,%s)", (job["id"], job["fence"], result))


async def run_worker(pool: AsyncConnectionPool[AsyncConnection[DictRow]], signals, reporter: Reporter) -> None:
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
                await process(pool, job, reporter)
                signals.wake(job["id"])
            try:
                await asyncio.wait_for(signals.jobs.wait(), timeout=15)
            except TimeoutError:
                pass
        except Exception:
            LOG.warning("Resolution worker temporarily unavailable")
            reporter.report("worker_unavailable")
            await asyncio.sleep(1)
