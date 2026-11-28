from __future__ import annotations

import uuid

from fastapi import APIRouter, File, Response, UploadFile, status

from app.api.deps import DB, CurrentUser, Pagination
from app.schemas.common import ERRORS, ErrorResponse, JobAccepted, Paginated
from app.schemas.domain import ResumeDetail, ResumeOut
from app.services import background, resumes
from app.services.quota import ensure_llm_quota

router = APIRouter(prefix="/resumes", tags=["resumes"], responses=ERRORS)


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobAccepted,
    responses={413: {"model": ErrorResponse}, 415: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    summary="Upload a PDF resume (max 5 MB); parsing runs asynchronously",
)
async def upload(db: DB, user: CurrentUser, file: UploadFile = File(...)) -> JobAccepted:
    data = await resumes.read_and_validate_upload(file)
    await ensure_llm_quota(db, user, expected_calls=2)
    resume, job = await resumes.create_resume(db, user.id, data, file.filename)
    await db.commit()
    background.dispatch(job.id)
    return JobAccepted(job_id=str(job.id), status=job.status, resource_type="resume", resource_id=str(resume.id))


@router.get("", response_model=Paginated[ResumeOut])
async def list_(db: DB, user: CurrentUser, page: Pagination) -> Paginated[ResumeOut]:
    rows, total = await resumes.list_resumes(db, user.id, page.limit, page.offset)
    return Paginated(
        items=[ResumeOut.model_validate(r) for r in rows], total=total, limit=page.limit, offset=page.offset
    )


@router.get("/{resume_id}", response_model=ResumeDetail)
async def get(resume_id: uuid.UUID, db: DB, user: CurrentUser) -> ResumeDetail:
    return ResumeDetail.model_validate(await resumes.get_resume(db, user.id, resume_id))


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(resume_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    await resumes.delete_resume(db, user.id, resume_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
