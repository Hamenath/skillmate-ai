"""Background jobs: DB-tracked status + Celery execution. See docs/DECISIONS.md #3."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import LLMError
from app.core.config import get_settings
from app.core.errors import NotFound
from app.core.logging import get_logger
from app.db.session import make_engine
from app.models import BackgroundJob

log = get_logger(__name__)

Handler = Callable[[AsyncSession, BackgroundJob], Awaitable[None]]
HANDLERS: dict[str, Handler] = {}


class TransientJobError(Exception):
    """Retryable failure (provider outage, DB hiccup)."""


class PermanentJobError(Exception):
    """Non-retryable failure with a user-readable reason."""


def handler(kind: str) -> Callable[[Handler], Handler]:
    def deco(fn: Handler) -> Handler:
        HANDLERS[kind] = fn
        return fn

    return deco


async def create_job(
    db: AsyncSession,
    user_id: uuid.UUID,
    kind: str,
    *,
    resource_type: str | None = None,
    resource_id: str | None = None,
    params: dict[str, Any] | None = None,
) -> BackgroundJob:
    job = BackgroundJob(
        user_id=user_id,
        kind=kind,
        resource_type=resource_type,
        resource_id=resource_id,
        params=params or {},
        status="queued",
    )
    db.add(job)
    await db.flush()
    return job


def dispatch(job_id: uuid.UUID) -> None:
    """Send the job to Celery. Call after the job row is committed."""
    from app.workers.tasks import process_job

    process_job.delay(str(job_id))


async def get_job_for_user(db: AsyncSession, user_id: uuid.UUID, job_id: uuid.UUID) -> BackgroundJob:
    job = (
        await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id, BackgroundJob.user_id == user_id))
    ).scalar_one_or_none()
    if job is None:
        raise NotFound("Job not found")
    return job


def _sessionmaker() -> Any:
    from sqlalchemy.ext.asyncio import async_sessionmaker

    engine = make_engine(get_settings().database_url, null_pool=True)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def execute_job(job_id: str, attempt: int = 0) -> str:
    _import_handlers()
    engine, maker = _sessionmaker()
    try:
        async with maker() as db:
            job = await db.get(BackgroundJob, uuid.UUID(job_id))
            if job is None:
                log.warning("job_missing", extra={"job_id": job_id})
                return "missing"
            if job.status in ("done", "failed"):
                return job.status  # idempotent: already finished
            jid, kind = job.id, job.kind  # rollback() expires the instance; keep plain values
            job.status = "processing"
            job.attempts = attempt + 1
            await db.commit()
            fn = HANDLERS.get(kind)
            try:
                if fn is None:
                    raise PermanentJobError(f"Unknown job kind {kind}")
                await fn(db, job)
                job.status = "done"
                job.error = None
                await db.commit()
                log.info("job_done", extra={"job_id": job_id, "kind": kind})
                return "done"
            except PermanentJobError as e:
                await db.rollback()
                await _fail(db, jid, str(e))
                return "failed"
            except (LLMError, OperationalError, ConnectionError, TimeoutError) as e:
                await db.rollback()
                log.warning("job_transient_error", extra={"job_id": job_id, "error": type(e).__name__})
                job2 = await db.get(BackgroundJob, jid)
                if job2:
                    job2.status = "queued"
                    await db.commit()
                raise TransientJobError(str(e)) from e
            except Exception as e:
                await db.rollback()
                log.exception("job_crashed", extra={"job_id": job_id})
                await _fail(db, jid, f"Internal error ({type(e).__name__})")
                return "failed"
    finally:
        await engine.dispose()


async def _fail(db: AsyncSession, job_id: uuid.UUID, reason: str) -> None:
    job = await db.get(BackgroundJob, job_id)
    if job is None:
        return
    job.status = "failed"
    job.error = reason[:500]
    fail_hook = FAIL_HOOKS.get(job.kind)
    if fail_hook:
        await fail_hook(db, job, reason[:500])
    await db.commit()
    log.info("job_failed", extra={"job_id": str(job_id), "kind": job.kind, "reason": reason[:200]})


async def mark_failed(job_id: str, reason: str) -> None:
    _import_handlers()
    engine, maker = _sessionmaker()
    try:
        async with maker() as db:
            await _fail(db, uuid.UUID(job_id), reason)
    finally:
        await engine.dispose()


FailHook = Callable[[AsyncSession, BackgroundJob, str], Awaitable[None]]
FAIL_HOOKS: dict[str, FailHook] = {}


def on_fail(kind: str) -> Callable[[FailHook], FailHook]:
    def deco(fn: FailHook) -> FailHook:
        FAIL_HOOKS[kind] = fn
        return fn

    return deco


def _import_handlers() -> None:
    # Importing registers @handler functions.
    from app.services import gaps, interviews, resumes, roadmaps  # noqa: F401
