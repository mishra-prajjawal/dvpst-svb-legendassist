"""HTTP transport for local and hosted Credevia API processes."""
import asyncio
import contextlib
import hashlib
import json
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal
from uuid import UUID, uuid4

import httpx
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import FastAPI, Header, HTTPException, Query, Request, Response, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import AsyncConnection, Error
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool, PoolTimeout
from pydantic import Field
from starlette.middleware.cors import CORSMiddleware

from .domain import JobInput, Model, Plan, QualificationLevel
from .policy_refresh import PolicyRefresh
from .providers import Providers
from .settings import Settings
from .reporting import configure_reporter
from .worker import run_worker
from .journey import Signals, register

HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
BEARER = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Security(BEARER)]


class Login(Model):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class Session(Model):
    expires_at: datetime


class LoginResult(Session):
    token: str


class Institution(Model):
    id: UUID
    display_name: str
    country: str
    city: str


class Continuation(Model):
    qualification_level: QualificationLevel


class JobStatus(Model):
    job_id: UUID
    state: Literal["QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELED", "EXPIRED"]
    last_event_seq: int
    expires_at: datetime
    poll_after_ms: int = 500
    plan: Plan | None = None


def error(status: int, detail: str, retry_after: int | None = None) -> HTTPException:
    headers = {"Retry-After": str(retry_after)} if retry_after is not None else None
    return HTTPException(status_code=status, detail=detail, headers=headers)


def check_password(verifier: str, candidate: str) -> bool:
    try:
        return HASHER.verify(verifier, candidate)
    except (VerificationError, InvalidHashError):
        return False


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


async def active_session(conn, authorization: HTTPAuthorizationCredentials | None, *, touch: bool = True, lock: bool = True):
    token = authorization.credentials if authorization else ""
    if not TOKEN_PATTERN.fullmatch(token):
        raise error(401, "Invalid session")
    if not lock:
        cursor = await conn.execute("""
            SELECT mode.read_only, s.session_id, s.expires_at, s.activity_due,
                   CASE WHEN mode.read_only='off' AND s.session_id IS NOT NULL
                        THEN set_config('app.owner_id',s.session_id::text,true) END AS owner
            FROM (SELECT current_setting('transaction_read_only') AS read_only) mode
            LEFT JOIN LATERAL (
              SELECT session_id,expires_at,
                     last_seen_at <= clock_timestamp()-interval '5 minutes' AS activity_due
              FROM credevia.demo_sessions
              WHERE token_digest=%s AND revoked_at IS NULL AND expires_at > clock_timestamp()
                AND last_seen_at > clock_timestamp()-interval '60 minutes'
                AND auth_epoch=(SELECT epoch FROM credevia.auth_control)
            ) s ON mode.read_only='off'
        """, (digest(token),))
        session = await cursor.fetchone()
        if session["read_only"] != "off":
            raise error(503, "Service unavailable")
        if session["session_id"] is None:
            raise error(401, "Invalid session")
        if touch and session["activity_due"]:
            await touch_session(conn, session["session_id"])
        return session
    cursor = await conn.execute("SHOW transaction_read_only")
    if (await cursor.fetchone())["transaction_read_only"] == "on":
        raise error(503, "Service unavailable")
    await conn.execute("SELECT credevia.lock_auth_epoch()")
    cursor = await conn.execute("""
        SELECT session_id,expires_at,
          last_seen_at <= clock_timestamp()-interval '5 minutes' AS activity_due
        FROM credevia.demo_sessions
        WHERE token_digest=%s AND revoked_at IS NULL AND expires_at > clock_timestamp()
          AND last_seen_at > clock_timestamp()-interval '60 minutes'
          AND auth_epoch=(SELECT epoch FROM credevia.auth_control)
    FOR UPDATE
    """, (digest(token),))
    session = await cursor.fetchone()
    if session is None:
        raise error(401, "Invalid session")
    if touch and session["activity_due"]:
        await touch_session(conn, session["session_id"])
    await conn.execute("SELECT set_config('app.owner_id',%s,true)", (str(session["session_id"]),))
    return session


async def touch_session(conn, session_id):
    await conn.execute("""
        UPDATE credevia.demo_sessions SET last_seen_at=clock_timestamp()
        WHERE session_id=%s AND revoked_at IS NULL AND last_seen_at <= clock_timestamp()-interval '5 minutes'
    """, (session_id,))


async def take_slot(conn, bucket: str, seconds: int, limit: int) -> bool:
    cursor = await conn.execute("""
        INSERT INTO credevia.admission(bucket,window_start,count)
        VALUES (%s,to_timestamp(floor(extract(epoch FROM statement_timestamp())/%s)*%s),1)
        ON CONFLICT (bucket,window_start) DO UPDATE SET count=credevia.admission.count+1
        WHERE credevia.admission.count < %s RETURNING count
    """, (bucket, seconds, seconds, limit))
    return await cursor.fetchone() is not None


async def job_status(conn, job_id: UUID, *, include_plan: bool = True,
                     timing: dict[str, float] | None = None) -> JobStatus:
    payload = "p.payload" if include_plan else "NULL"
    join = "LEFT JOIN credevia.plans p ON p.job_id=j.id" if include_plan else ""
    started = time.perf_counter() if timing is not None else 0
    cursor = await conn.execute(f"""
        SELECT j.id AS job_id,j.state,j.expires_at,{payload} AS plan,
          CASE WHEN j.state IN ('QUEUED','RUNNING') THEN 1 ELSE 2 END AS last_event_seq
        FROM credevia.resolution_jobs j {join}
        WHERE j.id=%s AND j.expires_at > clock_timestamp()
    """, (job_id,))
    row = await cursor.fetchone()
    if row is None:
        raise error(404, "Job not found")
    parsed = time.perf_counter() if timing is not None else 0
    result = JobStatus.model_validate(row)
    if timing is not None:
        timing["query"] = (parsed - started) * 1000
        timing["validate"] = (time.perf_counter() - parsed) * 1000
    return result


async def enqueue(conn, owner, payload: JobInput, idempotency_key: str, parent: UUID | None = None) -> JobStatus:
    body = payload.model_dump(mode="json", exclude_none=True)
    request_digest = digest(json.dumps(body, sort_keys=True, separators=(",", ":")))
    key_digest = digest(idempotency_key)
    cursor = await conn.execute("""
        SELECT id,request_digest,parent_job_id FROM credevia.resolution_jobs WHERE idempotency_digest=%s
    """, (key_digest,))
    existing = await cursor.fetchone()
    if existing:
        if existing["request_digest"] != request_digest or existing["parent_job_id"] != parent:
            raise error(409, "Idempotency key already used")
        return await job_status(conn, existing["id"])
    if parent is not None:
        cursor = await conn.execute("SELECT 1 FROM credevia.resolution_jobs WHERE parent_job_id=%s", (parent,))
        if await cursor.fetchone():
            raise error(409, "Clarification already answered")
    cursor = await conn.execute("SELECT credevia.queue_has_capacity() AS allowed")
    if not (await cursor.fetchone())["allowed"]:
        raise error(503, "Queue full", 5)
    if not (await take_slot(conn, f'job:{owner["session_id"]}', 600, 5)
            and await take_slot(conn, "job:shared", 600, 20)):
        raise error(429, "Try again later", 600)
    job_id = uuid4()
    await conn.execute("""
        INSERT INTO credevia.resolution_jobs
          (id,owner_id,idempotency_digest,request_digest,request,expires_at,parent_job_id)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
    """, (job_id, owner["session_id"], key_digest, request_digest, Jsonb(body), owner["expires_at"], parent))
    await conn.execute("INSERT INTO credevia.job_events(job_id,seq,kind) VALUES (%s,1,'accepted')", (job_id,))
    return await job_status(conn, job_id)


def create_app(config: Settings | None = None, *, provider_transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    async def observe_loop(application: FastAPI) -> None:
        loop = asyncio.get_running_loop()
        while True:
            due = loop.time() + 0.1
            await asyncio.sleep(0.1)
            application.state.loop_lag_ms = max(0, loop.time() - due) * 1000

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        settings = config or Settings.load()
        with TemporaryDirectory() as runtime:
            options = {"row_factory": dict_row, "connect_timeout": 3,
                       "options": "-c statement_timeout=3000 -c lock_timeout=1000"}
            if settings.ca_pem:
                ca = Path(runtime) / "aiven-ca.pem"
                ca.write_text(settings.ca_pem)
                options["sslrootcert"] = str(ca)
            if not settings.database_url:
                raise RuntimeError("DATABASE_URL is required")
            async with AsyncConnectionPool[AsyncConnection[DictRow]](
                settings.database_url, kwargs=options, min_size=0, max_size=6, timeout=0.5, open=False
            ) as pool, contextlib.AsyncExitStack() as resources:
                application.state.pool = pool
                application.state.password_hash = settings.password_hash
                application.state.verify_slots = asyncio.Semaphore(2)
                application.state.signals = Signals()
                application.state.registry_window = (-1, 0)
                reporter = configure_reporter(settings.mode)
                application.state.reporter = reporter
                refresh = None
                if settings.providers is not None:
                    provider = settings.providers
                    client = await resources.enter_async_context(httpx.AsyncClient(
                        transport=provider_transport, follow_redirects=False, trust_env=False,
                        timeout=httpx.Timeout(12, connect=3), limits=httpx.Limits(max_connections=4),
                    ))
                    refresh = PolicyRefresh(pool, Providers(client, provider.exa_key, provider.openai_key, provider.model),
                                            provider)
                worker = asyncio.create_task(run_worker(pool, application.state.signals, reporter, refresh))
                observer = asyncio.create_task(observe_loop(application)) if measure_reads else None
                try:
                    yield
                finally:
                    if observer is not None:
                        observer.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await observer
                    worker.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await worker
                    await asyncio.to_thread(reporter.close)

    # Contract generation supplies independent, empty settings and never starts lifespan.
    settings = config or Settings.load()
    measure_reads = settings.mode == "local" and os.getenv("VERIFY_API_TIMING") == "1"
    app = FastAPI(title="Credevia API", version="2.0", lifespan=lifespan, docs_url=None,
                  redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def security_boundary(request: Request, call_next):
        origin = request.headers.get("origin")
        response = None
        if request.method in {"POST", "DELETE"}:
            if origin not in settings.origins or request.headers.get("sec-fetch-mode") == "navigate":
                response = JSONResponse({"detail": "Origin denied"}, 403)
            elif request.method == "DELETE":
                pass
            elif request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                response = JSONResponse({"detail": "JSON required"}, 415)
            else:
                body = bytearray()
                async for chunk in request.stream():
                    if len(body) + len(chunk) > 32768:
                        response = JSONResponse({"detail": "Request too large"}, 413)
                        break
                    body.extend(chunk)
                if response is None:
                    request._body = bytes(body)
        if response is None:
            try:
                response = await call_next(request)
            except Exception:
                request.app.state.reporter.report("unexpected_api_failure")
                response = JSONResponse({"detail": "Internal server error"}, 500)
        if measure_reads and (timing := getattr(request.state, "profile", None)) is not None:
            handler_done = timing.pop("handler_done")
            timing["response"] = max(0, (time.perf_counter() - handler_done) * 1000)
            timing["loop"] = getattr(request.app.state, "loop_lag_ms", 0)
            response.headers["Server-Timing"] = ", ".join(f"{stage};dur={ms:.3f}" for stage, ms in timing.items())
        response.headers["Cache-Control"] = "no-store"
        if request.url.path.startswith("/v1/plans/"):
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
            response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request, _exc):
        return JSONResponse({"detail": "Invalid request"}, 422)

    async def unavailable(_request, _exc):
        return JSONResponse({"detail": "Service unavailable"}, 503)

    app.add_exception_handler(Error, unavailable)
    app.add_exception_handler(PoolTimeout, unavailable)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.origins),
                       allow_methods=["GET", "POST", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "Idempotency-Key"])

    @app.get("/health/live")
    async def live():
        return {"status": "ok"}

    @app.get("/health/ready")
    async def ready(request: Request, response: Response):
        async with request.app.state.pool.connection() as conn:
            cursor = await conn.execute("""
                SELECT EXISTS (SELECT FROM credevia.schema_versions WHERE version=5)
                    AND current_setting('transaction_read_only')='off' AS ready
            """)
            if not (await cursor.fetchone())["ready"]:
                raise error(503, "Service unavailable")
        deployment = os.getenv("RAILWAY_DEPLOYMENT_ID", "")
        if settings.mode == "hosted" and re.fullmatch(r"[a-f0-9-]{36}", deployment):
            response.headers["X-Credevia-Deployment"] = deployment
        return {"status": "ok"}

    @app.get("/v1/institutions", response_model=list[Institution])
    async def institutions(request: Request, q: Annotated[str, Query(max_length=128)] = "",
                           limit: Annotated[int, Query(ge=1, le=10)] = 8):
        term = q.strip()
        return [] if len(term) < 2 else await search(request, term, limit)

    @app.post("/v1/auth/login", response_model=LoginResult)
    async def login(payload: Login, request: Request):
        state = request.app.state
        if not state.password_hash:
            raise error(503, "Test access unavailable")
        async with state.pool.connection() as conn:
            allowed = await take_slot(conn, "login:shared", 300, 20)
        if not allowed or state.verify_slots.locked():
            raise error(429, "Try again later", 60 if allowed else 300)
        await state.verify_slots.acquire()
        verification = asyncio.create_task(asyncio.to_thread(check_password, state.password_hash, payload.password))
        verification.add_done_callback(lambda _task: state.verify_slots.release())
        verified = await asyncio.shield(verification)
        if not verified or payload.username != "testuser":
            raise error(401, "Invalid credentials")
        token = secrets.token_urlsafe(32)
        async with state.pool.connection() as conn:
            cursor = await conn.execute("""
                INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch)
                SELECT %s,%s,epoch FROM credevia.auth_control RETURNING expires_at
            """, (uuid4(), digest(token)))
            return LoginResult(token=token, expires_at=(await cursor.fetchone())["expires_at"])

    @app.get("/v1/auth/session", response_model=Session)
    async def session(request: Request, authorization: Credentials):
        async with request.app.state.pool.connection() as conn:
            row = await active_session(conn, authorization, lock=False)
            return Session(expires_at=row["expires_at"])

    @app.post("/v1/auth/logout", status_code=204)
    async def logout(request: Request, authorization: Credentials):
        async with request.app.state.pool.connection() as conn:
            try:
                row = await active_session(conn, authorization, touch=False)
            except HTTPException as exc:
                if exc.status_code != 401:
                    raise
            else:
                await conn.execute("UPDATE credevia.demo_sessions SET revoked_at=clock_timestamp() "
                                   "WHERE session_id=%s", (row["session_id"],))
        return Response(status_code=204)

    @app.post("/v1/jobs", status_code=202, response_model=JobStatus)
    async def create_job(payload: JobInput, request: Request,
                         idempotency_key: Annotated[str, Header(min_length=16, max_length=128)],
                         authorization: Credentials):
        async with request.app.state.pool.connection() as conn:
            owner = await active_session(conn, authorization)
            result = await enqueue(conn, owner, payload, idempotency_key)
        request.app.state.signals.jobs.set()
        return result

    @app.post("/v1/jobs/{job_id}/continue", status_code=202, response_model=JobStatus)
    async def continue_job(job_id: UUID, payload: Continuation, request: Request,
                           idempotency_key: Annotated[str, Header(min_length=16, max_length=128)],
                           authorization: Credentials):
        async with request.app.state.pool.connection() as conn:
            owner = await active_session(conn, authorization)
            cursor = await conn.execute("""
                SELECT j.request,j.state,j.parent_job_id,p.payload->>'clarification' AS clarification
                FROM credevia.resolution_jobs j LEFT JOIN credevia.plans p ON p.job_id=j.id
                WHERE j.id=%s AND j.expires_at>clock_timestamp() FOR UPDATE OF j
            """, (job_id,))
            original = await cursor.fetchone()
            if original is None:
                raise error(404, "Job not found")
            if (original["state"] != "COMPLETED" or original["parent_job_id"] is not None
                    or original["clarification"] != "BACHELOR_DEGREE"):
                raise error(409, "No clarification is available")
            amended = JobInput.model_validate({**original["request"], "qualification_level": payload.qualification_level})
            result = await enqueue(conn, owner, amended, idempotency_key, job_id)
        request.app.state.signals.jobs.set()
        return result

    @app.get("/v1/jobs/{job_id}", response_model=JobStatus)
    async def read_job(job_id: UUID, request: Request, authorization: Credentials):
        timing: dict[str, float] | None = {} if measure_reads else None
        started = time.perf_counter() if measure_reads else 0
        async with request.app.state.pool.connection() as conn:
            acquired = time.perf_counter() if measure_reads else 0
            await active_session(conn, authorization, lock=False)
            authorized = time.perf_counter() if measure_reads else 0
            status = await job_status(conn, job_id, timing=timing)
            releasing = time.perf_counter() if measure_reads else 0
        if timing is not None:
            finished = time.perf_counter()
            timing.update(pool=(acquired - started) * 1000, authorize=(authorized - acquired) * 1000,
                          release=(finished - releasing) * 1000, handler_done=finished)
            request.state.profile = timing
        return status

    @app.post("/v1/jobs/{job_id}/cancel", response_model=JobStatus)
    async def cancel(job_id: UUID, request: Request, authorization: Credentials):
        async with request.app.state.pool.connection() as conn:
            await active_session(conn, authorization)
            cursor = await conn.execute("""
                UPDATE credevia.resolution_jobs SET state='CANCELED', fence=fence+1, lease_until=NULL
                WHERE id=%s AND state IN ('QUEUED','RUNNING') AND expires_at>clock_timestamp()
                RETURNING 1
            """, (job_id,))
            if await cursor.fetchone():
                await conn.execute(
                    "INSERT INTO credevia.job_events(job_id,seq,kind) VALUES (%s,2,'canceled')", (job_id,))
            result = await job_status(conn, job_id)
        request.app.state.signals.wake(job_id)
        return result

    register(app)
    return app


async def search(request: Request, term: str, limit: int):
    pattern = term.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    now = int(time.monotonic())
    window = now // 60
    previous, count = request.app.state.registry_window
    count = count if previous == window else 0
    if count >= 60:
        raise error(429, "Try again later", 60 - now % 60)
    request.app.state.registry_window = (window, count + 1)
    async with request.app.state.pool.connection() as conn:
        cursor = await conn.execute("""
            WITH matches AS (
              SELECT id, CASE WHEN lower(display_name)=%s THEN 0 ELSE 2 END AS rank
              FROM credevia.institutions WHERE active AND lower(display_name) LIKE %s
              UNION ALL
              SELECT a.institution_id, CASE WHEN a.normalized=%s THEN 1 ELSE 3 END
              FROM credevia.institution_aliases a JOIN credevia.institutions i ON i.id=a.institution_id
              WHERE i.active AND a.normalized LIKE %s
            ), ranked AS (SELECT id,min(rank) AS rank FROM matches GROUP BY id)
            SELECT i.id,i.display_name,i.country,i.city FROM ranked r JOIN credevia.institutions i USING (id)
            ORDER BY r.rank,lower(i.display_name),i.id LIMIT %s
        """, (term.lower(), pattern, term.lower(), pattern, limit))
        return await cursor.fetchall()
