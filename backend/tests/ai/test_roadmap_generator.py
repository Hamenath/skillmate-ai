import json

import pytest

from app.ai.llm_client import LLMClient, LLMRequest, LLMResponse
from app.ai.providers.mock import MockProvider
from app.ai.roadmap_generator import (
    GapSkill,
    build_skeleton,
    cache_key,
    generate_weeks,
    order_skills,
    safe_resource,
    validate_plan,
)
from app.core.config import get_settings


def gs(slug: str, w: float, status: str = "missing") -> GapSkill:
    return GapSkill(slug, slug.title(), w, status)


def test_order_respects_prerequisites_then_weight() -> None:
    skills = [gs("react", 15), gs("javascript", 10), gs("css", 9), gs("html", 3), gs("git", 5)]
    prereq = {"react": ["javascript", "html", "css"]}
    order = [s.slug for s in order_skills(skills, prereq)]
    assert order.index("react") > max(order.index("javascript"), order.index("html"), order.index("css"))
    assert order[0] == "javascript"  # highest weight among those without unmet prerequisites


def test_order_ignores_prereqs_outside_gap_and_survives_cycles() -> None:
    assert [s.slug for s in order_skills([gs("a", 1)], {"a": ["not-in-gap"]})] == ["a"]
    out = order_skills([gs("a", 1), gs("b", 2)], {"a": ["b"], "b": ["a"]})
    assert {s.slug for s in out} == {"a", "b"}


@pytest.mark.parametrize("weeks", [1, 3, 8, 20])
def test_skeleton_covers_every_skill_exactly_once(weeks: int) -> None:
    skills = [gs(f"s{i}", 10 - i % 5, "missing" if i % 2 else "weak") for i in range(9)]
    sk = build_skeleton(skills, weeks, 6, fallback=[gs("x", 1)])
    assert len(sk) == weeks
    learned = [s["slug"] for w in sk if w["kind"] == "learn" for s in w["skills"]]
    assert sorted(learned) == sorted(s.slug for s in skills)
    assert all(w["skills"] for w in sk)  # no empty weeks
    assert sk[-1]["is_last"]


def test_skeleton_with_no_gaps_uses_practice_weeks() -> None:
    sk = build_skeleton([], 3, 5, fallback=[gs("python", 10, "practice")])
    assert all(w["kind"] == "practice" for w in sk)
    with pytest.raises(ValueError):
        build_skeleton([], 0, 5, fallback=[])


def test_validate_plan_reports_uncovered() -> None:
    weeks = [{"topics": [{"skill": "a"}]}, {"topics": [{"skill": "b"}]}]
    assert validate_plan(weeks, {"a", "b"}) == []
    assert validate_plan(weeks, {"a", "c"}) == ["c"]


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://docs.python.org/3/", True),
        ("http://docs.python.org/3/", False),
        ("https://totally-made-up-course.example/x", False),
        ("javascript:alert(1)", False),
        ("", False),
        ("https://python.org/x", False),
    ],
)
def test_safe_resource(url: str, ok: bool) -> None:
    title, out = safe_resource(url, "T", "python basics", {"docs.python.org"})
    assert (out == url) is ok
    if not ok:
        assert title == "search: python basics" and out is None


def test_cache_key_buckets_hours_and_is_order_independent() -> None:
    a = cache_key("r", 8, 6, [gs("a", 1), gs("b", 2)])
    assert a == cache_key("r", 8, 10, [gs("b", 2), gs("a", 1)])
    assert a != cache_key("r", 8, 12, [gs("a", 1), gs("b", 2)])
    assert a != cache_key("r", 8, 6, [gs("a", 1, "weak"), gs("b", 2)])


def _role_meta() -> dict:
    roles = json.loads((get_settings().data_dir / "roles.json").read_text())["roles"]
    r = next(r for r in roles if r["slug"] == "backend-developer")
    return {"prerequisites": r["prerequisites"], "resources": r["resources"], "mini_projects": r["mini_projects"]}


async def test_generate_weeks_with_mock_covers_missing_and_uses_curated_resources() -> None:
    meta = _role_meta()
    gap = [gs("docker", 6), gs("system-design", 6), gs("rest-apis", 12, "weak"), gs("database-design", 2)]
    weeks = await generate_weeks(
        client=LLMClient(MockProvider()),
        db=None,
        user_id=None,
        role_slug="backend-developer",
        role_title="Backend Developer",
        role_meta=meta,
        gap_skills=gap,
        fallback_skills=[],
        weeks=4,
        hours_per_week=8,
    )
    assert len(weeks) == 4
    assert validate_plan(weeks, {"docker", "system-design", "database-design"}) == []
    assert all(w["mini_project"] for w in weeks)
    topic = next(t for w in weeks for t in w["topics"] if t["skill"] == "docker")
    assert topic["resource_url"].startswith("https://")


class HallucinatingProvider:
    """Returns a plan that drops skills and invents links; generator must still produce a valid plan."""

    name = "bad"

    async def complete(self, req: LLMRequest) -> LLMResponse:
        weeks = [
            {
                "week": w["week"],
                "theme": "T",
                "mini_project": "Build a thing with the skills",
                "topics": [{"skill": "made-up", "topic": "Fake", "resource_url": "https://fake.example/x"}],
            }
            for w in req.context["skeleton"]
        ]
        return LLMResponse(text=json.dumps({"weeks": weeks}), model="bad")


async def test_generate_weeks_repairs_llm_omissions() -> None:
    meta = {"prerequisites": {}, "resources": {}, "mini_projects": []}
    weeks = await generate_weeks(
        client=LLMClient(HallucinatingProvider()),
        db=None,
        user_id=None,
        role_slug="x",
        role_title="X",
        role_meta=meta,
        gap_skills=[gs("alpha", 5), gs("beta", 3)],
        fallback_skills=[],
        weeks=2,
        hours_per_week=5,
    )
    assert validate_plan(weeks, {"alpha", "beta"}) == []
    for w in weeks:
        for t in w["topics"]:
            assert t["resource_url"] is None and t["resource_title"].startswith("search: ")


class GarbageProvider:
    name = "garbage"

    async def complete(self, req: LLMRequest) -> LLMResponse:
        return LLMResponse(text="I cannot do that", model="garbage")


async def test_generate_weeks_falls_back_when_llm_output_invalid() -> None:
    weeks = await generate_weeks(
        client=LLMClient(GarbageProvider()),
        db=None,
        user_id=None,
        role_slug="x",
        role_title="X",
        role_meta={"mini_projects": ["Capstone idea"]},
        gap_skills=[gs("alpha", 5)],
        fallback_skills=[],
        weeks=2,
        hours_per_week=5,
    )
    assert weeks[-1]["mini_project"].startswith("Capstone") and validate_plan(weeks, {"alpha"}) == []
