"""Role catalog (DB) and role metadata/question bank (data files)."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFound
from app.models import Role


async def list_roles(db: AsyncSession) -> list[Role]:
    return list((await db.execute(select(Role).order_by(Role.title))).scalars())


async def get_role_by_slug(db: AsyncSession, slug: str) -> Role:
    role = (await db.execute(select(Role).where(Role.slug == slug))).scalar_one_or_none()
    if role is None:
        raise NotFound(f"Role '{slug}' not found")
    return role


@lru_cache(maxsize=64)
def question_bank(role_slug: str) -> list[dict[str, Any]]:
    path = get_settings().data_dir / "questions" / f"{role_slug}.json"
    if not path.exists():
        return []
    return list(json.loads(path.read_text())["questions"])
