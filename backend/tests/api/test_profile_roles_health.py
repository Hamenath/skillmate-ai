import httpx


async def test_health_and_ready(anon: httpx.AsyncClient) -> None:
    r = await anon.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-request-id"]
    assert "default-src 'none'" in r.headers["content-security-policy"]
    r = await anon.get("/ready")
    assert r.status_code == 200 and r.json()["checks"]["database"] == "ok"


async def test_request_id_is_propagated(anon: httpx.AsyncClient) -> None:
    r = await anon.get("/health", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"
    r = await anon.get("/health", headers={"X-Request-ID": "bad id with spaces!"})
    assert r.headers["x-request-id"] != "bad id with spaces!"


async def test_openapi_and_unknown_route(anon: httpx.AsyncClient) -> None:
    assert (await anon.get("/api/v1/openapi.json")).json()["info"]["title"] == "SkillMate AI API"
    r = await anon.get("/api/v1/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


async def test_roles_list_and_detail(user: httpx.AsyncClient, anon: httpx.AsyncClient) -> None:
    assert (await anon.get("/api/v1/roles")).status_code == 401
    roles = (await user.get("/api/v1/roles")).json()
    assert len(roles) >= 12 and {"ml-engineer", "data-analyst", "business-analyst"} <= {r["slug"] for r in roles}
    d = (await user.get("/api/v1/roles/ml-engineer")).json()
    assert abs(sum(s["weight"] for s in d["required_skills"]) - 100) < 0.01
    assert all(len(s["resources"]) >= 3 for s in d["required_skills"])
    assert len(d["mini_projects"]) >= 2 and d["question_count"] >= 15
    assert (await user.get("/api/v1/roles/astronaut")).status_code == 404


async def test_profile_get_put_and_validation(user: httpx.AsyncClient, anon: httpx.AsyncClient) -> None:
    assert (await anon.get("/api/v1/profile")).status_code == 401
    p = (await user.get("/api/v1/profile")).json()
    assert p["onboarded"] is False and p["llm_provider"] == "mock" and p["llm_daily_quota"] == 20
    r = await user.put(
        "/api/v1/profile",
        json={
            "education": "BCA",
            "experience_level": "junior",
            "target_role_slug": "data-analyst",
            "preferred_cities": ["Pune", "pune", " Remote "],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["target_role_slug"] == "data-analyst" and body["preferred_cities"] == ["Pune", "Remote"]
    assert body["onboarded"] is True
    r = await user.put("/api/v1/profile", json={"experience_level": "wizard"})
    assert r.status_code == 422
    r = await user.put("/api/v1/profile", json={"target_role_slug": "astronaut"})
    assert r.status_code == 422
