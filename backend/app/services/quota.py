"""Per-user daily LLM quota by plan (free: 20/day, pro: 200/day by default)."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import TooManyRequests
from app.models import UsageEvent, User


def _today_start() -> datetime:
    return datetime.combine(datetime.now(UTC).date(), time.min, tzinfo=UTC)


async def llm_calls_today(db: AsyncSession, user: User) -> int:
    q = (
        select(func.count())
        .select_from(UsageEvent)
        .where(UsageEvent.user_id == user.id, UsageEvent.kind == "llm_call", UsageEvent.created_at >= _today_start())
    )
    return int((await db.execute(q)).scalar_one())


async def ensure_llm_quota(db: AsyncSession, user: User, expected_calls: int = 1) -> None:
    limit = get_settings().daily_llm_quota(user.plan)
    used = await llm_calls_today(db, user)
    if used + expected_calls > limit:
        reset_in = int((_today_start() + timedelta(days=1) - datetime.now(UTC)).total_seconds())
        raise TooManyRequests(
            f"Daily AI quota reached ({limit} calls/day on the {user.plan} plan). Try again tomorrow.",
            code="quota_exceeded",
            details={"limit": limit, "used": used, "reset_in_seconds": reset_in},
            headers={"Retry-After": str(reset_in)},
        )
