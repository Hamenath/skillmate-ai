"""Mock interview engine: question selection, rubric scoring, LLM follow-ups and the final report."""

from __future__ import annotations

import json
import random
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import LLMClient
from app.ai.prompts import render

DIMENSIONS = ("correctness", "depth", "clarity")


class _M(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class TurnScore(_M):
    correctness: int = Field(ge=0, le=10)
    depth: int = Field(ge=0, le=10)
    clarity: int = Field(ge=0, le=10)
    feedback: str = Field(min_length=1, max_length=2000)
    missed_points: list[str] = Field(default_factory=list, max_length=20)

    @property
    def average(self) -> float:
        return round((self.correctness + self.depth + self.clarity) / 3, 2)


class FollowUp(_M):
    question: str = Field(min_length=10, max_length=500)
    skill: str = Field(default="", max_length=80)

    @field_validator("question")
    @classmethod
    def _one_question(cls, v: str) -> str:
        return v.strip()


class StudyItem(_M):
    topic: str = Field(max_length=120)
    why: str = Field(max_length=300)
    action: str = Field(max_length=400)


class InterviewReport(_M):
    summary: str = Field(max_length=800)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    weaknesses: list[str] = Field(default_factory=list, max_length=6)
    study_plan: list[StudyItem] = Field(min_length=3, max_length=3)


def select_questions(bank: list[dict[str, Any]], n: int, focus_skills: list[str], seed: str) -> list[dict[str, Any]]:
    """Pick n distinct bank questions: about half on the user's gap skills, rest spread across topics."""
    rng = random.Random(seed)
    pool = bank[:]
    rng.shuffle(pool)
    focus = [q for q in pool if q["skill"] in set(focus_skills)]
    chosen: list[dict[str, Any]] = []
    used_skills: set[str] = set()
    for q in focus:
        if len(chosen) >= (n + 1) // 2:
            break
        if q["skill"] not in used_skills:
            chosen.append(q)
            used_skills.add(q["skill"])
    for q in pool:
        if len(chosen) >= n:
            break
        if q not in chosen and q["skill"] not in used_skills:
            chosen.append(q)
            used_skills.add(q["skill"])
    for q in pool:  # small banks: allow repeated skills
        if len(chosen) >= n:
            break
        if q not in chosen:
            chosen.append(q)
    order = {"easy": 0, "medium": 1, "hard": 2}
    chosen.sort(key=lambda q: order.get(q.get("difficulty", "medium"), 1))
    return chosen


async def score_turn(
    client: LLMClient,
    db: AsyncSession | None,
    user_id: uuid.UUID | None,
    *,
    role_title: str,
    question: str,
    key_points: list[str],
    answer: str,
) -> TurnScore:
    prompt = render(
        "interview_score",
        "v1",
        role_title=role_title,
        question=question,
        key_points=", ".join(key_points) or "(none provided)",
        answer=answer,
    )
    return await client.generate_json(
        db=db,
        user_id=user_id,
        prompt=prompt,
        schema=TurnScore,
        context={"answer": answer, "key_points": key_points},
        temperature=0.0,
    )


async def follow_up(
    client: LLMClient,
    db: AsyncSession | None,
    user_id: uuid.UUID | None,
    *,
    role_title: str,
    question: str,
    answer: str,
    skill: str,
    skill_name: str,
    missed: list[str],
) -> FollowUp:
    prompt = render("interview_followup", "v1", role_title=role_title, question=question, answer=answer)
    return await client.generate_json(
        db=db,
        user_id=user_id,
        prompt=prompt,
        schema=FollowUp,
        context={"skill": skill, "skill_name": skill_name, "missed_points": missed},
        temperature=0.5,
    )


def overall_score(turn_avgs: list[float]) -> float:
    return round(sum(turn_avgs) / len(turn_avgs) * 10, 1) if turn_avgs else 0.0


async def final_report(
    client: LLMClient,
    db: AsyncSession | None,
    user_id: uuid.UUID | None,
    *,
    role_title: str,
    turns: list[dict[str, Any]],
) -> dict[str, Any]:
    overall = overall_score([t["avg"] for t in turns])
    dims = {d: round(sum(t["score"][d] for t in turns) / len(turns), 1) if turns else 0.0 for d in DIMENSIONS}
    transcript = "\n\n".join(f"Q{i + 1}: {t['question']}\nA: {t['answer']}" for i, t in enumerate(turns))
    prompt = render(
        "interview_report",
        "v1",
        role_title=role_title,
        scores=json.dumps([{"q": i + 1, "skill": t["skill_name"], "avg": t["avg"]} for i, t in enumerate(turns)]),
        transcript=transcript[:15000],
    )
    rep = await client.generate_json(
        db=db, user_id=user_id, prompt=prompt, schema=InterviewReport, context={"turns": turns, "overall": overall}
    )
    return {"overall": overall, "dimensions": dims, "questions": len(turns), **rep.model_dump()}
