"""Skill gap engine. Pure Python, deterministic, no LLM.

coverage  = level / 3                 (level is the user's 0-3 proficiency)
readiness = Σ(w · coverage) / Σ(w) · 100
matched: coverage ≥ 0.67 (i.e. ≥ 2/3, compared at 2 decimals) · weak: 0 < coverage < 0.67 · missing: coverage = 0
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field

MAX_LEVEL = 3
MATCHED_THRESHOLD = 0.67


@dataclass(frozen=True)
class SkillGap:
    slug: str
    name: str
    category: str
    weight: float
    level: int
    coverage: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class GapResult:
    readiness: float
    matched: list[SkillGap] = field(default_factory=list)
    weak: list[SkillGap] = field(default_factory=list)
    missing: list[SkillGap] = field(default_factory=list)
    by_category: dict[str, float] = field(default_factory=dict)


def coverage_for(level: int) -> float:
    clamped = max(0, min(MAX_LEVEL, int(level)))
    return round(clamped / MAX_LEVEL, 4)


def classify(coverage: float) -> str:
    if coverage <= 0:
        return "missing"
    # 0.67 in the spec is 2/3 rounded; compare at 2-decimal precision so level 2 (0.6667) counts as matched.
    if round(coverage, 2) >= MATCHED_THRESHOLD:
        return "matched"
    return "weak"


def analyze(
    required: Mapping[str, float],
    levels: Mapping[str, int],
    *,
    name_of: Callable[[str], str] = lambda s: s,
    category_of: Callable[[str], str] = lambda s: "other",
) -> GapResult:
    if any(w < 0 for w in required.values()):
        raise ValueError("Skill weights must be non-negative")
    total_w = sum(required.values())
    if total_w <= 0:
        return GapResult(readiness=0.0)

    result = GapResult(readiness=0.0)
    weighted = 0.0
    cat_num: dict[str, float] = {}
    cat_den: dict[str, float] = {}
    for slug, w in required.items():
        level = max(0, min(MAX_LEVEL, int(levels.get(slug, 0))))
        cov = coverage_for(level)
        gap = SkillGap(
            slug=slug, name=name_of(slug), category=category_of(slug), weight=float(w), level=level, coverage=cov
        )
        getattr(result, classify(cov)).append(gap)
        weighted += w * (level / MAX_LEVEL)
        cat = gap.category
        cat_num[cat] = cat_num.get(cat, 0.0) + w * (level / MAX_LEVEL)
        cat_den[cat] = cat_den.get(cat, 0.0) + w
    for bucket in (result.matched, result.weak, result.missing):
        bucket.sort(key=lambda g: (-g.weight, g.slug))
    result.readiness = round(weighted / total_w * 100, 2)
    result.by_category = {c: round(cat_num[c] / cat_den[c] * 100, 2) for c in sorted(cat_den) if cat_den[c] > 0}
    return result
