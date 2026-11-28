"""Resume text extraction, LLM-based structured parsing with schema validation, and rubric scoring."""

from __future__ import annotations

import io
import re
import uuid
from typing import Any

import pdfplumber
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import LLMClient
from app.ai.nlp import quantified_lines, word_count
from app.ai.prompts import render

MAX_TEXT_CHARS = 20_000


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class Education(_Lenient):
    institution: str = ""
    degree: str = ""
    field: str = ""
    year: str = ""


class Experience(_Lenient):
    company: str = ""
    title: str = ""
    start: str = ""
    end: str = ""
    bullets: list[str] = Field(default_factory=list, max_length=30)


class Project(_Lenient):
    name: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=2000)
    technologies: list[str] = Field(default_factory=list, max_length=30)


class ParsedResume(_Lenient):
    """Strict output contract for the resume_extract prompt."""

    name: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=40)
    summary: str = Field(default="", max_length=2000)
    skills: list[str] = Field(default_factory=list, max_length=80)
    education: list[Education] = Field(default_factory=list, max_length=10)
    experience: list[Experience] = Field(default_factory=list, max_length=20)
    projects: list[Project] = Field(default_factory=list, max_length=20)
    certifications: list[str] = Field(default_factory=list, max_length=30)
    links: list[str] = Field(default_factory=list, max_length=15)

    @field_validator("skills", "certifications")
    @classmethod
    def _clean_strings(cls, v: list[str]) -> list[str]:
        out = []
        for s in v:
            s = re.sub(r"\s+", " ", str(s)).strip()
            if s and len(s) <= 80:
                out.append(s)
        return out

    @field_validator("links")
    @classmethod
    def _clean_links(cls, v: list[str]) -> list[str]:
        return [s for s in v if re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}(/\S*)?$", s, re.I)]


class TextExtractionError(Exception):
    pass


def extract_pdf_text(data: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if len(pdf.pages) > 10:
                raise TextExtractionError("Resume has more than 10 pages; please upload a shorter resume.")
            text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    except TextExtractionError:
        raise
    except Exception as e:
        raise TextExtractionError(f"Could not read the PDF ({type(e).__name__}). Is it password-protected?") from e
    text = text.replace("\x00", "").strip()
    if len(text) < 50:
        raise TextExtractionError(
            "No selectable text found in the PDF. Scanned images are not supported yet; "
            "please export your resume as a text-based PDF."
        )
    return text[:MAX_TEXT_CHARS]


async def parse_resume(
    client: LLMClient, db: AsyncSession | None, user_id: uuid.UUID | None, text: str
) -> ParsedResume:
    prompt = render("resume_extract", "v1", resume_text=text)
    return await client.generate_json(
        db=db, user_id=user_id, prompt=prompt, schema=ParsedResume, context={"resume_text": text}, max_retries=2
    )


# ---- Scoring -----------------------------------------------------------------------------------

RUBRIC_MAX = {"sections": 25, "quantified": 20, "skills": 20, "length": 15, "formatting": 20}
RUBRIC_LABELS = {
    "sections": "Sections present",
    "quantified": "Quantified achievements",
    "skills": "Skill breadth",
    "length": "Length",
    "formatting": "Formatting & contact",
}


def score_resume(parsed: ParsedResume, text: str, canonical_skill_count: int) -> tuple[int, dict[str, Any]]:
    """Deterministic 0-100 score with a transparent rubric breakdown."""
    present = {
        "contact": bool(parsed.email or parsed.phone),
        "summary": bool(parsed.summary),
        "skills": bool(parsed.skills),
        "education": bool(parsed.education),
        "experience": bool(parsed.experience),
        "projects": bool(parsed.projects),
    }
    weights = {"contact": 3, "summary": 3, "skills": 5, "education": 5, "experience": 5, "projects": 4}
    sections = sum(weights[k] for k, v in present.items() if v)
    # Freshers often have no experience: projects can substitute for half the experience points.
    if not present["experience"] and len(parsed.projects) >= 2:
        sections += 2

    quantified = quantified_lines(text)
    quant = min(20, len(quantified) * 5)

    breadth = min(20, round(canonical_skill_count * 1.25))

    words = word_count(text)
    if 350 <= words <= 800:
        length = 15
    elif 250 <= words < 350 or 800 < words <= 1100:
        length = 10
    elif 150 <= words < 250 or 1100 < words <= 1500:
        length = 6
    else:
        length = 2

    fmt = 0
    fmt += 5 if parsed.email else 0
    fmt += 3 if parsed.phone else 0
    fmt += 4 if any("linkedin" in link.lower() for link in parsed.links) else 0
    fmt += 4 if any("github" in link.lower() for link in parsed.links) else 0
    bullets = sum(len(e.bullets) for e in parsed.experience)
    fmt += 4 if bullets >= 3 or any(p.description for p in parsed.projects) else 0

    parts = {"sections": sections, "quantified": quant, "skills": breadth, "length": length, "formatting": fmt}
    breakdown = {k: {"label": RUBRIC_LABELS[k], "score": v, "max": RUBRIC_MAX[k]} for k, v in parts.items()}
    breakdown["sections"]["missing"] = [k for k, v in present.items() if not v]
    breakdown["quantified"]["examples"] = quantified[:3]
    breakdown["length"]["words"] = words
    total = max(0, min(100, sum(parts.values())))
    return total, breakdown


class ResumeFeedback(_Lenient):
    class Fix(_Lenient):
        area: str = Field(max_length=60)
        issue: str = Field(max_length=300)
        suggestion: str = Field(max_length=500)
        priority: str = "medium"

        @field_validator("priority")
        @classmethod
        def _prio(cls, v: str) -> str:
            return v if v in ("high", "medium", "low") else "medium"

    summary: str = Field(default="", max_length=600)
    strengths: list[str] = Field(default_factory=list, max_length=8)
    fixes: list[Fix] = Field(min_length=1, max_length=10)
