"""Test setup: SQLite (via the real Alembic migrations), seeded data, eager Celery, mock LLM, hash embeddings."""

from __future__ import annotations

import os
import tempfile
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

_TMP = Path(tempfile.mkdtemp(prefix="skillmate-tests-"))
os.environ.update(
    {
        "ENVIRONMENT": "test",
        # SQLite by default; set TEST_DATABASE_URL to a throwaway Postgres+pgvector DB to cover pgvector paths.
        "DATABASE_URL": os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{_TMP / 'test.db'}",
        "CELERY_TASK_ALWAYS_EAGER": "true",
        "STORAGE_DIR": str(_TMP / "uploads"),
        "LLM_PROVIDER": "mock",
        "EMBEDDING_PROVIDER": "hash",
        "JWT_SECRET": "test-secret-key-that-is-long-enough",
        "LOG_LEVEL": "WARNING",
        "SENTRY_DSN": "",
        "VIRUS_SCAN_COMMAND": "",
    }
)

import asyncio  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker  # noqa: E402

from app.cli import migrate, seed_db  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import get_limiter  # noqa: E402
from app.db.session import make_engine  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
TEST_PASSWORD = "Sup3r-secret-pass"


def _setup_db() -> None:
    async def go() -> None:
        await migrate()
        engine = make_engine(null_pool=True)
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as db:
            await seed_db(db, get_settings().data_dir)
        await engine.dispose()

    asyncio.run(go())


_setup_db()


@pytest.fixture(autouse=True)
def _reset_limits() -> None:
    get_limiter().reset()


@pytest.fixture
def app() -> Any:
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    engine = make_engine(null_pool=True)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


def _client(app: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def anon(app: Any) -> AsyncIterator[httpx.AsyncClient]:
    async with _client(app) as c:
        yield c


UserFactory = Callable[..., Awaitable[httpx.AsyncClient]]


@pytest.fixture
async def make_user(app: Any) -> AsyncIterator[UserFactory]:
    clients: list[httpx.AsyncClient] = []

    async def factory(name: str = "Test User", password: str = TEST_PASSWORD, **_: Any) -> httpx.AsyncClient:
        c = _client(app)
        clients.append(c)
        email = f"user-{uuid.uuid4().hex[:10]}@example.com"
        r = await c.post("/api/v1/auth/register", json={"name": name, "email": email, "password": password})
        assert r.status_code == 201, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        c.email = email  # type: ignore[attr-defined]
        c.password = password  # type: ignore[attr-defined]
        c.user_id = r.json()["user"]["id"]  # type: ignore[attr-defined]
        get_limiter().reset()
        return c

    yield factory
    for c in clients:
        await c.aclose()


@pytest.fixture
async def user(make_user: UserFactory) -> httpx.AsyncClient:
    return await make_user()


async def wait_job(client: httpx.AsyncClient, job_id: str) -> dict[str, Any]:
    """Jobs run eagerly in tests, so one poll normally suffices; poll a few times for safety."""
    for _ in range(20):
        r = await client.get(f"/api/v1/jobs/status/{job_id}")
        assert r.status_code == 200, r.text
        body: dict[str, Any] = r.json()
        if body["status"] in ("done", "failed"):
            return body
        await asyncio.sleep(0.05)
    raise AssertionError("job did not finish")


async def upload_resume(client: httpx.AsyncClient, name: str = "sample_resume.pdf") -> dict[str, Any]:
    data = (FIXTURES / name).read_bytes()
    r = await client.post("/api/v1/resumes", files={"file": (name, data, "application/pdf")})
    assert r.status_code == 202, r.text
    job = await wait_job(client, r.json()["job_id"])
    return {"job": job, "resume_id": r.json()["resource_id"]}


async def onboard(client: httpx.AsyncClient, role: str = "backend-developer", cities: list[str] | None = None) -> None:
    r = await client.put(
        "/api/v1/profile",
        json={
            "education": "B.Tech CSE",
            "experience_level": "fresher",
            "target_role_slug": role,
            "preferred_cities": cities or ["Chennai"],
        },
    )
    assert r.status_code == 200, r.text


@pytest.fixture
async def ready_user(user: httpx.AsyncClient) -> httpx.AsyncClient:
    """A user who has onboarded and has a parsed resume."""
    await onboard(user)
    res = await upload_resume(user)
    assert res["job"]["status"] == "done", res
    return user
