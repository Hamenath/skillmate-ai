"""Provider-agnostic LLM client with JSON validation, retry-with-feedback, and usage logging."""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import RenderedPrompt, render
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import UsageEvent

log = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)

# USD per 1M tokens (input, output). Rough public list prices; used for cost estimates only.
PRICING: dict[str, tuple[float, float]] = {
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.0),
    "mock": (0.0, 0.0),
}


@dataclass
class LLMRequest:
    task: str
    system: str
    user: str
    context: dict[str, Any] = field(default_factory=dict)  # structured inputs (used by the mock provider)
    temperature: float = 0.2
    json_mode: bool = True


@dataclass
class LLMResponse:
    text: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0


class LLMProvider(Protocol):
    name: str

    async def complete(self, request: LLMRequest) -> LLMResponse: ...


class LLMError(Exception):
    """Provider failure (network, auth, quota)."""


class LLMOutputError(Exception):
    """The model kept returning output that failed schema validation."""

    def __init__(self, message: str, attempts: int) -> None:
        super().__init__(message)
        self.attempts = attempts


def extract_json(text: str) -> Any:
    """Parse a JSON object from model text, tolerating code fences and leading/trailing prose."""
    t = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if fence:
        t = fence.group(1).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(t[start : end + 1])


def estimate_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    pin, pout = PRICING.get(model, (0.5, 1.5))
    return round((tokens_in * pin + tokens_out * pout) / 1_000_000, 6)


class LLMClient:
    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    async def generate_json(
        self,
        *,
        db: AsyncSession | None,
        user_id: uuid.UUID | None,
        prompt: RenderedPrompt,
        schema: type[T],
        context: dict[str, Any] | None = None,
        max_retries: int = 2,
        temperature: float = 0.2,
    ) -> T:
        """Call the model, validate against `schema`, retry up to `max_retries` feeding back the error."""
        user = prompt.user
        last_error = ""
        for attempt in range(max_retries + 1):
            req = LLMRequest(
                task=prompt.name, system=prompt.system, user=user, context=dict(context or {}), temperature=temperature
            )
            req.context["attempt"] = attempt
            start = time.perf_counter()
            resp = await self.provider.complete(req)
            latency_ms = int((time.perf_counter() - start) * 1000)
            await self._record(db, user_id, prompt, resp, latency_ms)
            try:
                data = extract_json(resp.text)
                return schema.model_validate(data)
            except (json.JSONDecodeError, ValidationError, ValueError) as e:
                last_error = _short_error(e)
                log.warning(
                    "llm_output_invalid", extra={"prompt": prompt.id, "attempt": attempt, "error": last_error[:300]}
                )
                user = (
                    prompt.user
                    + "\n\nYour previous reply was invalid: "
                    + last_error[:800]
                    + "\nReturn ONLY a corrected JSON object matching the requested shape."
                )
        raise LLMOutputError(
            f"Model output failed validation after {max_retries + 1} attempts: {last_error[:200]}",
            attempts=max_retries + 1,
        )

    async def _record(
        self,
        db: AsyncSession | None,
        user_id: uuid.UUID | None,
        prompt: RenderedPrompt,
        resp: LLMResponse,
        latency_ms: int,
    ) -> None:
        log.info(
            "llm_call",
            extra={
                "prompt": prompt.id,
                "model": resp.model,
                "tokens_in": resp.tokens_in,
                "tokens_out": resp.tokens_out,
                "latency_ms": latency_ms,
            },
        )
        if db is None:
            return
        db.add(
            UsageEvent(
                user_id=user_id,
                kind="llm_call",
                prompt_version=prompt.id,
                model=resp.model,
                tokens_in=resp.tokens_in,
                tokens_out=resp.tokens_out,
                latency_ms=latency_ms,
                cost_usd=estimate_cost(resp.model, resp.tokens_in, resp.tokens_out),
            )
        )
        await db.flush()


def _short_error(e: Exception) -> str:
    if isinstance(e, ValidationError):
        return "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()[:10])
    return f"{type(e).__name__}: {e}"


def build_provider(name: str | None = None) -> LLMProvider:
    s = get_settings()
    name = name or s.llm_provider
    if name == "gemini":
        from app.ai.providers.gemini import GeminiProvider

        if not s.gemini_api_key:
            raise RuntimeError("LLM_PROVIDER=gemini requires GEMINI_API_KEY")
        return GeminiProvider(s.gemini_api_key, s.gemini_model, s.llm_timeout_seconds)
    if name == "openai":
        from app.ai.providers.openai import OpenAIProvider

        if not s.openai_api_key:
            raise RuntimeError("LLM_PROVIDER=openai requires OPENAI_API_KEY")
        return OpenAIProvider(s.openai_api_key, s.openai_model, s.openai_base_url, s.llm_timeout_seconds)
    from app.ai.providers.mock import MockProvider

    return MockProvider()


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    return LLMClient(build_provider())


__all__ = ["LLMClient", "LLMError", "LLMOutputError", "LLMRequest", "LLMResponse", "get_llm_client", "render"]
