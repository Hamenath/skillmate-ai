"""Worker behaviour: eager Celery execution, idempotency, retries and readable failures."""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from app.ai.llm_client import LLMClient, LLMError, LLMRequest, LLMResponse
from app.models import BackgroundJob, Resume
from app.services import background
from app.workers.celery_app import celery_app
from app.workers.runner import run_async
from app.workers.tasks import process_job
from tests.conftest import upload_resume


def test_celery_configured_for_eager_tests_and_safe_delivery() -> None:
    conf = celery_app.conf
    assert conf.task_always_eager is True
    assert conf.task_acks_late is True and conf.worker_prefetch_multiplier == 1
    assert process_job.max_retries == 3


async def test_completed_job_is_idempotent(user: httpx.AsyncClient, db: Any) -> None:
    res = await upload_resume(user)
    jid = res["job"]["job_id"]
    before = (await user.get(f"/api/v1/resumes/{res['resume_id']}")).json()
    assert run_async(background.execute_job(jid)) == "done"
    assert process_job.apply(args=[jid]).get() == "done"
    after = (await user.get(f"/api/v1/resumes/{res['resume_id']}")).json()
    assert after["parsed_json"] == before["parsed_json"] and after["score"] == before["score"]


async def test_missing_and_unknown_jobs(user: httpx.AsyncClient, db: Any) -> None:
    assert await background.execute_job(str(uuid.uuid4())) == "missing"
    job = BackgroundJob(user_id=uuid.UUID(user.user_id), kind="does_not_exist")  # type: ignore[attr-defined]
    db.add(job)
    await db.commit()
    assert await background.execute_job(str(job.id)) == "failed"
    await db.refresh(job)
    assert job.status == "failed" and "Unknown job kind" in (job.error or "")


class InvalidJSONProvider:
    name = "invalid"

    async def complete(self, req: LLMRequest) -> LLMResponse:
        return LLMResponse(text='{"skills": "should be a list"}', model="invalid")


class DownProvider:
    name = "down"

    async def complete(self, req: LLMRequest) -> LLMResponse:
        raise LLMError("provider unavailable")


async def test_invalid_llm_output_marks_resume_failed(user: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.resumes.get_llm_client", lambda: LLMClient(InvalidJSONProvider()))
    res = await upload_resume(user)
    assert res["job"]["status"] == "failed"
    assert "after several attempts" in res["job"]["error"]
    r = (await user.get(f"/api/v1/resumes/{res['resume_id']}")).json()
    assert r["status"] == "failed" and r["error"]


async def test_transient_provider_error_retries_then_fails(
    user: httpx.AsyncClient, db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.resumes.get_llm_client", lambda: LLMClient(DownProvider()))
    calls: list[int] = []
    real = background.execute_job

    async def counting(job_id: str, attempt: int = 0) -> str:
        calls.append(attempt)
        return await real(job_id, attempt)

    monkeypatch.setattr("app.workers.tasks.execute_job", counting)
    res = await upload_resume(user)
    assert res["job"]["status"] == "failed" and "Gave up after retries" in res["job"]["error"]
    assert calls == [0, 1, 2, 3]  # initial try + 3 retries
    r = (await db.execute(select(Resume).where(Resume.id == uuid.UUID(res["resume_id"])))).scalar_one()
    assert r.status == "failed"


def test_run_async_without_running_loop() -> None:
    async def f() -> int:
        return 42

    assert run_async(f()) == 42

    async def boom() -> None:
        raise ValueError("x")

    with pytest.raises(ValueError):
        run_async(boom())
