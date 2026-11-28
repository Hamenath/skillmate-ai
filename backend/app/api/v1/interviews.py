from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, status

from app.api.deps import DB, CurrentUser, Pagination
from app.core.errors import AppError
from app.schemas.common import ERRORS, JobAccepted
from app.schemas.domain import AnswerIn, InterviewIn
from app.services import background, interviews
from app.services.quota import ensure_llm_quota
from app.services.roles import get_role_by_slug

router = APIRouter(prefix="/interviews", tags=["interviews"], responses=ERRORS)


@router.post("", status_code=status.HTTP_201_CREATED)
async def start(body: InterviewIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    role = await get_role_by_slug(db, body.role_slug)
    await ensure_llm_quota(db, user, expected_calls=2)
    iv = await interviews.start_interview(db, user.id, role)
    await db.commit()
    return interviews.interview_to_dict(await interviews.get_interview(db, user.id, iv.id))


@router.get("")
async def list_(db: DB, user: CurrentUser, page: Pagination) -> dict[str, Any]:
    rows, total = await interviews.list_interviews(db, user.id, page.limit, page.offset)
    return {
        "items": [interviews.interview_to_dict(r) for r in rows],
        "total": total,
        "limit": page.limit,
        "offset": page.offset,
    }


@router.post("/{interview_id}/answer", status_code=status.HTTP_202_ACCEPTED, response_model=JobAccepted)
async def answer(interview_id: uuid.UUID, body: AnswerIn, db: DB, user: CurrentUser) -> JobAccepted:
    await interviews.get_interview(db, user.id, interview_id)  # 404 for other users before quota
    await ensure_llm_quota(db, user, expected_calls=2)
    turn = await interviews.submit_answer(db, user.id, interview_id, body.answer.strip())
    job = await background.create_job(
        db,
        user.id,
        "interview_turn",
        resource_type="interview",
        resource_id=str(interview_id),
        params={"turn_idx": turn.idx},
    )
    await db.commit()
    background.dispatch(job.id)
    return JobAccepted(job_id=str(job.id), status=job.status, resource_type="interview", resource_id=str(interview_id))


@router.get("/{interview_id}")
async def get(interview_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    return interviews.interview_to_dict(await interviews.get_interview(db, user.id, interview_id))


@router.get("/{interview_id}/report")
async def report(interview_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    iv = await interviews.get_interview(db, user.id, interview_id)
    if iv.status != "completed" or not iv.report_json:
        raise AppError("The interview is not finished yet", code="interview_in_progress", status_code=409)
    return {
        "interview_id": str(iv.id),
        "role_id": iv.role_id,
        **iv.report_json,
        "turns": interviews.interview_to_dict(iv)["turns"],
    }
