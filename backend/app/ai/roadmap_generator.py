"""Roadmap generation: order gap skills by prerequisites and weight, pack them into weeks by effort,
let the LLM fill topics and mini-projects, then validate coverage and resolve resources safely."""

from __future__ import annotations

import hashlib
import heapq
import json
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import LLMClient, LLMOutputError
from app.ai.prompts import render

# Domains whose links we accept from the model (in addition to every domain in curated role resources).
TRUSTED_DOMAINS = {
    "docs.python.org",
    "developer.mozilla.org",
    "react.dev",
    "web.dev",
    "kaggle.com",
    "www.kaggle.com",
    "huggingface.co",
    "pytorch.org",
    "www.tensorflow.org",
    "scikit-learn.org",
    "docs.docker.com",
    "kubernetes.io",
    "learn.microsoft.com",
    "docs.aws.amazon.com",
    "cloud.google.com",
    "www.freecodecamp.org",
    "www.youtube.com",
    "ocw.mit.edu",
    "www.khanacademy.org",
    "github.com",
    "docs.github.com",
    "www.postgresql.org",
}


@dataclass(frozen=True)
class GapSkill:
    slug: str
    name: str
    weight: float
    status: str  # missing | weak


def order_skills(skills: list[GapSkill], prerequisites: dict[str, list[str]]) -> list[GapSkill]:
    """Topological order (prerequisites first) restricted to the gap set; ties broken by weight desc."""
    by_slug = {s.slug: s for s in skills}
    deps = {s.slug: {p for p in prerequisites.get(s.slug, []) if p in by_slug and p != s.slug} for s in skills}
    indeg = {k: len(v) for k, v in deps.items()}
    dependents: dict[str, list[str]] = {k: [] for k in deps}
    for k, v in deps.items():
        for p in v:
            dependents[p].append(k)
    heap = [(-by_slug[k].weight, k) for k, d in indeg.items() if d == 0]
    heapq.heapify(heap)
    out: list[GapSkill] = []
    while heap:
        _, k = heapq.heappop(heap)
        out.append(by_slug[k])
        for d in dependents[k]:
            indeg[d] -= 1
            if indeg[d] == 0:
                heapq.heappush(heap, (-by_slug[d].weight, d))
    if len(out) < len(skills):  # cycle: append the rest by weight
        rest = sorted((s for s in skills if s not in out), key=lambda s: -s.weight)
        out.extend(rest)
    return out


def effort_hours(skill: GapSkill) -> float:
    base = 6.0 + skill.weight * 0.5
    return base / 2 if skill.status == "weak" else base


def build_skeleton(
    skills: list[GapSkill], weeks: int, hours_per_week: int, fallback: list[GapSkill]
) -> list[dict[str, Any]]:
    """Distribute ordered skills over `weeks`. Every skill appears exactly once as a learning topic."""
    if weeks < 1:
        raise ValueError("weeks must be >= 1")
    plan: list[list[GapSkill]] = [[] for _ in range(weeks)]
    if skills:
        total = sum(effort_hours(s) for s in skills)
        target = total / weeks
        w = 0
        load = 0.0
        for i, s in enumerate(skills):
            remaining_skills = len(skills) - i
            remaining_weeks = weeks - w
            # move on when this week is full, but never leave later weeks unable to receive a skill
            if plan[w] and (load >= target or remaining_skills <= remaining_weeks - 1) and w < weeks - 1:
                w += 1
                load = 0.0
            plan[w].append(s)
            load += effort_hours(s)
    skeleton = []
    practice_pool = (skills or fallback)[:]
    for i, bucket in enumerate(plan, start=1):
        entry: dict[str, Any] = {"week": i, "hours": hours_per_week, "is_last": i == weeks}
        if bucket:
            entry["skills"] = [{"slug": s.slug, "name": s.name, "status": s.status} for s in bucket]
            entry["kind"] = "learn"
        else:
            pick = practice_pool[(i - 1) % len(practice_pool)] if practice_pool else None
            entry["skills"] = [{"slug": pick.slug, "name": pick.name, "status": "practice"}] if pick else []
            entry["kind"] = "practice"
        skeleton.append(entry)
    return skeleton


# ---- LLM output contract -------------------------------------------------------------------------


class _M(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class FillTopic(_M):
    skill: str = Field(max_length=80)
    topic: str = Field(min_length=3, max_length=300)
    resource_title: str = Field(default="", max_length=300)
    resource_url: str = Field(default="", max_length=500)


class FillWeek(_M):
    week: int = Field(ge=1, le=52)
    theme: str = Field(default="", max_length=200)
    topics: list[FillTopic] = Field(min_length=1, max_length=12)
    mini_project: str = Field(min_length=10, max_length=1000)


class RoadmapFill(_M):
    weeks: list[FillWeek] = Field(min_length=1, max_length=52)


def validate_plan(weeks: list[dict[str, Any]], required_slugs: set[str]) -> list[str]:
    """Return the required (missing) skill slugs that do not appear in any week's topics."""
    present = {t.get("skill") for w in weeks for t in w.get("topics", [])}
    return sorted(required_slugs - present)


def safe_resource(url: str, title: str, query: str, allowed: set[str]) -> tuple[str, str | None]:
    """Accept only HTTPS links on allowed domains; otherwise return a 'search:' marker instead of a URL."""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        parsed = None
    if (
        parsed
        and parsed.scheme == "https"
        and parsed.hostname
        and (parsed.hostname in allowed or parsed.hostname.removeprefix("www.") in allowed)
    ):
        return (title or parsed.hostname), url.strip()
    return f"search: {query}", None


def cache_key(role_slug: str, weeks: int, hours: int, skills: list[GapSkill]) -> str:
    bucket = "<=5" if hours <= 5 else "6-10" if hours <= 10 else "11-15" if hours <= 15 else "16+"
    sig = ",".join(sorted(f"{s.slug}:{s.status}" for s in skills))
    digest = hashlib.sha256(sig.encode()).hexdigest()[:24]
    return f"{role_slug}|{weeks}|{bucket}|{digest}"


async def generate_weeks(
    *,
    client: LLMClient,
    db: AsyncSession | None,
    user_id: uuid.UUID | None,
    role_slug: str,
    role_title: str,
    role_meta: dict[str, Any],
    gap_skills: list[GapSkill],
    fallback_skills: list[GapSkill],
    weeks: int,
    hours_per_week: int,
) -> list[dict[str, Any]]:
    prereqs: dict[str, list[str]] = role_meta.get("prerequisites", {})
    resources: dict[str, list[dict[str, str]]] = role_meta.get("resources", {})
    projects: list[str] = role_meta.get("mini_projects", [])
    ordered = order_skills(gap_skills, prereqs)
    skeleton = build_skeleton(ordered, weeks, hours_per_week, fallback_skills)
    required = {s.slug for s in gap_skills if s.status == "missing"}

    prompt = render(
        "roadmap_fill",
        "v1",
        role_title=role_title,
        hours_per_week=hours_per_week,
        skeleton=json.dumps(
            [{"week": w["week"], "skills": [s["name"] + f" ({s['slug']})" for s in w["skills"]]} for w in skeleton]
        ),
    )
    ctx = {"skeleton": skeleton, "role_projects": projects}
    try:
        filled = await client.generate_json(
            db=db, user_id=user_id, prompt=prompt, schema=RoadmapFill, context=ctx, max_retries=1, temperature=0.4
        )
        llm_weeks = {w.week: w for w in filled.weeks}
    except LLMOutputError:
        llm_weeks = {}

    allowed = set(TRUSTED_DOMAINS)
    for lst in resources.values():
        for r in lst:
            host = urlparse(r.get("url") or "").hostname
            if host:
                allowed.add(host)

    out: list[dict[str, Any]] = []
    for w in skeleton:
        lw = llm_weeks.get(w["week"])
        llm_topics = {t.skill: t for t in (lw.topics if lw else [])}
        topics = []
        for idx, sk in enumerate(w["skills"]):
            t = llm_topics.get(sk["slug"])
            topic_text = (
                t.topic
                if t
                else (
                    f"{sk['name']}: fundamentals and hands-on practice"
                    if sk["status"] != "weak"
                    else f"{sk['name']}: deepen and apply in a small exercise"
                )
            )
            if w["kind"] == "practice":
                topic_text = f"Practice and revise {sk['name']}: solve exercises and polish your projects"
            curated = resources.get(sk["slug"], [])
            primary = curated[(w["week"] + idx) % len(curated)] if curated else None
            if primary:
                r_title, r_url = primary["title"], primary["url"]
            elif t and t.resource_url:
                r_title, r_url = safe_resource(t.resource_url, t.resource_title, f"{sk['name']} tutorial", allowed)
            else:
                r_title, r_url = f"search: {sk['name']} tutorial", None
            topics.append(
                {
                    "skill": sk["slug"],
                    "name": sk["name"],
                    "status": sk["status"],
                    "topic": topic_text,
                    "resource_title": r_title,
                    "resource_url": r_url,
                    "resources": [{"title": r["title"], "url": r["url"]} for r in curated[:3]],
                }
            )
        if lw and lw.mini_project:
            project = lw.mini_project
        elif w["is_last"] and projects:
            project = f"Capstone: {projects[0]}"
        else:
            project = (
                f"Build a small project applying {', '.join(s['name'] for s in w['skills'])} and publish it on GitHub."
            )
        out.append(
            {
                "week": w["week"],
                "kind": w["kind"],
                "hours": hours_per_week,
                "theme": (lw.theme if lw and lw.theme else " & ".join(s["name"] for s in w["skills"][:3])),
                "topics": topics,
                "mini_project": project,
            }
        )

    missing_from_plan = validate_plan(out, required)
    if missing_from_plan:  # pragma: no cover - build_skeleton guarantees coverage; defensive
        raise ValueError(f"Roadmap is missing required skills: {missing_from_plan}")
    return out
