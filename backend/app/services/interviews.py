"""Mock interview sessions: start, answer (async scoring job), state and report."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.interviewer import final_report, follow_up, score_turn, select_questions
from app.ai.llm_client import LLMOutputError, get_llm_client
from app.ai.skill_normalizer import get_taxonomy
from app.core.config import get_settings
from app.core.errors import AppError, NotFound
from app.models import BackgroundJob, GapSnapshot, Interview, InterviewTurn, Role, UsageEvent
from app.services.background import PermanentJobError, handler, on_fail
from app.services.roles import question_bank


async def start_interview(db: AsyncSession, user_id: uuid.UUID, role: Role) -> Interview:
    bank = question_bank(role.slug)
    if not bank:
        raise NotFound(f"No question bank for role '{role.slug}'")
    snap = (
        await db.execute(
            select(GapSnapshot)
            .where(GapSnapshot.user_id == user_id, GapSnapshot.role_id == role.id)
            .order_by(GapSnapshot.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    focus = [g["slug"] for g in (snap.missing_json + snap.weak_json)] if snap else []
    total = max(3, get_settings().interview_questions)
    n_bank = (total + 1) // 2
    iv = Interview(user_id=user_id, role_id=role.id, status="active", total_questions=total)
    db.add(iv)
    await db.flush()
    chosen = select_questions(bank, n_bank, focus, seed=str(iv.id))
    iv.plan_json = [q["id"] for q in chosen]
    db.add(InterviewTurn(interview_id=iv.id, idx=0, question=chosen[0]["question"], kind="bank"))
    await db.flush()
    return iv


async def get_interview(db: AsyncSession, user_id: uuid.UUID, interview_id: uuid.UUID) -> Interview:
    iv = (
        await db.execute(
            select(Interview)
            .where(Interview.id == interview_id, Interview.user_id == user_id)
            .options(selectinload(Interview.turns))
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if iv is None:
        raise NotFound("Interview not found")
    return iv


async def list_interviews(db: AsyncSession, user_id: uuid.UUID, limit: int, offset: int) -> tuple[list[Interview], int]:
    total = (
        await db.execute(select(func.count()).select_from(Interview).where(Interview.user_id == user_id))
    ).scalar_one()
    rows = (
        await db.execute(
            select(Interview)
            .where(Interview.user_id == user_id)
            .options(selectinload(Interview.turns))
            .order_by(Interview.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).scalars()
    return list(rows), int(total)


async def submit_answer(db: AsyncSession, user_id: uuid.UUID, interview_id: uuid.UUID, answer: str) -> InterviewTurn:
    iv = await get_interview(db, user_id, interview_id)
    if iv.status != "active":
        raise AppError("This interview is not waiting for an answer", code="interview_not_active", status_code=409)
    current = next((t for t in iv.turns if t.answer is None), None)
    if current is None:  # pragma: no cover - defensive
        raise AppError("No open question", code="interview_not_active", status_code=409)
    current.answer = answer
    current.answered_at = datetime.now(UTC)
    iv.status = "scoring"
    await db.flush()
    return current


def _bank_by_id(role_slug: str) -> dict[str, dict[str, Any]]:
    return {q["id"]: q for q in question_bank(role_slug)}


@handler("interview_turn")
async def interview_turn_job(db: AsyncSession, job: BackgroundJob) -> None:
    iv = await get_interview(db, job.user_id, uuid.UUID(str(job.resource_id)))
    turn_idx = int((job.params or {}).get("turn_idx", -1))
    turn = next((t for t in iv.turns if t.idx == turn_idx), None)
    if turn is None or turn.answer is None:
        raise PermanentJobError("Interview turn not found")
    role = await db.get(Role, iv.role_id)
    if role is None:
        raise PermanentJobError("Role no longer exists")
    bank = _bank_by_id(role.slug)
    tax = get_taxonomy()
    client = get_llm_client()

    if turn.score_json is None:  # idempotent: skip scoring on retry
        meta = _turn_meta(iv, turn, bank)
        try:
            score = await score_turn(
                client,
                db,
                job.user_id,
                role_title=role.title,
                question=turn.question,
                key_points=meta["key_points"],
                answer=turn.answer,
            )
        except LLMOutputError as e:
            raise PermanentJobError(f"Could not score this answer ({e.attempts} attempts). Please try again.")
        turn.score_json = {
            "correctness": score.correctness,
            "depth": score.depth,
            "clarity": score.clarity,
            "average": score.average,
            "missed_points": score.missed_points,
            "skill": meta["skill"],
            "key_points": meta["key_points"],
        }
        turn.feedback = score.feedback
        db.add(UsageEvent(user_id=job.user_id, kind="interview_turn"))
        await db.flush()

    answered = [t for t in iv.turns if t.score_json is not None]
    if len(answered) >= iv.total_questions:
        turns = [
            {
                "question": t.question,
                "answer": t.answer or "",
                "skill": (t.score_json or {})["skill"],
                "skill_name": tax.name((t.score_json or {})["skill"]),
                "avg": (t.score_json or {})["average"],
                "score": t.score_json,
            }
            for t in sorted(answered, key=lambda t: t.idx)
        ]
        try:
            iv.report_json = await final_report(client, db, job.user_id, role_title=role.title, turns=turns)
        except LLMOutputError as e:
            raise PermanentJobError(f"Could not generate the report ({e.attempts} attempts).")
        iv.status = "completed"
        iv.completed_at = datetime.now(UTC)
        return

    # Turn sequence alternates bank and follow-up questions: B F B F B ...
    next_idx = turn.idx + 1
    if not any(t.idx == next_idx for t in iv.turns):
        if next_idx % 2 == 1:
            skill = turn.score_json["skill"]
            try:
                fu = await follow_up(
                    client,
                    db,
                    job.user_id,
                    role_title=role.title,
                    question=turn.question,
                    answer=turn.answer,
                    skill=skill,
                    skill_name=tax.name(skill),
                    missed=turn.score_json.get("missed_points", []),
                )
                db.add(InterviewTurn(interview_id=iv.id, idx=next_idx, question=fu.question, kind="followup"))
            except LLMOutputError:
                _add_bank_turn(iv, next_idx, bank, db)
        else:
            _add_bank_turn(iv, next_idx, bank, db)
    iv.status = "active"


def _add_bank_turn(iv: Interview, idx: int, bank: dict[str, dict[str, Any]], db: AsyncSession) -> None:
    used = {t.question for t in iv.turns}
    qid = next((q for q in iv.plan_json if bank[q]["question"] not in used), iv.plan_json[-1])
    db.add(InterviewTurn(interview_id=iv.id, idx=idx, question=bank[qid]["question"], kind="bank"))


def _turn_meta(iv: Interview, turn: InterviewTurn, bank: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if turn.kind == "bank":
        q = next((bank[qid] for qid in iv.plan_json if bank.get(qid, {}).get("question") == turn.question), None)
        if q:
            return {"skill": q["skill"], "key_points": q["key_points"]}
    prev = next((t for t in iv.turns if t.idx == turn.idx - 1), None)
    if prev and prev.score_json:
        missed = prev.score_json.get("missed_points") or []
        return {"skill": prev.score_json["skill"], "key_points": missed or prev.score_json.get("key_points", [])}
    return {"skill": "communication", "key_points": []}


@on_fail("interview_turn")
async def _turn_failed(db: AsyncSession, job: BackgroundJob, reason: str) -> None:
    if job.resource_id:
        iv = await db.get(Interview, uuid.UUID(job.resource_id))
        if iv and iv.status == "scoring":
            # Let the user retry: re-open the question.
            for t in await _turns(db, iv.id):
                if t.idx == int((job.params or {}).get("turn_idx", -1)) and t.score_json is None:
                    t.answer = None
                    t.answered_at = None
            iv.status = "active"


async def _turns(db: AsyncSession, interview_id: uuid.UUID) -> list[InterviewTurn]:
    return list((await db.execute(select(InterviewTurn).where(InterviewTurn.interview_id == interview_id))).scalars())


def interview_to_dict(iv: Interview) -> dict[str, Any]:
    turns = sorted(iv.turns, key=lambda t: t.idx)
    current = next((t for t in turns if t.answer is None), None)
    return {
        "id": str(iv.id),
        "role_id": iv.role_id,
        "status": iv.status,
        "total_questions": iv.total_questions,
        "created_at": iv.created_at.isoformat(),
        "completed_at": iv.completed_at.isoformat() if iv.completed_at else None,
        "current_question": (
            {"idx": current.idx, "question": current.question, "kind": current.kind}
            if current and iv.status == "active"
            else None
        ),
        "turns": [
            {
                "idx": t.idx,
                "question": t.question,
                "kind": t.kind,
                "answer": t.answer,
                "score": (
                    {k: t.score_json[k] for k in ("correctness", "depth", "clarity", "average")}
                    if t.score_json
                    else None
                ),
                "feedback": t.feedback,
            }
            for t in turns
        ],
        "overall": (iv.report_json or {}).get("overall"),
    }
