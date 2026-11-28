"""Gap analysis jobs and snapshot history."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gap_engine import analyze
from app.ai.skill_normalizer import get_taxonomy
from app.core.errors import NotFound
from app.models import BackgroundJob, GapSnapshot, Role
from app.services.background import PermanentJobError, handler
from app.services.skills import user_skill_levels


async def run_gap_analysis(db: AsyncSession, user_id: uuid.UUID, role: Role) -> GapSnapshot:
    tax = get_taxonomy()
    levels = await user_skill_levels(db, user_id)
    result = analyze(role.required_skills, levels, name_of=tax.name, category_of=tax.category)
    snap = GapSnapshot(
        user_id=user_id,
        role_id=role.id,
        readiness=result.readiness,
        matched_json=[g.to_dict() for g in result.matched],
        weak_json=[g.to_dict() for g in result.weak],
        missing_json=[g.to_dict() for g in result.missing],
    )
    db.add(snap)
    await db.flush()
    return snap


@handler("gap_analysis")
async def gap_job(db: AsyncSession, job: BackgroundJob) -> None:
    role_id = int((job.params or {}).get("role_id", 0))
    role = await db.get(Role, role_id)
    if role is None:
        raise PermanentJobError("Role no longer exists")
    snap = await run_gap_analysis(db, job.user_id, role)
    job.resource_type = "gap_snapshot"
    job.resource_id = str(snap.id)


async def latest_snapshot(db: AsyncSession, user_id: uuid.UUID, role_id: int | None = None) -> GapSnapshot:
    q = select(GapSnapshot).where(GapSnapshot.user_id == user_id)
    if role_id is not None:
        q = q.where(GapSnapshot.role_id == role_id)
    snap = (await db.execute(q.order_by(GapSnapshot.created_at.desc()).limit(1))).scalar_one_or_none()
    if snap is None:
        raise NotFound("No gap analysis yet. Run POST /gaps/analyze first.")
    return snap


async def snapshot_history(
    db: AsyncSession, user_id: uuid.UUID, role_id: int | None, limit: int, offset: int
) -> tuple[list[GapSnapshot], int]:
    base = select(GapSnapshot).where(GapSnapshot.user_id == user_id)
    if role_id is not None:
        base = base.where(GapSnapshot.role_id == role_id)
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    rows = (await db.execute(base.order_by(GapSnapshot.created_at.desc()).limit(limit).offset(offset))).scalars()
    return list(rows), int(total)


def category_breakdown(snap: GapSnapshot) -> dict[str, float]:
    num: dict[str, float] = {}
    den: dict[str, float] = {}
    for g in [*snap.matched_json, *snap.weak_json, *snap.missing_json]:
        c = g["category"]
        num[c] = num.get(c, 0.0) + g["weight"] * g["coverage"]
        den[c] = den.get(c, 0.0) + g["weight"]
    return {c: round(num[c] / den[c] * 100, 1) for c in sorted(den) if den[c] > 0}
