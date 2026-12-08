"""Session-authorized event delivery and plan privacy operations."""
import asyncio
import json
from collections import defaultdict
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import HTTPException, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from psycopg import Error
from psycopg.types.json import Jsonb
from psycopg_pool import PoolTimeout
from pydantic import Field

from .domain import JobInput, Model, Plan, PlanContent, PublicContext, Status


class Signals:
    def __init__(self):
        self.jobs = asyncio.Event()
        self.streams = defaultdict(set)

    def wake(self, job_id):
        for _, signal in self.streams.get(job_id, ()):
            signal.set()

    def add(self, owner, job_id):
        streams = [entry for group in self.streams.values() for entry in group]
        if len(streams) >= 40 or sum(entry[0] == owner for entry in streams) >= 2:
            return None
        entry = (owner, asyncio.Event())
        self.streams[job_id].add(entry)
        return entry

    def remove(self, job_id, entry):
        self.streams[job_id].discard(entry)
        if not self.streams[job_id]:
            del self.streams[job_id]


class ShareInput(Model):
    view_token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    management_token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    include_status: bool = False


class SharedContext(PublicContext):
    academicStatus: Status | None = None


class SharedPlan(PlanContent):
    context: SharedContext


class ShareReceipt(Model):
    expires_at: datetime


class ExportedPlan(Model):
    request: JobInput
    plan: Plan


async def replay(conn, job_id, after):
    # This query runs with a transaction-local owner and the row policies.
    cursor = await conn.execute("""
        SELECT e.seq,e.kind,e.created_at FROM credevia.job_events e
        JOIN credevia.resolution_jobs j ON j.id=e.job_id
        WHERE j.id=%s AND j.expires_at>clock_timestamp() AND e.seq>%s
        ORDER BY e.seq LIMIT 16
    """, (job_id, after))
    return await cursor.fetchall()


def register(app):
    from .main import Credentials, TOKEN_PATTERN, active_session, digest, error, job_status, take_slot

    async def owned(conn, job_id, lock=False):
        statement = """
            SELECT j.id,j.request,j.state,p.payload FROM credevia.resolution_jobs j
            LEFT JOIN credevia.plans p ON p.job_id=j.id
            WHERE j.id=%s AND j.expires_at>clock_timestamp()
        """
        cursor = await conn.execute(statement + (" FOR UPDATE OF j" if lock else ""), (job_id,))
        return await cursor.fetchone()

    @app.get("/v1/jobs/{job_id}/events", responses={200: {"content": {"text/event-stream": {}}}},
             response_class=StreamingResponse)
    async def events(job_id: UUID, request: Request, authorization: Credentials,
                     after: Annotated[int, Query(ge=0, le=2147483647)] = 0):
        pool = request.app.state.pool
        signals = request.app.state.signals
        async with pool.connection() as conn:
            session = await active_session(conn, authorization, touch=False, lock=False)
            initial = await job_status(conn, job_id, include_plan=False)
        if after > initial.last_event_seq:
            raise error(409, "Resume cursor is ahead of the job")
        entry = signals.add(session["session_id"], job_id)
        if entry is None:
            raise error(429, "Too many open streams", 5)

        async def stream():
            cursor = after
            try:
                while True:
                    entry[1].clear()
                    async with pool.connection() as conn:
                        await active_session(conn, authorization, touch=False, lock=False)
                        status = await job_status(conn, job_id, include_plan=False)
                        rows = await replay(conn, job_id, cursor)
                    for row in rows:
                        cursor = row["seq"]
                        payload = {"v": 1, "seq": cursor, "job_id": str(job_id),
                                   "type": row["kind"], "timestamp": row["created_at"].isoformat()}
                        yield f"id: {cursor}\nevent: {row['kind']}\ndata: {json.dumps(payload)}\n\n"
                    if status.state not in ("QUEUED", "RUNNING"):
                        return
                    try:
                        await asyncio.wait_for(entry[1].wait(), timeout=10)
                    except TimeoutError:
                        yield ": keepalive\n\n"
            except (Error, PoolTimeout, HTTPException):
                return
            finally:
                signals.remove(job_id, entry)
        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"})

    @app.get("/v1/jobs/{job_id}/export", response_model=ExportedPlan)
    async def export(job_id: UUID, request: Request, authorization: Credentials):
        async with request.app.state.pool.connection() as conn:
            await active_session(conn, authorization, lock=False)
            row = await owned(conn, job_id)
            if not row or not row["payload"]:
                raise error(404, "Plan not found")
            return {"request": row["request"], "plan": row["payload"]}

    @app.delete("/v1/jobs/{job_id}", status_code=204)
    async def clear(job_id: UUID, request: Request, authorization: Credentials):
        cleared = [job_id]
        async with request.app.state.pool.connection() as conn:
            owner = (await active_session(conn, authorization))["session_id"]
            cursor = await conn.execute("""
                SELECT coalesce(parent_job_id,id) AS root FROM credevia.resolution_jobs
                WHERE id=%s AND expires_at>clock_timestamp() FOR UPDATE
            """, (job_id,))
            lineage = await cursor.fetchone()
            if not lineage:
                previous = await conn.execute("SELECT 1 FROM credevia.cleared_jobs WHERE job_id=%s", (job_id,))
                if not await previous.fetchone():
                    raise error(404, "Job not found")
            else:
                root = lineage["root"]
                cursor = await conn.execute("SELECT id FROM credevia.resolution_jobs WHERE id=%s OR parent_job_id=%s",
                                            (root, root))
                cleared = [row["id"] for row in await cursor.fetchall()]
                await conn.execute("UPDATE credevia.plan_shares SET payload=NULL WHERE job_id=ANY(%s)", (cleared,))
                await conn.execute("DELETE FROM credevia.resolution_jobs WHERE id=%s", (root,))
                await conn.execute("INSERT INTO credevia.cleared_jobs(job_id,owner_id) "
                                   "SELECT unnest(%s::uuid[]),%s", (cleared, owner))
        for cleared_id in cleared:
            request.app.state.signals.wake(cleared_id)
        return Response(status_code=204)

    @app.post("/v1/jobs/{job_id}/share", response_model=ShareReceipt)
    async def share(job_id: UUID, payload: ShareInput, request: Request, authorization: Credentials,
                    idempotency_key: Annotated[str, Header(min_length=16, max_length=128)]):
        if payload.view_token == payload.management_token:
            raise error(422, "Share capabilities must differ")
        view, management, retry = (digest(value) for value in
                                    (payload.view_token, payload.management_token, idempotency_key))
        async with request.app.state.pool.connection() as conn:
            owner = (await active_session(conn, authorization))["session_id"]
            row = await owned(conn, job_id, lock=True)
            if not row or row["state"] != "COMPLETED" or not row["payload"]:
                raise error(404, "Plan not found")
            previous = await conn.execute("""
                SELECT view_digest,management_digest,include_status,expires_at,
                  (payload IS NOT NULL AND expires_at > clock_timestamp()) AS active FROM credevia.plan_shares
                WHERE owner_id=%s AND job_id=%s AND retry_digest=%s
            """, (owner, job_id, retry))
            existing = await previous.fetchone()
            if existing:
                if (existing["view_digest"], existing["management_digest"], existing["include_status"]) != (
                    view, management, payload.include_status
                ):
                    raise error(409, "Idempotency key already used")
                if not existing["active"]:
                    raise error(404, "Share not found")
                return {"expires_at": existing["expires_at"]}
            if not await take_slot(conn, f"share:{owner}", 60, 5):
                raise error(429, "Try again later", 60)
            plan = row["payload"]
            plan.pop("clarification", None)
            context = plan["context"]
            if not payload.include_status:
                context.pop("academicStatus", None)
            cursor = await conn.execute("""
                INSERT INTO credevia.plan_shares
                  (view_digest,management_digest,owner_id,job_id,retry_digest,include_status,payload)
                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING expires_at
            """, (view, management, owner, job_id, retry, payload.include_status, Jsonb(plan)))
            created = await cursor.fetchone()
            if not created:
                raise error(409, "Share capability already used")
            return created

    @app.get("/v1/plans/{share_id}", response_model=SharedPlan, response_model_exclude_none=True)
    async def public_share(share_id: str, request: Request):
        if not TOKEN_PATTERN.fullmatch(share_id):
            raise error(404, "Share not found")
        async with request.app.state.pool.connection() as conn:
            result = await conn.execute("SELECT credevia.read_share(%s) AS payload", (digest(share_id),))
            payload = (await result.fetchone())["payload"]
            if payload is None:
                raise error(404, "Share not found")
            return payload

    @app.delete("/v1/plans/{share_id}", status_code=204)
    async def revoke(share_id: str, request: Request, authorization: Credentials):
        token = authorization.credentials if authorization else ""
        if not TOKEN_PATTERN.fullmatch(share_id) or not TOKEN_PATTERN.fullmatch(token):
            raise error(404, "Share not found")
        async with request.app.state.pool.connection() as conn:
            result = await conn.execute("SELECT credevia.revoke_share(%s,%s) AS changed",
                                        (digest(share_id), digest(token)))
            if not (await result.fetchone())["changed"]:
                raise error(404, "Share not found")
        return Response(status_code=204)
