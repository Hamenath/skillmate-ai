from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.deps import DB
from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness probe")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", summary="Readiness probe (database and Redis)")
async def ready(db: DB) -> JSONResponse:
    s = get_settings()
    checks: dict[str, str] = {}
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"error: {type(e).__name__}"
    if s.celery_task_always_eager:
        checks["redis"] = "skipped (eager mode)"
    else:
        try:
            from redis.asyncio import Redis

            r = Redis.from_url(s.redis_url, socket_connect_timeout=1, socket_timeout=1)
            await r.ping()
            await r.aclose()  # type: ignore[attr-defined]
            checks["redis"] = "ok"
        except Exception as e:
            checks["redis"] = f"error: {type(e).__name__}"
    ok = all(v == "ok" or v.startswith("skipped") for v in checks.values())
    return JSONResponse({"status": "ready" if ok else "not_ready", "checks": checks}, status_code=200 if ok else 503)
