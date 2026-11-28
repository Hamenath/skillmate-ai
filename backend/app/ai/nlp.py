"""Light NLP helpers. Uses spaCy's en_core_web_sm tokenizer when installed, regex otherwise."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#./-]*")


@lru_cache(maxsize=1)
def _spacy() -> Any:
    try:
        import spacy

        try:
            return spacy.load("en_core_web_sm", disable=["parser", "ner", "lemmatizer", "tagger", "attribute_ruler"])
        except OSError:
            return spacy.blank("en")
    except Exception:  # pragma: no cover - spaCy unavailable
        return None


def tokenize(text: str) -> list[str]:
    nlp = _spacy()
    if nlp is None:  # pragma: no cover
        return _WORD_RE.findall(text)
    return [t.text for t in nlp.make_doc(text[:200_000]) if not t.is_space and not t.is_punct]


def word_count(text: str) -> int:
    return len(tokenize(text))


_NUM_RE = re.compile(r"(\d+(\.\d+)?\s?(%|x|\+|k|lakh|crore|users|ms|hrs?|hours|days)?)", re.I)
_ACTION_NUMBER_RE = re.compile(
    r"\b(improv|reduc|increas|decreas|boost|cut|sav|grew|grow|achiev|led|built|optimi[sz]|scal|serv|process)\w*"
    r"[^.\n]{0,80}?\d",
    re.I,
)


def quantified_lines(text: str) -> list[str]:
    """Lines that contain an achievement verb followed by a number (e.g. 'reduced latency by 40%')."""
    return [ln.strip() for ln in text.splitlines() if _ACTION_NUMBER_RE.search(ln)]
