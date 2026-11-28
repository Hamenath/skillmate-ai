"""Resume-to-job matching: embedding cosine similarity (pgvector) then city/experience re-ranking."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import get_embedding_service
from app.ai.skill_normalizer import get_taxonomy
from app.core.errors import NotFound
from app.models import Job, Profile, Role
from app.services.resumes import latest_done_resume
from app.services.skills import user_skill_levels

TOP_K = 50
CITY_BOOST = 1.10
EXPERIENCE_BOOST = 1.05
LEVELS = ("fresher", "junior", "mid")


def job_embedding_text(title: str, skills: list[str], description: str) -> str:
    tax = get_taxonomy()
    names = ", ".join(tax.name(s) for s in skills)
    return f"{title}. Skills: {names}. {names}. {description}"


def resume_embedding_text(skill_slugs: list[str], role_title: str | None, extra: str = "") -> str:
    tax = get_taxonomy()
    names = ", ".join(tax.name(s) for s in skill_slugs)
    return f"{role_title or ''}. Skills: {names}. {names}. {extra}".strip()


async def embed_jobs(db: AsyncSession, only_missing: bool = True) -> int:
    q = select(Job)
    if only_missing:
        q = q.where(Job.embedding.is_(None))
    jobs = list((await db.execute(q)).scalars())
    if not jobs:
        return 0
    vecs = get_embedding_service().embed([job_embedding_text(j.title, j.skills, j.description) for j in jobs])
    for j, v in zip(jobs, vecs, strict=True):
        j.embedding = v
    await db.flush()
    return len(jobs)


async def match_jobs(
    db: AsyncSession, user_id: uuid.UUID, limit: int, offset: int, city: str | None = None
) -> dict[str, Any]:
    resume = await latest_done_resume(db, user_id)
    if resume is None:
        raise NotFound("Upload a resume first so we can match jobs to your skills.", code="no_resume")
    levels = await user_skill_levels(db, user_id)
    user_skills = [s for s, lvl in levels.items() if lvl > 0 and not s.startswith("custom-")]
    profile = await db.get(Profile, user_id)
    role = await db.get(Role, profile.target_role_id) if profile and profile.target_role_id else None
    parsed = resume.parsed_json or {}
    extra = " ".join(e.get("title", "") for e in parsed.get("experience", []))
    vec = get_embedding_service().embed([resume_embedding_text(user_skills, role.title if role else None, extra)])[0]

    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        dist = Job.embedding.cosine_distance(vec)  # type: ignore[attr-defined]
        rows = (
            await db.execute(select(Job, dist.label("d")).where(Job.embedding.is_not(None)).order_by(dist).limit(TOP_K))
        ).all()
        candidates = [(j, 1.0 - float(d)) for j, d in rows]
    else:
        jobs = list((await db.execute(select(Job).where(Job.embedding.is_not(None)))).scalars())
        if jobs:
            m = np.asarray([j.embedding for j in jobs], dtype=np.float32)
            q = np.asarray(vec, dtype=np.float32)
            sims = (m @ q) / (np.linalg.norm(m, axis=1) * (np.linalg.norm(q) or 1.0) + 1e-9)
            idx = np.argsort(-sims)[:TOP_K]
            candidates = [(jobs[i], float(sims[i])) for i in idx]
        else:
            candidates = []

    cities = {c.lower() for c in (profile.preferred_cities if profile else [])}
    exp = profile.experience_level if profile else "fresher"
    user_set = set(user_skills)
    results = []
    for job, sim in candidates:
        if city and job.location.lower() != city.lower():
            continue
        city_match = job.location.lower() in cities
        exp_match = job.experience_level == exp
        score = sim * (CITY_BOOST if city_match else 1.0) * (EXPERIENCE_BOOST if exp_match else 1.0)
        matched = [s for s in job.skills if s in user_set]
        results.append(
            {
                "job": job,
                "similarity": round(sim, 4),
                "score": round(score, 4),
                "fit_percent": round(max(0.0, min(1.0, score)) * 100, 1),
                "city_match": city_match,
                "experience_match": exp_match,
                "matched_skills": matched,
                "missing_skills": [s for s in job.skills if s not in user_set],
            }
        )
    results.sort(key=lambda r: (-r["score"], r["job"].id))
    return {"total": len(results), "items": results[offset : offset + limit]}


async def get_job(db: AsyncSession, job_id: int) -> Job:
    job = await db.get(Job, job_id)
    if job is None:
        raise NotFound("Job not found")
    return job


# ---- Import ------------------------------------------------------------------------------------

REQUIRED_FIELDS = ("title", "company", "location", "description")


def _normalize_job_record(rec: dict[str, Any]) -> dict[str, Any]:
    missing = [f for f in REQUIRED_FIELDS if not str(rec.get(f) or "").strip()]
    if missing:
        raise ValueError(f"missing fields: {', '.join(missing)}")
    tax = get_taxonomy()
    raw_skills = rec.get("skills") or []
    if isinstance(raw_skills, str):
        raw_skills = [s for s in raw_skills.replace(";", ",").split(",") if s.strip()]
    slugs = [tax.lookup(s) or "" for s in raw_skills]
    slugs = [s for s in dict.fromkeys(slugs) if s]
    if not slugs:
        slugs = tax.find_in_text(f"{rec['title']} {rec['description']}")[:12]
    level = str(rec.get("experience_level") or "fresher").lower()
    if level not in LEVELS:
        level = (
            "junior" if level in ("entry", "associate") else "mid" if level in ("senior", "experienced") else "fresher"
        )
    ext = (
        rec.get("external_id")
        or "imp-" + hashlib.sha256(f"{rec['title']}|{rec['company']}|{rec['location']}".encode()).hexdigest()[:16]
    )
    return {
        "external_id": str(ext)[:80],
        "title": str(rec["title"])[:200],
        "company": str(rec["company"])[:200],
        "location": str(rec["location"])[:80],
        "experience_level": level,
        "description": str(rec["description"])[:10000],
        "skills": slugs,
        "url": rec.get("url") or None,
        "is_sample": bool(rec.get("is_sample", False)),
    }


def load_job_file(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        return list(data["jobs"] if isinstance(data, dict) else data)
    if path.suffix.lower() == ".csv":
        return list(csv.DictReader(io.StringIO(text)))
    raise ValueError("Unsupported file type; use .json or .csv")


async def import_jobs(db: AsyncSession, records: list[dict[str, Any]]) -> dict[str, Any]:
    created = updated = 0
    errors: list[str] = []
    for i, rec in enumerate(records):
        try:
            data = _normalize_job_record(rec)
        except ValueError as e:
            errors.append(f"row {i + 1}: {e}")
            continue
        existing = (await db.execute(select(Job).where(Job.external_id == data["external_id"]))).scalar_one_or_none()
        if existing:
            changed = any(getattr(existing, k) != v for k, v in data.items())
            for k, v in data.items():
                setattr(existing, k, v)
            if changed:
                existing.embedding = None
                updated += 1
        else:
            db.add(Job(**data))
            created += 1
    await db.flush()
    embedded = await embed_jobs(db, only_missing=True)
    return {"created": created, "updated": updated, "embedded": embedded, "errors": errors}
