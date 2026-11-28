import httpx
import pytest

from app.core.config import get_settings
from tests.conftest import onboard, upload_resume, wait_job

GOOD = (
    "Encapsulation hides state, inheritance reuses behaviour, polymorphism lets one interface have many "
    "implementations and abstraction exposes only essentials. For example, in my project I used it; however "
    "composition is often better."
)


async def _answer(c: httpx.AsyncClient, iid: str, text: str) -> dict:
    r = await c.post(f"/api/v1/interviews/{iid}/answer", json={"answer": text})
    assert r.status_code == 202, r.text
    return await wait_job(c, r.json()["job_id"])


async def test_interview_full_flow_scores_and_report(user: httpx.AsyncClient) -> None:
    r = await user.post("/api/v1/interviews", json={"role_slug": "python-developer"})
    assert r.status_code == 201
    iv = r.json()
    assert iv["status"] == "active" and iv["current_question"]["kind"] == "bank" and iv["total_questions"] >= 3
    assert (await user.get(f"/api/v1/interviews/{iv['id']}/report")).status_code == 409
    kinds = []
    for i in range(iv["total_questions"]):
        state = (await user.get(f"/api/v1/interviews/{iv['id']}")).json()
        kinds.append(state["current_question"]["kind"])
        job = await _answer(user, iv["id"], GOOD if i % 2 == 0 else "Not sure.")
        assert job["status"] == "done"
    assert kinds[:3] == ["bank", "followup", "bank"]
    final = (await user.get(f"/api/v1/interviews/{iv['id']}")).json()
    assert final["status"] == "completed" and final["current_question"] is None
    for t in final["turns"]:
        assert set(t["score"]) == {"correctness", "depth", "clarity", "average"}
        assert all(0 <= t["score"][k] <= 10 for k in ("correctness", "depth", "clarity"))
        assert t["feedback"]
    rep = (await user.get(f"/api/v1/interviews/{iv['id']}/report")).json()
    assert 0 <= rep["overall"] <= 100 and len(rep["study_plan"]) == 3
    assert rep["strengths"] and rep["weaknesses"] and set(rep["dimensions"]) == {"correctness", "depth", "clarity"}
    # cannot answer a completed interview
    r = await user.post(f"/api/v1/interviews/{iv['id']}/answer", json={"answer": "more"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "interview_not_active"
    lst = (await user.get("/api/v1/interviews")).json()
    assert lst["total"] == 1
    summary = (await user.get("/api/v1/progress/summary")).json()
    assert summary["last_interview"]["overall"] == rep["overall"]


async def test_interview_validation(user: httpx.AsyncClient) -> None:
    assert (await user.post("/api/v1/interviews", json={"role_slug": "nope"})).status_code == 404
    iv = (await user.post("/api/v1/interviews", json={"role_slug": "qa-engineer"})).json()
    assert (await user.post(f"/api/v1/interviews/{iv['id']}/answer", json={"answer": ""})).status_code == 422
    assert (await user.post(f"/api/v1/interviews/{iv['id']}/answer", json={"answer": "x" * 6000})).status_code == 422


async def test_job_matches_ranked_with_boosts(user: httpx.AsyncClient) -> None:
    assert (await user.get("/api/v1/jobs/matches")).status_code == 404  # no resume yet
    await onboard(user, role="backend-developer", cities=["Chennai"])
    await upload_resume(user)
    res = (await user.get("/api/v1/jobs/matches?limit=50")).json()
    items = res["items"]
    assert res["total"] >= 20 and items
    scores = [m["score"] for m in items]
    assert scores == sorted(scores, reverse=True)
    for m in items:
        boost = (1.10 if m["city_match"] else 1.0) * (1.05 if m["experience_match"] else 1.0)
        assert m["score"] == pytest.approx(m["similarity"] * boost, abs=1e-3)
        assert m["city_match"] == (m["job"]["location"] == "Chennai")
        assert 0 <= m["fit_percent"] <= 100
        assert m["job"]["is_sample"] is True
    assert any(m["city_match"] for m in items) and any(m["experience_match"] for m in items)
    top_titles = " ".join(m["job"]["title"] for m in items[:5]).lower()
    assert any(k in top_titles for k in ("backend", "python", "full-stack"))
    pune = (await user.get("/api/v1/jobs/matches?city=Pune")).json()["items"]
    assert pune and all(m["job"]["location"] == "Pune" for m in pune)
    job = (await user.get(f"/api/v1/jobs/{items[0]['job']['id']}")).json()
    assert job["title"] == items[0]["job"]["title"]
    assert (await user.get("/api/v1/jobs/999999")).status_code == 404


async def test_llm_quota_returns_429(user: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "free_daily_llm_calls", 3)
    await upload_resume(user)  # resume parse + feedback = 2 LLM calls
    r = await user.post("/api/v1/interviews", json={"role_slug": "qa-engineer"})
    assert r.status_code == 429
    body = r.json()["error"]
    assert body["code"] == "quota_exceeded" and body["details"]["limit"] == 3 and body["details"]["used"] == 2
    assert int(r.headers["Retry-After"]) > 0
    p = (await user.get("/api/v1/profile")).json()
    assert p["llm_calls_today"] == 2 and p["llm_daily_quota"] == 3
    monkeypatch.setattr(get_settings(), "free_daily_llm_calls", 0)
    data = (__import__("pathlib").Path(__file__).parents[1] / "fixtures" / "sample_resume.pdf").read_bytes()
    r = await user.post("/api/v1/resumes", files={"file": ("cv.pdf", data, "application/pdf")})
    assert r.status_code == 429
