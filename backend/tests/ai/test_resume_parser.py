import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.ai.llm_client import extract_json
from app.ai.providers.mock import parse_resume_text, split_sections
from app.ai.resume_parser import ParsedResume, TextExtractionError, extract_pdf_text, score_resume

FIX = Path(__file__).parents[1] / "fixtures"


def test_extract_text_from_fixture_pdf() -> None:
    text = extract_pdf_text((FIX / "sample_resume.pdf").read_bytes())
    assert "Priya Raman" in text and "FastAPI" in text


def test_extract_text_rejects_garbage_and_empty() -> None:
    with pytest.raises(TextExtractionError):
        extract_pdf_text(b"%PDF-1.4 garbage that is not a real pdf")
    from io import BytesIO

    from reportlab.pdfgen import canvas

    buf = BytesIO()
    c = canvas.Canvas(buf)
    c.showPage()
    c.save()
    with pytest.raises(TextExtractionError, match="No selectable text"):
        extract_pdf_text(buf.getvalue())


def test_mock_parse_matches_expected_fixture() -> None:
    text = extract_pdf_text((FIX / "sample_resume.pdf").read_bytes())
    parsed = ParsedResume.model_validate(parse_resume_text(text))
    expected = json.loads((FIX / "sample_resume.expected.json").read_text())
    assert parsed.name == expected["name"]
    assert parsed.email == expected["email"]
    assert set(expected["skills_subset"]) <= set(parsed.skills)
    assert [e.company for e in parsed.experience] == expected["companies"]
    assert [p.name for p in parsed.projects] == expected["projects"]
    assert parsed.education[0].degree == expected["degree"]


def test_parsed_resume_validator_cleans_and_rejects() -> None:
    p = ParsedResume.model_validate(
        {
            "skills": ["  Python  ", "", "x" * 100],
            "links": ["github.com/me", "javascript:alert(1)"],
            "unexpected": "ignored",
        }
    )
    assert p.skills == ["Python"]
    assert p.links == ["github.com/me"]
    with pytest.raises(ValidationError):
        ParsedResume.model_validate({"education": "not a list"})
    with pytest.raises(ValidationError):
        ParsedResume.model_validate({"skills": ["s"] * 100})


@pytest.mark.parametrize("raw", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure! Here it is: {"a": 1} hope it helps'])
def test_extract_json_tolerates_fences_and_prose(raw: str) -> None:
    assert extract_json(raw) == {"a": 1}


def test_extract_json_raises_on_non_json() -> None:
    with pytest.raises(json.JSONDecodeError):
        extract_json("no json here")


def test_score_resume_rubric() -> None:
    text = extract_pdf_text((FIX / "sample_resume.pdf").read_bytes())
    parsed = ParsedResume.model_validate(parse_resume_text(text))
    score, rubric = score_resume(parsed, text, canonical_skill_count=20)
    assert 50 <= score <= 100
    assert score == sum(v["score"] for v in rubric.values())
    assert all(0 <= v["score"] <= v["max"] for v in rubric.values())
    assert rubric["quantified"]["examples"]
    assert rubric["sections"]["missing"] == []


def test_score_resume_empty_is_low() -> None:
    score, rubric = score_resume(ParsedResume(), "", canonical_skill_count=0)
    assert score <= 5
    assert set(rubric["sections"]["missing"]) == {"contact", "summary", "skills", "education", "experience", "projects"}


def test_split_sections_detects_headings() -> None:
    sec = split_sections("Jane Doe\nSKILLS\nPython, SQL\nWork Experience\nIntern - Acme\n- did things\n")
    assert sec["skills"] == ["Python, SQL"] and sec["experience"][0].startswith("Intern")
