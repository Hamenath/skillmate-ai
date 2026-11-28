"""Generic async (background) job status — named jobs_jobs to distinguish it from job listings."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import DB, CurrentUser
from app.schemas.common import ERRORS, JobStatus
from app.services.background import get_job_for_user

router = APIRouter(prefix="/jobs/status", tags=["async jobs"], responses=ERRORS)


@router.get("/{job_id}", response_model=JobStatus, summary="Poll an async job (queued|processing|done|failed)")
async def job_status(job_id: uuid.UUID, db: DB, user: CurrentUser) -> JobStatus:
    j = await get_job_for_user(db, user.id, job_id)
    return JobStatus(
        job_id=str(j.id),
        kind=j.kind,
        status=j.status,
        resource_type=j.resource_type,
        resource_id=j.resource_id,
        error=j.error,
        created_at=j.created_at.isoformat(),
        updated_at=j.updated_at.isoformat(),
    )
