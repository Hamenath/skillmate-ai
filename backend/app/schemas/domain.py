from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORM


class ProfileIn(BaseModel):
    education: str | None = Field(default=None, max_length=300)
    experience_level: Literal["fresher", "junior", "mid"] = "fresher"
    target_role_slug: str | None = Field(default=None, max_length=80)
    preferred_cities: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("preferred_cities")
    @classmethod
    def _cities(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for c in v:
            c = c.strip()[:60]
            if c and c.lower() not in {x.lower() for x in out}:
                out.append(c)
        return out


class ProfileOut(BaseModel):
    education: str | None
    experience_level: str
    target_role_id: int | None
    target_role_slug: str | None
    preferred_cities: list[str]
    updated_at: datetime | None
    onboarded: bool
    llm_provider: str
    llm_calls_today: int
    llm_daily_quota: int


class RoleSummary(ORM):
    id: int
    slug: str
    title: str
    description: str


class RoleDetail(RoleSummary):
    required_skills: list[dict[str, Any]]
    prerequisites: dict[str, list[str]]
    mini_projects: list[str]
    question_count: int


class ResumeOut(ORM):
    id: uuid.UUID
    original_filename: str
    size_bytes: int
    status: str
    score: int | None
    error: str | None
    created_at: datetime


class ResumeDetail(ResumeOut):
    parsed_json: dict[str, Any] | None
    feedback_json: dict[str, Any] | None


class AnalyzeIn(BaseModel):
    role_slug: str = Field(min_length=1, max_length=80)


class GapSkillOut(BaseModel):
    slug: str
    name: str
    category: str
    weight: float
    level: int
    coverage: float


class GapSnapshotOut(BaseModel):
    id: uuid.UUID
    role_id: int
    role_slug: str | None = None
    role_title: str | None = None
    readiness: float
    matched: list[GapSkillOut]
    weak: list[GapSkillOut]
    missing: list[GapSkillOut]
    by_category: dict[str, float]
    created_at: datetime


class GapHistoryPoint(BaseModel):
    id: uuid.UUID
    role_id: int
    readiness: float
    matched: int
    weak: int
    missing: int
    created_at: datetime


class RoadmapIn(BaseModel):
    role_slug: str = Field(min_length=1, max_length=80)
    weeks: int = Field(default=8, ge=1, le=24)
    hours_per_week: int = Field(default=8, ge=1, le=60)


class RoadmapItemPatch(BaseModel):
    completed: bool


class InterviewIn(BaseModel):
    role_slug: str = Field(min_length=1, max_length=80)


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=5000)


class JobOut(ORM):
    id: int
    title: str
    company: str
    location: str
    experience_level: str
    description: str
    skills: list[str]
    url: str | None
    is_sample: bool


class JobMatchOut(BaseModel):
    job: JobOut
    similarity: float
    score: float
    fit_percent: float
    city_match: bool
    experience_match: bool
    matched_skills: list[str]
    missing_skills: list[str]
