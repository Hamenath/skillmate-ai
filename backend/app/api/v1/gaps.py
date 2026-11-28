from __future__ import annotations

from fastapi import APIRouter, Query, status

from app.api.deps import DB, CurrentUser, Pagination
from app.core.errors import AppError
from app.models import GapSnapshot, Role
from app.schemas.common import ERRORS, JobAccepted, Paginated
from app.schemas.domain import AnalyzeIn, GapHistoryPoint, GapSkillOut, GapSnapshotOut
from app.services import background, gaps
from app.services.resumes import latest_done_resume
from app.services.roles import get_role_by_slug

router = APIRouter(prefix="/gaps", tags=["gaps"], responses=ERRORS)


async def snapshot_out(db: DB, snap: GapSnapshot) -> GapSnapshotOut:
    role = await db.get(Role, snap.role_id)
    return GapSnapshotOut(
        id=snap.id,
        role_id=snap.role_id,
        role_slug=role.slug if role else None,
        role_title=role.title if role else None,
        readiness=snap.readiness,
        matched=[GapSkillOut(**g) for g in snap.matched_json],
        weak=[GapSkillOut(**g) for g in snap.weak_json],
        missing=[GapSkillOut(**g) for g in snap.missing_json],
        by_category=gaps.category_breakdown(snap),
        created_at=snap.created_at,
    )


@router.post(
    "/analyze",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobAccepted,
    summary="Run a skill gap analysis for a role (async). Deterministic; no LLM call.",
)
async def analyze(body: AnalyzeIn, db: DB, user: CurrentUser) -> JobAccepted:
    role = await get_role_by_slug(db, body.role_slug)
    if await latest_done_resume(db, user.id) is None:
        raise AppError("Upload and parse a resume before running a gap analysis", code="no_resume", status_code=409)
    job = await background.create_job(db, user.id, "gap_analysis", params={"role_id": role.id})
    await db.commit()
    background.dispatch(job.id)
    return JobAccepted(job_id=str(job.id), status=job.status)


@router.get("/latest", response_model=GapSnapshotOut)
async def latest(db: DB, user: CurrentUser, role_slug: str | None = Query(None)) -> GapSnapshotOut:
    role_id = (await get_role_by_slug(db, role_slug)).id if role_slug else None
    return await snapshot_out(db, await gaps.latest_snapshot(db, user.id, role_id))


@router.get("/history", response_model=Paginated[GapHistoryPoint])
async def history(
    db: DB, user: CurrentUser, page: Pagination, role_slug: str | None = Query(None)
) -> Paginated[GapHistoryPoint]:
    role_id = (await get_role_by_slug(db, role_slug)).id if role_slug else None
    rows, total = await gaps.snapshot_history(db, user.id, role_id, page.limit, page.offset)
    items = [
        GapHistoryPoint(
            id=s.id,
            role_id=s.role_id,
            readiness=s.readiness,
            matched=len(s.matched_json),
            weak=len(s.weak_json),
            missing=len(s.missing_json),
            created_at=s.created_at,
        )
        for s in rows
    ]
    return Paginated(items=items, total=total, limit=page.limit, offset=page.offset)
