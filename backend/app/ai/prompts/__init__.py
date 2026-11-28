"""Versioned prompt files: <name>.v<N>.md with ---system--- and ---user--- sections and {{var}} slots."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).parent
_VAR_RE = re.compile(r"\{\{(\w+)\}\}")
_MARKER_RE = re.compile(r"<<<\s*/?\s*(END_)?(RESUME|DATA|ANSWER|TRANSCRIPT)\s*>>>", re.I)


@dataclass(frozen=True)
class RenderedPrompt:
    name: str
    version: str
    system: str
    user: str

    @property
    def id(self) -> str:
        return f"{self.name}.{self.version}"


@lru_cache
def _load(name: str, version: str) -> tuple[str, str]:
    text = (PROMPT_DIR / f"{name}.{version}.md").read_text()
    m = re.search(r"---system---\s*(.*?)\s*---user---\s*(.*)\Z", text, re.S)
    if not m:
        raise ValueError(f"Prompt {name}.{version} must contain ---system--- and ---user--- sections")
    return m.group(1).strip(), m.group(2).strip()


def sanitize_untrusted(value: str) -> str:
    """Neutralise delimiter markers inside untrusted text so it cannot 'close' its data block."""
    return _MARKER_RE.sub("[removed-marker]", value)


def render(name: str, version: str = "v1", **variables: object) -> RenderedPrompt:
    system, user = _load(name, version)

    def sub(m: re.Match[str]) -> str:
        key = m.group(1)
        if key not in variables:
            raise KeyError(f"Missing prompt variable {key!r} for {name}.{version}")
        return sanitize_untrusted(str(variables[key]))

    # Single pass: substituted values are never re-scanned for {{...}}.
    return RenderedPrompt(name, version, _VAR_RE.sub(sub, system), _VAR_RE.sub(sub, user))
