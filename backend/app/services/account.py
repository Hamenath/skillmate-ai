"""Profile management, account deletion (hard delete incl. files) and data export."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models import (
    ActivityLog,
    BackgroundJob,
    GapSnapshot,
    Interview,
    Profile,
    RefreshToken,
    Resume,
    Roadmap,
    Skill,
    Subscription,
    UsageEvent,
    User,
    UserSkill,
)
from app.services.interviews import list_interviews
from app.services.roadmaps import roadmap_to_dict
from app.storage import get_storage

log = get_logger(__name__)


async def get_or_create_profile(db: AsyncSession, user_id: uuid.UUID) -> Profile:
    prof = await db.get(Profile, user_id)
    if prof is None:
        prof = Profile(user_id=user_id, preferred_cities=[])
        db.add(prof)
        await db.flush()
    return prof


async def delete_account(db: AsyncSession, user: User) -> dict[str, int]:
    """Hard-delete the user, every owned row (FK cascades + explicit deletes) and all stored files."""
    storage = get_storage()
    keys = list((await db.execute(select(Resume.file_path).where(Resume.user_id == user.id))).scalars())
    files_deleted = 0
    for key in keys:
        try:
            await storage.delete(key)
            files_deleted += 1
        except Exception:
            log.warning("file_delete_failed")
    # Explicit deletes so behaviour does not depend on DB-level cascade support.
    for model in (
        UserSkill,
        GapSnapshot,
        Roadmap,
        Interview,
        ActivityLog,
        UsageEvent,
        BackgroundJob,
        RefreshToken,
        Resume,
        Subscription,
    ):
        await db.execute(delete(model).where(model.user_id == user.id))  # type: ignore[attr-defined]
    await db.execute(delete(Profile).where(Profile.user_id == user.id))
    await db.execute(delete(User).where(User.id == user.id))
    log.info("account_deleted", extra={"files_deleted": files_deleted})
    return {"files_deleted": files_deleted}


async def export_data(db: AsyncSession, user: User) -> dict[str, Any]:
    prof = await db.get(Profile, user.id)
    resumes = list((await db.execute(select(Resume).where(Resume.user_id == user.id))).scalars())
    skills = (
        await db.execute(
            select(Skill.slug, Skill.name, UserSkill.level, UserSkill.source, UserSkill.needs_review)
            .join(Skill, Skill.id == UserSkill.skill_id)
            .where(UserSkill.user_id == user.id)
        )
    ).all()
    snaps = list(
        (
            await db.execute(select(GapSnapshot).where(GapSnapshot.user_id == user.id).order_by(GapSnapshot.created_at))
        ).scalars()
    )
    from sqlalchemy.orm import selectinload

    roadmaps = list(
        (
            await db.execute(select(Roadmap).where(Roadmap.user_id == user.id).options(selectinload(Roadmap.items)))
        ).scalars()
    )
    interviews, _ = await list_interviews(db, user.id, limit=1000, offset=0)
    activity = list((await db.execute(select(ActivityLog).where(ActivityLog.user_id == user.id))).scalars())
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "plan": user.plan,
            "created_at": user.created_at.isoformat(),
        },
        "profile": (
            {
                "education": prof.education,
                "experience_level": prof.experience_level,
                "target_role_id": prof.target_role_id,
                "preferred_cities": prof.preferred_cities,
            }
            if prof
            else None
        ),
        "resumes": [
            {
                "id": str(r.id),
                "original_filename": r.original_filename,
                "status": r.status,
                "score": r.score,
                "parsed": r.parsed_json,
                "feedback": r.feedback_json,
                "created_at": r.created_at.isoformat(),
            }
            for r in resumes
        ],
        "skills": [
            {"slug": s, "name": n, "level": lvl, "source": src, "needs_review": nr} for s, n, lvl, src, nr in skills
        ],
        "gap_snapshots": [
            {
                "id": str(s.id),
                "role_id": s.role_id,
                "readiness": s.readiness,
                "matched": s.matched_json,
                "weak": s.weak_json,
                "missing": s.missing_json,
                "created_at": s.created_at.isoformat(),
            }
            for s in snaps
        ],
        "roadmaps": [roadmap_to_dict(r) for r in roadmaps],
        "interviews": [
            {
                "id": str(i.id),
                "role_id": i.role_id,
                "status": i.status,
                "report": i.report_json,
                "turns": [
                    {"question": t.question, "answer": t.answer, "score": t.score_json, "feedback": t.feedback}
                    for t in i.turns
                ],
            }
            for i in interviews
        ],
        "activity": [
            {"date": a.date.isoformat(), "minutes": a.minutes, "items_completed": a.items_completed} for a in activity
        ],
    }
