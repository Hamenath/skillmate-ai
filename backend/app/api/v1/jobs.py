from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DB, CurrentUser, Pagination
from app.schemas.common import ERRORS, Paginated
from app.schemas.domain import JobMatchOut, JobOut
from app.services import job_matching

router = APIRouter(prefix="/jobs", tags=["jobs"], responses=ERRORS)


@router.get(
    "/matches",
    response_model=Paginated[JobMatchOut],
    summary="Jobs ranked by resume similarity, boosted +10% for city and +5% for experience match",
)
async def matches(
    db: DB, user: CurrentUser, page: Pagination, city: str | None = Query(None, max_length=60)
) -> Paginated[JobMatchOut]:
    res = await job_matching.match_jobs(db, user.id, page.limit, page.offset, city)
    items = [
        JobMatchOut(job=JobOut.model_validate(r["job"]), **{k: v for k, v in r.items() if k != "job"})
        for r in res["items"]
    ]
    return Paginated(items=items, total=res["total"], limit=page.limit, offset=page.offset)


@router.get("/{job_id}", response_model=JobOut)
async def get(job_id: int, db: DB, _: CurrentUser) -> JobOut:
    return JobOut.model_validate(await job_matching.get_job(db, job_id))
