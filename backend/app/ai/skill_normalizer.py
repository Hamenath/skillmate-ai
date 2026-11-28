"""Skill taxonomy and normalization: alias table first, then embedding similarity, then 'unknown'."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np

from app.ai.embeddings import EmbeddingService, get_embedding_service
from app.core.config import get_settings

# Aliases that are common English words or single letters: only matched case-sensitively in free text.
AMBIGUOUS = {
    "c": "C",
    "r": "R",
    "go": "Go",
    "dart": "Dart",
    "swift": "Swift",
    "rust": "Rust",
    "chef": "Chef",
    "puppet": "Puppet",
    "express": "Express",
    "spark": "Spark",
    "lambda": "Lambda",
    "ruby": "Ruby",
    "julia": "Julia",
    "elixir": "Elixir",
    "lua": "Lua",
    "scala": "Scala",
    "flask": "Flask",
    "ionic": "Ionic",
    "helm": "Helm",
    "vault": "Vault",
    "rails": "Rails",
    "spring": "Spring",
    "node": "Node",
    "ml": "ML",
    "dl": "DL",
    "cv": "CV",
    "os": "OS",
    "ds": "DS",
    "ba": "BA",
    "bi": "BI",
    "rl": "RL",
    "ts": "TS",
    "js": "JS",
    "py": "Py",
    "tf": "TF",
    "asm": "ASM",
    "auth": "Auth",
    "dom": "DOM",
    "rest": "REST",
    "cli": "CLI",
    "terminal": "Terminal",
    "agile": "Agile",
    "sas": "SAS",
    "sap": "SAP",
    "uv": "uv",
    "pip": "pip",
    "colab": "Colab",
    "notion": "Notion",
    "slack": "Slack",
    "jest": "Jest",
    "mocha": "Mocha",
    "chai": "Chai",
    "cache": "cache",
    "indexing": "indexing",
    "regression": "regression",
    "torch": "Torch",
    "hashing": "hashing",
    "logging": "logging",
    "monitoring": "monitoring",
    "encryption": "encryption",
    "transactions": "transactions",
    "dashboards": "dashboards",
    "presentations": "presentations",
    "communication": "communication",
    "leadership": "leadership",
    "creativity": "creativity",
    "teamwork": "teamwork",
    "collaboration": "collaboration",
    "flexibility": "flexibility",
    "classification": "classification",
    "clustering": "clustering",
    "forecasting": "forecasting",
    "documentation": "documentation",
    "prioritization": "prioritization",
    "negotiation": "negotiation",
    "ownership": "ownership",
    "accountability": "accountability",
    "coaching": "coaching",
    "mentoring": "mentoring",
    "lead": "lead",
}
_BOUNDARY_L = r"(?<![A-Za-z0-9+#])"
_BOUNDARY_R = r"(?![A-Za-z0-9+#])"


@dataclass(frozen=True)
class SkillDef:
    slug: str
    name: str
    category: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class NormalizedSkill:
    raw: str
    slug: str | None
    name: str
    method: Literal["alias", "embedding", "unknown"]
    score: float


def _canon(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


class SkillTaxonomy:
    def __init__(self, skills: list[SkillDef]) -> None:
        self.skills = {s.slug: s for s in skills}
        self.alias_to_slug: dict[str, str] = {}
        for s in skills:
            for key in (s.slug, s.name, *s.aliases):
                self.alias_to_slug.setdefault(_canon(key), s.slug)
        safe = sorted((a for a in self.alias_to_slug if a not in AMBIGUOUS and len(a) > 1), key=len, reverse=True)
        self._safe_re = re.compile(_BOUNDARY_L + "(" + "|".join(re.escape(a) for a in safe) + ")" + _BOUNDARY_R, re.I)
        amb = sorted((v for k, v in AMBIGUOUS.items() if k in self.alias_to_slug), key=len, reverse=True)
        self._amb_re = re.compile(
            r"(?<![A-Za-z0-9+#-])(" + "|".join(re.escape(a) for a in amb) + r")(?![A-Za-z0-9+#-])(?! to\b| ahead\b)"
        )

    @classmethod
    def from_file(cls, path: Path) -> SkillTaxonomy:
        raw = json.loads(path.read_text())
        return cls([SkillDef(s["slug"], s["name"], s["category"], tuple(s.get("aliases", []))) for s in raw["skills"]])

    def lookup(self, raw: str) -> str | None:
        key = _canon(raw)
        if key in self.alias_to_slug:
            return self.alias_to_slug[key]
        stripped = re.sub(r"[\s._-]+", "", key)
        for cand in (stripped, key.replace(".js", "js"), key.rstrip("s")):
            if cand in self.alias_to_slug:
                return self.alias_to_slug[cand]
        return None

    def find_in_text(self, text: str) -> list[str]:
        """Canonical slugs mentioned anywhere in free text, in order of first appearance."""
        found: dict[str, int] = {}
        covered: list[tuple[int, int]] = []
        for m in self._safe_re.finditer(text):
            slug = self.alias_to_slug.get(_canon(m.group(1)))
            if slug:
                found.setdefault(slug, m.start())
                covered.append(m.span())
        for m in self._amb_re.finditer(text):
            if any(a <= m.start() < b for a, b in covered):  # e.g. "BI" inside "Power BI"
                continue
            slug = self.alias_to_slug.get(_canon(m.group(1)))
            if slug:
                found.setdefault(slug, m.start())
        return sorted(found, key=found.__getitem__)

    def name(self, slug: str) -> str:
        s = self.skills.get(slug)
        return s.name if s else slug

    def category(self, slug: str) -> str:
        s = self.skills.get(slug)
        return s.category if s else "custom"


@lru_cache(maxsize=1)
def get_taxonomy() -> SkillTaxonomy:
    return SkillTaxonomy.from_file(get_settings().data_dir / "skills.json")


class SkillNormalizer:
    def __init__(self, taxonomy: SkillTaxonomy, embeddings: EmbeddingService, threshold: float = 0.82) -> None:
        self.taxonomy = taxonomy
        self.embeddings = embeddings
        self.threshold = threshold
        # Embed every name and alias so near-miss spellings of an alias also resolve.
        keys = list(taxonomy.alias_to_slug.items())
        self._slugs = [slug for _, slug in keys]
        self._matrix = np.asarray(embeddings.embed([k for k, _ in keys]), dtype=np.float32)

    def normalize(self, raw: str) -> NormalizedSkill:
        cleaned = re.sub(r"\s+", " ", raw).strip(" .,;:-*•\t")
        if not cleaned:
            return NormalizedSkill(raw, None, raw, "unknown", 0.0)
        slug = self.taxonomy.lookup(cleaned)
        if slug:
            return NormalizedSkill(raw, slug, self.taxonomy.name(slug), "alias", 1.0)
        vec = np.asarray(self.embeddings.embed([cleaned])[0], dtype=np.float32)
        sims = self._matrix @ vec
        best = int(np.argmax(sims))
        score = float(sims[best])
        if score >= self.threshold:
            s = self._slugs[best]
            return NormalizedSkill(raw, s, self.taxonomy.name(s), "embedding", round(score, 4))
        return NormalizedSkill(raw, None, cleaned[:120], "unknown", round(score, 4))

    def normalize_many(self, raws: list[str]) -> list[NormalizedSkill]:
        out: list[NormalizedSkill] = []
        seen: set[str] = set()
        for r in raws:
            n = self.normalize(r)
            key = n.slug or n.name.lower()
            if key not in seen:
                seen.add(key)
                out.append(n)
        return out


@lru_cache(maxsize=1)
def get_normalizer() -> SkillNormalizer:
    s = get_settings()
    return SkillNormalizer(get_taxonomy(), get_embedding_service(), s.skill_similarity_threshold)
