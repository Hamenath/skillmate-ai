"""EmbeddingService: sentence-transformers (all-MiniLM-L6-v2, 384-d) or a deterministic hash fallback."""

from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache
from itertools import pairwise
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)
DIM = 384
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.]*[a-z0-9+#]|[a-z0-9]")


class EmbeddingService(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _bucket(feature: str) -> tuple[int, float]:
    h = hashlib.blake2b(feature.encode(), digest_size=8).digest()
    idx = int.from_bytes(h[:4], "little") % DIM
    sign = 1.0 if h[4] & 1 else -1.0
    return idx, sign


class HashEmbeddingService:
    """Feature-hashing embedding: word unigrams/bigrams plus character trigrams, L2-normalised.

    Deterministic and dependency-free, used in tests and when the transformer model is unavailable.
    Similar strings ("reactjs" / "react.js") and texts sharing vocabulary get high cosine similarity.
    """

    name = "hash-v1"
    dim = DIM

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * DIM
        lowered = text.lower()
        words = _TOKEN_RE.findall(lowered)
        short = len(words) <= 4
        word_w = 0.5 if short else 1.0
        feats: list[tuple[str, float]] = [(f"w:{w}", word_w) for w in words]
        feats += [(f"b:{a}_{b}", word_w / 2) for a, b in pairwise(words)]
        compact = re.sub(r"[^a-z0-9+#]", "", lowered)
        padded = f"^{compact}$"
        tri_w = 1.0 if short else 0.15  # char n-grams matter for short skill strings
        feats += [(f"c:{padded[i : i + 3]}", tri_w) for i in range(max(len(padded) - 2, 0))]
        for f, w in feats:
            i, s = _bucket(f)
            vec[i] += s * w
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class SentenceTransformerService:  # pragma: no cover - requires the optional `ml` extra and model download
    dim = DIM

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self._model: Any = SentenceTransformer(model_name)
        self.name = model_name

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [list(map(float, v)) for v in out]


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    s = get_settings()
    if s.embedding_provider == "sentence-transformers":
        try:
            return SentenceTransformerService(s.embedding_model)
        except Exception as e:  # pragma: no cover
            log.warning("embedding_model_unavailable_falling_back_to_hash", extra={"error": type(e).__name__})
    return HashEmbeddingService()


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)
