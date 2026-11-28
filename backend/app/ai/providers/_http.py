"""Shared HTTP helper with exponential backoff for LLM providers."""

from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

from app.ai.llm_client import LLMError

RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}


async def post_json(
    url: str, *, headers: dict[str, str], payload: dict[str, Any], timeout: float, attempts: int = 3
) -> dict[str, Any]:
    delay = 1.0
    last: str = ""
    async with httpx.AsyncClient(timeout=timeout) as client:
        for i in range(attempts):
            try:
                r = await client.post(url, headers=headers, json=payload)
            except httpx.HTTPError as e:
                last = type(e).__name__
            else:
                if r.status_code < 300:
                    data: dict[str, Any] = r.json()
                    return data
                last = f"HTTP {r.status_code}"
                if r.status_code not in RETRY_STATUS:
                    break
            if i < attempts - 1:
                await asyncio.sleep(delay + random.random() * 0.5)
                delay *= 2
    raise LLMError(f"LLM provider request failed: {last}")
