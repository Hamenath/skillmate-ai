"""Activity log, streaks and the progress summary."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ActivityLog, GapSnapshot, Interview, Profile, Roadmap, RoadmapItem


def today() -> date:
    return datetime.now(UTC).date()


async def record_activity(
    db: AsyncSession, user_id: uuid.UUID, *, items_delta: int, minutes_delta: int, on: date | None = None
) -> None:
    d = on or today()
    row = (
        await db.execute(select(ActivityLog).where(ActivityLog.user_id == user_id, ActivityLog.date == d))
    ).scalar_one_or_none()
    if row is None:
        row = ActivityLog(user_id=user_id, date=d, minutes=0, items_completed=0)
        db.add(row)
    row.items_completed = max(0, (row.items_completed or 0) + items_delta)
    row.minutes = max(0, (row.minutes or 0) + minutes_delta)


def compute_streaks(active_days: set[date], ref: date) -> tuple[int, int]:
    """(current, longest). Current counts consecutive active days ending today, or yesterday if today is idle."""
    if not active_days:
        return 0, 0
    longest = run = 0
    prev: date | None = None
    for d in sorted(active_days):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        longest = max(longest, run)
        prev = d
    cur = 0
    day = ref if ref in active_days else ref - timedelta(days=1)
    while day in active_days:
        cur += 1
        day -= timedelta(days=1)
    return cur, longest


async def progress_summary(db: AsyncSession, user_id: uuid.UUID) -> dict[str, Any]:
    prof = await db.get(Profile, user_id)
    snaps_q = select(GapSnapshot).where(GapSnapshot.user_id == user_id)
    if prof and prof.target_role_id:
        snaps_q = snaps_q.where(GapSnapshot.role_id == prof.target_role_id)
    snaps = list((await db.execute(snaps_q.order_by(GapSnapshot.created_at).limit(200))).scalars())
    trend = [{"date": s.created_at.isoformat(), "readiness": s.readiness, "role_id": s.role_id} for s in snaps]

    logs = list((await db.execute(select(ActivityLog).where(ActivityLog.user_id == user_id))).scalars())
    active = {log.date for log in logs if log.items_completed > 0}
    current, longest = compute_streaks(active, today())
    since = today() - timedelta(days=13)
    by_day = {log.date: log for log in logs}
    activity = [
        {
            "date": (since + timedelta(days=i)).isoformat(),
            "items_completed": by_day[since + timedelta(days=i)].items_completed
            if since + timedelta(days=i) in by_day
            else 0,
            "minutes": by_day[since + timedelta(days=i)].minutes if since + timedelta(days=i) in by_day else 0,
        }
        for i in range(14)
    ]

    rm = (
        await db.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user_id, Roadmap.status == "done")
            .order_by(Roadmap.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    completion = {"done": 0, "total": 0, "percent": 0.0}
    next_items: list[dict[str, Any]] = []
    if rm:
        items = list(
            (
                await db.execute(
                    select(RoadmapItem)
                    .where(RoadmapItem.roadmap_id == rm.id)
                    .order_by(RoadmapItem.week, RoadmapItem.id)
                )
            ).scalars()
        )
        done = sum(1 for i in items if i.completed_at)
        completion = {"done": done, "total": len(items), "percent": round(done / len(items) * 100, 1) if items else 0.0}
        next_items = [
            {"id": i.id, "week": i.week, "topic": i.topic, "skill_slug": i.skill_slug, "resource_url": i.resource_url}
            for i in items
            if not i.completed_at
        ][:5]

    last_iv = (
        await db.execute(
            select(Interview)
            .where(Interview.user_id == user_id, Interview.status == "completed")
            .order_by(Interview.completed_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return {
        "readiness": snaps[-1].readiness if snaps else None,
        "readiness_change": round(snaps[-1].readiness - snaps[0].readiness, 2) if len(snaps) > 1 else 0.0,
        "readiness_trend": trend,
        "streak": {"current": current, "longest": longest, "active_today": today() in active},
        "completion": completion,
        "next_items": next_items,
        "activity_14d": activity,
        "total_minutes": sum(log.minutes for log in logs),
        "last_interview": (
            {
                "id": str(last_iv.id),
                "overall": (last_iv.report_json or {}).get("overall"),
                "completed_at": last_iv.completed_at.isoformat() if last_iv.completed_at else None,
            }
            if last_iv
            else None
        ),
        "roadmap_id": str(rm.id) if rm else None,
    }
