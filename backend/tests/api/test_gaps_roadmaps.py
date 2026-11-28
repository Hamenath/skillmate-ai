import httpx

from tests.conftest import wait_job


async def _analyze(c: httpx.AsyncClient, role: str = "backend-developer") -> dict:
    r = await c.post("/api/v1/gaps/analyze", json={"role_slug": role})
    assert r.status_code == 202, r.text
    assert (await wait_job(c, r.json()["job_id"]))["status"] == "done"
    return (await c.get("/api/v1/gaps/latest")).json()


async def test_gap_requires_resume_and_valid_role(user: httpx.AsyncClient) -> None:
    r = await user.post("/api/v1/gaps/analyze", json={"role_slug": "backend-developer"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "no_resume"
    assert (await user.get("/api/v1/gaps/latest")).status_code == 404
    assert (await user.post("/api/v1/gaps/analyze", json={"role_slug": "nope"})).status_code == 404
    assert (await user.post("/api/v1/gaps/analyze", json={})).status_code == 422


async def test_gap_analysis_and_history(ready_user: httpx.AsyncClient) -> None:
    g1 = await _analyze(ready_user)
    assert 0 < g1["readiness"] < 100
    names = {s["slug"] for s in g1["matched"]}
    assert {"python", "rest-apis", "postgresql"} <= names  # used in experience/projects
    assert "sql" in {s["slug"] for s in g1["weak"]}  # only listed in the skills section -> level 1
    assert all(s["coverage"] == 0 for s in g1["missing"])
    assert all(0 < s["coverage"] < 0.67 for s in g1["weak"])
    assert g1["by_category"] and g1["role_slug"] == "backend-developer"
    await _analyze(ready_user)
    hist = (await ready_user.get("/api/v1/gaps/history")).json()
    assert hist["total"] == 2 and len(hist["items"]) == 2
    other = await _analyze(ready_user, "data-analyst")
    assert other["role_slug"] == "data-analyst"
    assert (await ready_user.get("/api/v1/gaps/history?role_slug=backend-developer")).json()["total"] == 2
    latest_be = (await ready_user.get("/api/v1/gaps/latest?role_slug=backend-developer")).json()
    assert latest_be["role_slug"] == "backend-developer"


async def test_roadmap_covers_missing_skills_and_progress(ready_user: httpx.AsyncClient) -> None:
    assert (await ready_user.get("/api/v1/roadmaps/latest")).status_code == 404
    r = await ready_user.post(
        "/api/v1/roadmaps", json={"role_slug": "backend-developer", "weeks": 4, "hours_per_week": 6}
    )
    assert r.status_code == 202
    assert (await wait_job(ready_user, r.json()["job_id"]))["status"] == "done"
    gap = (await ready_user.get("/api/v1/gaps/latest")).json()
    rm = (await ready_user.get("/api/v1/roadmaps/latest")).json()
    assert rm["status"] == "done" and len(rm["weeks"]) == 4
    planned = {i["skill_slug"] for w in rm["weeks"] for i in w["items"]}
    assert {s["slug"] for s in gap["missing"]} <= planned
    assert all(w["mini_project"] and w["mini_project"]["mini_project"] for w in rm["weeks"])
    assert all(
        i["resource_url"] is None or i["resource_url"].startswith("https://") for w in rm["weeks"] for i in w["items"]
    )

    first = rm["weeks"][0]["items"][0]
    r = await ready_user.patch(f"/api/v1/roadmap-items/{first['id']}", json={"completed": True})
    assert r.status_code == 200 and r.json()["completed"] is True
    assert r.json()["streak"]["current"] == 1 and r.json()["completion"]["done"] == 1
    # idempotent toggle
    r = await ready_user.patch(f"/api/v1/roadmap-items/{first['id']}", json={"completed": True})
    assert r.json()["completion"]["done"] == 1
    summary = (await ready_user.get("/api/v1/progress/summary")).json()
    assert summary["streak"]["active_today"] and summary["completion"]["done"] == 1
    assert summary["total_minutes"] > 0 and len(summary["activity_14d"]) == 14
    assert summary["next_items"] and summary["next_items"][0]["id"] != first["id"]
    assert (await ready_user.get("/api/v1/roadmaps/latest")).json()["weeks"][0]["items"][0]["completed"]
    r = await ready_user.patch(f"/api/v1/roadmap-items/{first['id']}", json={"completed": False})
    assert r.json()["completion"]["done"] == 0
    assert (await ready_user.patch("/api/v1/roadmap-items/999999", json={"completed": True})).status_code == 404
    assert (await ready_user.patch(f"/api/v1/roadmap-items/{first['id']}", json={})).status_code == 422


async def test_completing_a_skill_raises_readiness(ready_user: httpx.AsyncClient) -> None:
    r = await ready_user.post(
        "/api/v1/roadmaps", json={"role_slug": "backend-developer", "weeks": 2, "hours_per_week": 10}
    )
    await wait_job(ready_user, r.json()["job_id"])
    before = (await ready_user.get("/api/v1/gaps/latest")).json()
    rm = (await ready_user.get("/api/v1/roadmaps/latest")).json()
    missing_slug = before["missing"][0]["slug"]
    for w in rm["weeks"]:
        for it in w["items"]:
            if it["skill_slug"] == missing_slug:
                await ready_user.patch(f"/api/v1/roadmap-items/{it['id']}", json={"completed": True})
    after = await _analyze(ready_user)
    assert after["readiness"] > before["readiness"]
    assert missing_slug in {s["slug"] for s in after["matched"]}
    trend = (await ready_user.get("/api/v1/progress/summary")).json()["readiness_trend"]
    assert len(trend) >= 2 and trend[-1]["readiness"] > trend[0]["readiness"]
    # unchecking reverts the self-learned skill
    for w in rm["weeks"]:
        for it in w["items"]:
            if it["skill_slug"] == missing_slug:
                await ready_user.patch(f"/api/v1/roadmap-items/{it['id']}", json={"completed": False})
    reverted = await _analyze(ready_user)
    assert missing_slug in {s["slug"] for s in reverted["missing"]}


async def test_roadmap_validation_and_cache(ready_user: httpx.AsyncClient) -> None:
    for body in (
        {"role_slug": "backend-developer", "weeks": 0},
        {"role_slug": "backend-developer", "weeks": 99},
        {"role_slug": "backend-developer", "hours_per_week": 0},
    ):
        assert (await ready_user.post("/api/v1/roadmaps", json=body)).status_code == 422
    jobs = []
    for _ in range(2):
        r = await ready_user.post(
            "/api/v1/roadmaps", json={"role_slug": "qa-engineer", "weeks": 3, "hours_per_week": 7}
        )
        jobs.append(await wait_job(ready_user, r.json()["job_id"]))
    assert all(j["status"] == "done" for j in jobs)


async def test_roadmap_requires_resume(user: httpx.AsyncClient) -> None:
    r = await user.post("/api/v1/roadmaps", json={"role_slug": "backend-developer"})
    assert r.status_code == 409
