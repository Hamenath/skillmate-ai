import pytest

from app.ai.gap_engine import MATCHED_THRESHOLD, analyze, classify, coverage_for


@pytest.mark.parametrize(("level", "expected"), [(0, 0.0), (1, 0.3333), (2, 0.6667), (3, 1.0), (-2, 0.0), (9, 1.0)])
def test_coverage_is_level_over_three_and_clamped(level: int, expected: float) -> None:
    assert coverage_for(level) == expected


@pytest.mark.parametrize(
    ("cov", "bucket"),
    [
        (0.0, "missing"),
        (0.33, "weak"),
        (0.66, "weak"),
        (MATCHED_THRESHOLD, "matched"),
        (0.6667, "matched"),
        (1.0, "matched"),
    ],
)
def test_classify_thresholds(cov: float, bucket: str) -> None:
    assert classify(cov) == bucket


def test_readiness_formula_matches_spec() -> None:
    required = {"python": 50, "sql": 30, "docker": 20}
    levels = {"python": 3, "sql": 1}  # docker missing
    res = analyze(required, levels)
    expected = (50 * 1.0 + 30 * (1 / 3) + 20 * 0) / 100 * 100
    assert res.readiness == pytest.approx(expected, abs=0.01)
    assert [g.slug for g in res.matched] == ["python"]
    assert [g.slug for g in res.weak] == ["sql"]
    assert [g.slug for g in res.missing] == ["docker"]


def test_full_and_zero_readiness() -> None:
    req = {"a": 1, "b": 3}
    assert analyze(req, {"a": 3, "b": 3}).readiness == 100.0
    assert analyze(req, {}).readiness == 0.0


def test_level_two_is_matched_level_one_is_weak() -> None:
    res = analyze({"a": 10, "b": 10}, {"a": 2, "b": 1})
    assert [g.slug for g in res.matched] == ["a"]
    assert [g.slug for g in res.weak] == ["b"]


def test_unrelated_user_skills_are_ignored_and_levels_clamped() -> None:
    res = analyze({"a": 10}, {"a": 7, "zzz": 3})
    assert res.readiness == 100.0
    assert res.matched[0].level == 3


def test_buckets_sorted_by_weight_then_slug() -> None:
    res = analyze({"x": 5, "y": 20, "a": 5}, {})
    assert [g.slug for g in res.missing] == ["y", "a", "x"]


def test_empty_or_zero_weights_return_zero() -> None:
    assert analyze({}, {"a": 3}).readiness == 0.0
    assert analyze({"a": 0}, {"a": 3}).readiness == 0.0


def test_negative_weight_rejected() -> None:
    with pytest.raises(ValueError):
        analyze({"a": -1}, {})


def test_category_breakdown_and_names() -> None:
    cats = {"python": "languages", "sql": "languages", "docker": "devops"}
    res = analyze(
        {"python": 50, "sql": 50, "docker": 100},
        {"python": 3, "docker": 3},
        name_of=str.upper,
        category_of=cats.__getitem__,
    )
    assert res.by_category == {"devops": 100.0, "languages": 50.0}
    assert res.matched[0].name == "DOCKER"
    assert res.matched[0].to_dict()["category"] == "devops"


def test_readiness_is_rounded_to_two_decimals() -> None:
    res = analyze({"a": 1, "b": 1, "c": 1}, {"a": 1})
    assert res.readiness == 11.11
