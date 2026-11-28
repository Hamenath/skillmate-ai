"""Roadmap creation (async job), retrieval, item toggling and roadmap-driven skill updates."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.llm_client import get_llm_client
from app.ai.roadmap_generator import GapSkill, cache_key, generate_weeks
from app.ai.skill_normalizer import get_taxonomy
from app.core.errors import NotFound
from app.models import BackgroundJob, Roadmap, RoadmapItem, RoadmapTemplate, Role, Skill, UserSkill
from app.services.background import PermanentJobError, handler, on_fail
from app.services.gaps import run_gap_analysis
from app.services.progress import record_activity


async def create_roadmap_row(db: AsyncSession, user_id: uuid.UUID, role: Role, weeks: int, hours: int) -> Roadmap:
    rm = Roadmap(user_id=user_id, role_id=role.id, weeks_per_plan=weeks, hours_per_week=hours, status="queued")
    db.add(rm)
    await db.flush()
    return rm


@handler("roadmap_generate")
async def roadmap_job(db: AsyncSession, job: BackgroundJob) -> None:
    rm = (
        await db.execute(
            select(Roadmap).where(Roadmap.id == uuid.UUID(str(job.resource_id)), Roadmap.user_id == job.user_id)
        )
    ).scalar_one_or_none()
    if rm is None:
        raise PermanentJobError("Roadmap was deleted")
    if rm.status == "done":
        return
    role = await db.get(Role, rm.role_id)
    if role is None:
        raise PermanentJobError("Role no longer exists")
    rm.status = "processing"
    await db.commit()

    # Always plan from a fresh analysis so the plan matches current skills (also stores a snapshot).
    snap = await run_gap_analysis(db, job.user_id, role)
    gap = [GapSkill(g["slug"], g["name"], g["weight"], "missing") for g in snap.missing_json]
    gap += [GapSkill(g["slug"], g["name"], g["weight"], "weak") for g in snap.weak_json]
    fallback = [GapSkill(g["slug"], g["name"], g["weight"], "practice") for g in snap.matched_json]

    key = cache_key(role.slug, rm.weeks_per_plan, rm.hours_per_week, gap)
    cached = (await db.execute(select(RoadmapTemplate).where(RoadmapTemplate.cache_key == key))).scalar_one_or_none()
    if cached is not None:
        weeks = cached.weeks_json
    else:
        weeks = await generate_weeks(
            client=get_llm_client(),
            db=db,
            user_id=job.user_id,
            role_slug=role.slug,
            role_title=role.title,
            role_meta=role.meta,
            gap_skills=gap,
            fallback_skills=fallback,
            weeks=rm.weeks_per_plan,
            hours_per_week=rm.hours_per_week,
        )
        db.add(RoadmapTemplate(cache_key=key, role_id=role.id, weeks_json=weeks))

    await db.execute(delete(RoadmapItem).where(RoadmapItem.roadmap_id == rm.id))  # idempotent re-run
    for w in weeks:
        for t in w["topics"]:
            db.add(
                RoadmapItem(
                    roadmap_id=rm.id,
                    week=w["week"],
                    skill_slug=t["skill"],
                    topic=t["topic"][:300],
                    resource_title=(t.get("resource_title") or "")[:300] or None,
                    resource_url=t.get("resource_url"),
                )
            )
        db.add(
            RoadmapItem(
                roadmap_id=rm.id,
                week=w["week"],
                skill_slug=None,
                topic=f"Mini-project (week {w['week']})",
                mini_project=w["mini_project"],
            )
        )
    rm.weeks_json = weeks
    rm.status = "done"
    rm.error = None
    job.params = {**(job.params or {}), "cached": cached is not None, "gap_snapshot_id": str(snap.id)}


@on_fail("roadmap_generate")
async def _roadmap_failed(db: AsyncSession, job: BackgroundJob, reason: str) -> None:
    if job.resource_id:
        rm = await db.get(Roadmap, uuid.UUID(job.resource_id))
        if rm:
            rm.status = "failed"
            rm.error = reason


async def latest_roadmap(db: AsyncSession, user_id: uuid.UUID) -> Roadmap:
    rm = (
        await db.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user_id)
            .options(selectinload(Roadmap.items))
            .order_by(Roadmap.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if rm is None:
        raise NotFound("No roadmap yet. Create one with POST /roadmaps.")
    return rm


async def get_item_for_user(db: AsyncSession, user_id: uuid.UUID, item_id: int) -> tuple[RoadmapItem, Roadmap]:
    row = (
        await db.execute(
            select(RoadmapItem, Roadmap)
            .join(Roadmap, Roadmap.id == RoadmapItem.roadmap_id)
            .where(RoadmapItem.id == item_id, Roadmap.user_id == user_id)
        )
    ).first()
    if row is None:
        raise NotFound("Roadmap item not found")
    return row[0], row[1]


async def set_item_completed(db: AsyncSession, user_id: uuid.UUID, item_id: int, completed: bool) -> RoadmapItem:
    item, rm = await get_item_for_user(db, user_id, item_id)
    was_done = item.completed_at is not None
    if completed == was_done:
        return item
    item.completed_at = datetime.now(UTC) if completed else None
    in_week = (
        await db.execute(
            select(func.count())
            .select_from(RoadmapItem)
            .where(RoadmapItem.roadmap_id == rm.id, RoadmapItem.week == item.week)
        )
    ).scalar_one()
    per_item_minutes = max(15, round(rm.hours_per_week * 60 / max(1, int(in_week))))
    await record_activity(
        db,
        user_id,
        items_delta=1 if completed else -1,
        minutes_delta=per_item_minutes if completed else -per_item_minutes,
    )
    if item.skill_slug:
        await _sync_roadmap_skill(db, user_id, rm, item.skill_slug)
    await db.flush()
    return item


async def _sync_roadmap_skill(db: AsyncSession, user_id: uuid.UUID, rm: Roadmap, slug: str) -> None:
    """When every topic for a skill is completed, record it as self-learned (level 2); undo if unchecked."""
    items = (
        (await db.execute(select(RoadmapItem).where(RoadmapItem.roadmap_id == rm.id, RoadmapItem.skill_slug == slug)))
        .scalars()
        .all()
    )
    all_done = bool(items) and all(i.completed_at for i in items)
    skill = (await db.execute(select(Skill).where(Skill.slug == slug))).scalar_one_or_none()
    if skill is None:
        tax = get_taxonomy()
        skill = Skill(slug=slug, name=tax.name(slug), category=tax.category(slug), aliases=[])
        db.add(skill)
        await db.flush()
    us = (
        await db.execute(select(UserSkill).where(UserSkill.user_id == user_id, UserSkill.skill_id == skill.id))
    ).scalar_one_or_none()
    if all_done:
        if us is None:
            db.add(UserSkill(user_id=user_id, skill_id=skill.id, level=2, source="self", raw_name="roadmap"))
        elif us.level < 2:
            us.level, us.source, us.raw_name = 2, "self", f"roadmap:{us.level}"
    elif us is not None and us.source == "self" and (us.raw_name or "").startswith("roadmap"):
        prev = (us.raw_name or "").split(":")
        if len(prev) == 2 and prev[1].isdigit():
            us.level, us.source, us.raw_name = int(prev[1]), "resume", None
        else:
            await db.delete(us)


def roadmap_to_dict(rm: Roadmap) -> dict[str, Any]:
    weeks: dict[int, dict[str, Any]] = {}
    meta = {w["week"]: w for w in (rm.weeks_json or [])}
    for it in rm.items:
        w = weeks.setdefault(
            it.week,
            {
                "week": it.week,
                "theme": meta.get(it.week, {}).get("theme", ""),
                "kind": meta.get(it.week, {}).get("kind", "learn"),
                "items": [],
                "mini_project": None,
            },
        )
        entry = {
            "id": it.id,
            "topic": it.topic,
            "skill_slug": it.skill_slug,
            "resource_title": it.resource_title,
            "resource_url": it.resource_url,
            "mini_project": it.mini_project,
            "completed": it.completed_at is not None,
            "completed_at": it.completed_at.isoformat() if it.completed_at else None,
        }
        if it.mini_project:
            w["mini_project"] = entry
        else:
            w["items"].append(entry)
            extra = next((t for t in meta.get(it.week, {}).get("topics", []) if t["skill"] == it.skill_slug), None)
            entry["resources"] = extra.get("resources", []) if extra else []
    total = len(rm.items)
    done = sum(1 for i in rm.items if i.completed_at)
    return {
        "id": str(rm.id),
        "role_id": rm.role_id,
        "status": rm.status,
        "error": rm.error,
        "weeks_per_plan": rm.weeks_per_plan,
        "hours_per_week": rm.hours_per_week,
        "created_at": rm.created_at.isoformat(),
        "weeks": [weeks[k] for k in sorted(weeks)],
        "completion": {"done": done, "total": total, "percent": round(done / total * 100, 1) if total else 0.0},
    }
