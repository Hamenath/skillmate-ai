"""User skill persistence: normalize raw skills, infer levels, upsert user_skills (custom skills flagged)."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.resume_parser import ParsedResume
from app.ai.skill_normalizer import NormalizedSkill, get_normalizer, get_taxonomy
from app.models import Skill, UserSkill


def infer_levels(parsed: ParsedResume, normalized: list[NormalizedSkill]) -> dict[str, int]:
    """Level 0-3 per skill key: listed=1, used in a project/experience=2, used in 2+ entries or with metrics=3."""
    tax = get_taxonomy()
    entries: list[tuple[str, bool]] = []
    for e in parsed.experience:
        body = " ".join([e.title, *e.bullets])
        entries.append((body, bool(re.search(r"\d", " ".join(e.bullets)))))
    for p in parsed.projects:
        entries.append((" ".join([p.name, p.description, *p.technologies]), False))
    entry_slugs = [(set(tax.find_in_text(body)), metric) for body, metric in entries]
    entry_text = [body.lower() for body, _ in entries]
    levels: dict[str, int] = {}
    for n in normalized:
        key = n.slug or _custom_slug(n.name)
        if n.slug:
            uses = [metric for slugs, metric in entry_slugs if n.slug in slugs]
        else:
            uses = [entries[i][1] for i, t in enumerate(entry_text) if n.name.lower() in t]
        level = 1
        if uses:
            level = 2
            if len(uses) >= 2 or any(uses):
                level = 3
        levels[key] = max(levels.get(key, 0), level)
    return levels


def _custom_slug(name: str) -> str:
    return "custom-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]


async def _skill_id_map(db: AsyncSession, slugs: list[str]) -> dict[str, int]:
    if not slugs:
        return {}
    rows = (await db.execute(select(Skill.slug, Skill.id).where(Skill.slug.in_(slugs)))).all()
    return {s: i for s, i in rows}


async def save_resume_skills(db: AsyncSession, user_id: uuid.UUID, parsed: ParsedResume) -> list[dict[str, object]]:
    raws = list(parsed.skills)
    for p in parsed.projects:
        raws += p.technologies
    normalized = get_normalizer().normalize_many(raws)
    levels = infer_levels(parsed, normalized)
    tax = get_taxonomy()

    canonical = [n for n in normalized if n.slug]
    unknown = [n for n in normalized if not n.slug]
    ids = await _skill_id_map(db, [n.slug for n in canonical if n.slug])
    for n in canonical:  # taxonomy skill not yet seeded (should not happen after `make seed`)
        if n.slug and n.slug not in ids:
            sk = Skill(slug=n.slug, name=n.name, category=tax.category(n.slug), aliases=[])
            db.add(sk)
            await db.flush()
            ids[n.slug] = sk.id
    custom_slugs = [_custom_slug(n.name) for n in unknown]
    existing_custom = await _skill_id_map(db, custom_slugs)
    for n, cs in zip(unknown, custom_slugs, strict=True):
        if cs not in existing_custom:
            sk = Skill(
                slug=cs,
                name=f"{n.name} [{cs[-8:]}]" if await _name_taken(db, n.name) else n.name,
                category="custom",
                aliases=[],
                is_custom=True,
            )
            db.add(sk)
            await db.flush()
            existing_custom[cs] = sk.id

    # The latest resume replaces resume-derived skills; self-assessed skills are kept.
    await db.execute(delete(UserSkill).where(UserSkill.user_id == user_id, UserSkill.source == "resume"))
    self_skill_ids = set(
        (
            await db.execute(select(UserSkill.skill_id).where(UserSkill.user_id == user_id, UserSkill.source == "self"))
        ).scalars()
    )
    out: list[dict[str, object]] = []
    for n in normalized:
        key = n.slug or _custom_slug(n.name)
        sid = ids.get(key) or existing_custom.get(key)
        if sid is None or sid in self_skill_ids:
            continue
        db.add(
            UserSkill(
                user_id=user_id,
                skill_id=sid,
                level=levels.get(key, 1),
                source="resume",
                needs_review=n.slug is None,
                raw_name=n.raw[:120],
            )
        )
        out.append(
            {
                "raw": n.raw,
                "slug": n.slug,
                "name": n.name,
                "method": n.method,
                "score": n.score,
                "level": levels.get(key, 1),
                "needs_review": n.slug is None,
                "category": tax.category(n.slug) if n.slug else "custom",
            }
        )
    await db.flush()
    return out


async def _name_taken(db: AsyncSession, name: str) -> bool:
    return (await db.execute(select(Skill.id).where(Skill.name == name))).first() is not None


async def user_skill_levels(db: AsyncSession, user_id: uuid.UUID) -> dict[str, int]:
    rows = (
        await db.execute(
            select(Skill.slug, UserSkill.level)
            .join(Skill, Skill.id == UserSkill.skill_id)
            .where(UserSkill.user_id == user_id)
        )
    ).all()
    out: dict[str, int] = {}
    for slug, level in rows:
        out[slug] = max(out.get(slug, 0), level)
    return out
