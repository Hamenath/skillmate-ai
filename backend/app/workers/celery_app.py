"""Celery application. Start a worker with: celery -A app.workers.celery_app worker -l info"""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

celery_app = Celery("skillmate", broker=settings.broker_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,  # job state lives in the background_jobs table
    task_ignore_result=True,
    task_acks_late=True,  # re-deliver if a worker dies mid-task (tasks are idempotent)
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=200,
    broker_connection_retry_on_startup=True,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=False,
    task_time_limit=300,
    task_soft_time_limit=240,
    timezone="UTC",
)
