"""User A must never read or modify user B's resources (404, not 403), and account deletion is complete."""

from pathlib import Path

import httpx
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import ActivityLog, GapSnapshot, Interview, RefreshToken, Resume, Roadmap, User, UserSkill
from tests.conftest import onboard, upload_resume, wait_job


async def _setup_b(b: httpx.AsyncClient) -> dict:
    await onboard(b)
    res = await upload_resume(b)
    r = await b.post("/api/v1/gaps/analyze", json={"role_slug": "backend-developer"})
    gap_job = r.json()["job_id"]
    await wait_job(b, gap_job)
    r = await b.post("/api/v1/roadmaps", json={"role_slug": "backend-developer", "weeks": 2, "hours_per_week": 5})
    await wait_job(b, r.json()["job_id"])
    rm = (await b.get("/api/v1/roadmaps/latest")).json()
    iv = (await b.post("/api/v1/interviews", json={"role_slug": "backend-developer"})).json()
    return {"resume": res["resume_id"], "job": gap_job, "item": rm["weeks"][0]["items"][0]["id"], "interview": iv["id"]}


async def test_cross_user_access_returns_404(make_user) -> None:  # type: ignore[no-untyped-def]
    a, b = await make_user(name="A"), await make_user(name="B")
    ids = await _setup_b(b)
    checks = [
        a.get(f"/api/v1/resumes/{ids['resume']}"),
        a.delete(f"/api/v1/resumes/{ids['resume']}"),
        a.get(f"/api/v1/jobs/status/{ids['job']}"),
        a.patch(f"/api/v1/roadmap-items/{ids['item']}", json={"completed": True}),
        a.get(f"/api/v1/interviews/{ids['interview']}"),
        a.get(f"/api/v1/interviews/{ids['interview']}/report"),
        a.post(f"/api/v1/interviews/{ids['interview']}/answer", json={"answer": "hijack"}),
    ]
    for coro in checks:
        r = await coro
        assert r.status_code == 404, (r.request.url, r.status_code)
        assert r.json()["error"]["code"] == "not_found"
    # A sees none of B's data in lists
    assert (await a.get("/api/v1/resumes")).json()["total"] == 0
    assert (await a.get("/api/v1/gaps/latest")).status_code == 404
    assert (await a.get("/api/v1/roadmaps/latest")).status_code == 404
    assert (await a.get("/api/v1/interviews")).json()["total"] == 0
    # B's data is untouched
    assert (await b.get(f"/api/v1/resumes/{ids['resume']}")).status_code == 200
    rm = (await b.get("/api/v1/roadmaps/latest")).json()
    assert rm["weeks"][0]["items"][0]["completed"] is False
    assert (await b.get(f"/api/v1/interviews/{ids['interview']}")).json()["turns"][0]["answer"] is None


async def test_unauthenticated_access_is_401(anon: httpx.AsyncClient) -> None:
    for method, url in [
        ("GET", "/api/v1/resumes"),
        ("POST", "/api/v1/gaps/analyze"),
        ("GET", "/api/v1/gaps/history"),
        ("POST", "/api/v1/roadmaps"),
        ("GET", "/api/v1/progress/summary"),
        ("POST", "/api/v1/interviews"),
        ("GET", "/api/v1/jobs/matches"),
        ("GET", "/api/v1/jobs/1"),
        ("DELETE", "/api/v1/users/me"),
        ("GET", "/api/v1/users/me/export"),
        ("PATCH", "/api/v1/roadmap-items/1"),
    ]:
        r = await anon.request(method, url)
        assert r.status_code == 401, url


async def test_export_returns_all_my_data(make_user) -> None:  # type: ignore[no-untyped-def]
    b = await make_user(name="Exporter")
    await _setup_b(b)
    r = await b.get("/api/v1/users/me/export")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    data = r.json()
    assert data["user"]["email"] == b.email
    assert len(data["resumes"]) == 1 and data["resumes"][0]["parsed"]["name"] == "Priya Raman"
    assert data["skills"] and data["gap_snapshots"] and data["roadmaps"] and data["interviews"]
    assert "password_hash" not in str(data)


async def test_delete_account_removes_rows_and_files(make_user, db) -> None:  # type: ignore[no-untyped-def]
    keep = await make_user(name="Keeper")
    await upload_resume(keep)
    victim = await make_user(name="Leaver")
    await _setup_b(victim)
    await victim.patch(f"/api/v1/roadmap-items/{(await _first_item(victim))}", json={"completed": True})
    uid = victim.user_id
    import uuid as _uuid

    u = _uuid.UUID(uid)
    paths = list((await db.execute(select(Resume.file_path).where(Resume.user_id == u))).scalars())
    storage = Path(get_settings().storage_dir)
    assert paths and all((storage / p).exists() for p in paths)

    r = await victim.delete("/api/v1/users/me")
    assert r.status_code == 204
    assert (await victim.get("/api/v1/auth/me")).status_code == 401
    assert (await victim.post("/api/v1/auth/refresh")).status_code == 401
    for model in (User, Resume, UserSkill, GapSnapshot, Roadmap, Interview, ActivityLog, RefreshToken):
        col = model.id if model is User else model.user_id  # type: ignore[attr-defined]
        n = (await db.execute(select(func.count()).select_from(model).where(col == u))).scalar_one()
        assert n == 0, model.__name__
    assert not any((storage / p).exists() for p in paths)
    # other users are unaffected
    assert (await keep.get("/api/v1/resumes")).json()["total"] == 1


async def _first_item(c: httpx.AsyncClient) -> int:
    rm = (await c.get("/api/v1/roadmaps/latest")).json()
    return int(rm["weeks"][0]["items"][0]["id"])
