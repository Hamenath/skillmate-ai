"""Sliding-window rate limiter backed by Redis, with an in-memory fallback (tests / Redis outage)."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections import deque
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import TooManyRequests
from app.core.logging import get_logger

log = get_logger(__name__)


class RateLimiter:
    """Sliding-window log: at most `limit` hits in any `window_seconds` span (no boundary bursts)."""

    def __init__(self, redis_url: str | None = None) -> None:
        self._memory: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()
        self._redis: Any = None
        if redis_url:
            try:
                from redis.asyncio import Redis

                self._redis = Redis.from_url(redis_url, socket_connect_timeout=0.5, socket_timeout=0.5)
            except Exception:  # pragma: no cover - optional
                self._redis = None

    async def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Record a hit. Returns (allowed, retry_after_seconds)."""
        now = time.time()
        full_key = f"rl:{key}"
        if self._redis is not None:
            try:
                member = f"{now}:{uuid.uuid4().hex[:8]}"
                pipe = self._redis.pipeline()
                pipe.zremrangebyscore(full_key, 0, now - window_seconds)
                pipe.zadd(full_key, {member: now})
                pipe.zcard(full_key)
                pipe.zrange(full_key, 0, 0, withscores=True)
                pipe.expire(full_key, window_seconds + 1)
                _, _, count, oldest, _ = await pipe.execute()
                oldest_ts = float(oldest[0][1]) if oldest else now
                return int(count) <= limit, max(1, int(oldest_ts + window_seconds - now) + 1)
            except Exception:
                log.warning("rate_limit_redis_unavailable_fallback_memory")
        async with self._lock:
            q = self._memory.setdefault(full_key, deque())
            while q and q[0] <= now - window_seconds:
                q.popleft()
            q.append(now)
            retry = max(1, int(q[0] + window_seconds - now) + 1)
            return len(q) <= limit, retry

    def reset(self) -> None:
        self._memory.clear()


_limiter: RateLimiter | None = None


def get_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        s = get_settings()
        _limiter = RateLimiter(None if s.environment == "test" else s.redis_url)
    return _limiter


def client_ip(request: Request) -> str:
    # Trust the left-most X-Forwarded-For only when deployed behind a proxy (uvicorn --proxy-headers sets client).
    return request.client.host if request.client else "unknown"


def rate_limit(scope: str, *, per_minute: int | None = None) -> Callable[[Request], Coroutine[Any, Any, None]]:
    async def dependency(request: Request) -> None:
        s = get_settings()
        if not s.rate_limit_enabled:
            return
        limit = per_minute or s.auth_rate_limit_per_minute
        allowed, retry = await get_limiter().hit(f"{scope}:{client_ip(request)}", limit, 60)
        if not allowed:
            raise TooManyRequests(
                "Too many requests, try again later",
                details={"retry_after": retry},
                headers={"Retry-After": str(retry)},
            )

    return dependency
