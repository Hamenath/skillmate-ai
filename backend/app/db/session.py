"""Async engine and session factories."""

from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


def make_engine(url: str | None = None, *, null_pool: bool = False) -> AsyncEngine:
    settings = get_settings()
    url = url or settings.database_url
    # Never echo bound parameters (which can contain resume data) into error messages/logs outside dev.
    hide = settings.environment != "development"
    kwargs: dict[str, object] = {"pool_pre_ping": True, "hide_parameters": hide}
    # Tests use a fresh event loop per test, so pooled connections must not outlive a loop.
    if null_pool or url.startswith("sqlite") or settings.environment == "test":
        kwargs = {"poolclass": NullPool, "hide_parameters": hide}
    engine = create_async_engine(url, **kwargs)  # type: ignore[arg-type]
    if url.startswith("sqlite"):

        @event.listens_for(engine.sync_engine, "connect")
        def _fk_on(dbapi_conn, _):  # type: ignore[no-untyped-def]
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return engine


@lru_cache
def get_engine() -> AsyncEngine:
    return make_engine()


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session
