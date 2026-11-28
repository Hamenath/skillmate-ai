"""Celery tasks: thin wrappers that run service-layer job handlers. Tasks are idempotent."""

from __future__ import annotations

from app.core.logging import get_logger
from app.services.background import TransientJobError, execute_job, mark_failed
from app.workers.celery_app import celery_app
from app.workers.runner import run_async

log = get_logger(__name__)


@celery_app.task(
    name="skillmate.process_job",
    bind=True,
    autoretry_for=(TransientJobError,),
    retry_backoff=2,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=3,
)
def process_job(self, job_id: str) -> str:  # type: ignore[no-untyped-def]
    try:
        return run_async(execute_job(job_id, attempt=self.request.retries))
    except TransientJobError as e:
        if self.request.retries >= self.max_retries:
            run_async(mark_failed(job_id, f"Gave up after retries: {e}"))
            return "failed"
        raise
