from __future__ import annotations

from typing import Any

from fastapi import APIRouter, status

from app.api.deps import DB, CurrentUser
from app.core.errors import AppError
from app.schemas.common import ERRORS, JobAccepted
from app.schemas.domain import RoadmapIn, RoadmapItemPatch
from app.services import background, roadmaps
from app.services.progress import progress_summary
from app.services.quota import ensure_llm_quota
from app.services.resumes import latest_done_resume
from app.services.roles import get_role_by_slug

router = APIRouter(tags=["roadmaps"], responses=ERRORS)


@router.post("/roadmaps", status_code=status.HTTP_202_ACCEPTED, response_model=JobAccepted)
async def create(body: RoadmapIn, db: DB, user: CurrentUser) -> JobAccepted:
    role = await get_role_by_slug(db, body.role_slug)
    if await latest_done_resume(db, user.id) is None:
        raise AppError("Upload and parse a resume before generating a roadmap", code="no_resume", status_code=409)
    await ensure_llm_quota(db, user, expected_calls=1)
    rm = await roadmaps.create_roadmap_row(db, user.id, role, body.weeks, body.hours_per_week)
    job = await background.create_job(db, user.id, "roadmap_generate", resource_type="roadmap", resource_id=str(rm.id))
    await db.commit()
    background.dispatch(job.id)
    return JobAccepted(job_id=str(job.id), status=job.status, resource_type="roadmap", resource_id=str(rm.id))


@router.get("/roadmaps/latest")
async def latest(db: DB, user: CurrentUser) -> dict[str, Any]:
    return roadmaps.roadmap_to_dict(await roadmaps.latest_roadmap(db, user.id))


@router.patch("/roadmap-items/{item_id}", summary="Mark a roadmap item completed / not completed")
async def patch_item(item_id: int, body: RoadmapItemPatch, db: DB, user: CurrentUser) -> dict[str, Any]:
    item = await roadmaps.set_item_completed(db, user.id, item_id, body.completed)
    await db.commit()
    summary = await progress_summary(db, user.id)
    return {
        "id": item.id,
        "completed": item.completed_at is not None,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "completion": summary["completion"],
        "streak": summary["streak"],
    }


@router.get("/progress/summary", tags=["progress"], summary="Readiness trend, streak and roadmap completion")
async def summary(db: DB, user: CurrentUser) -> dict[str, Any]:
    return await progress_summary(db, user.id)
