"""End-to-end happy path across the API with the mock provider and eager workers."""

import httpx

from tests.conftest import onboard, upload_resume, wait_job


async def test_full_user_journey(user: httpx.AsyncClient) -> None:
    await onboard(user, role="backend-developer", cities=["Chennai", "Remote"])
    res = await upload_resume(user)
    assert res["job"]["status"] == "done", res["job"]
    r = await user.get(f"/api/v1/resumes/{res['resume_id']}")
    body = r.json()
    assert body["status"] == "done"
    assert 0 < body["score"] <= 100
    assert body["feedback_json"]["fixes"]
    assert set(body["feedback_json"]["rubric"]) == {"sections", "quantified", "skills", "length", "formatting"}

    r = await user.post("/api/v1/gaps/analyze", json={"role_slug": "backend-developer"})
    assert r.status_code == 202
    assert (await wait_job(user, r.json()["job_id"]))["status"] == "done"
    gap = (await user.get("/api/v1/gaps/latest")).json()
    assert 0 <= gap["readiness"] <= 100
    assert gap["matched"] and gap["missing"]

    r = await user.post("/api/v1/roadmaps", json={"role_slug": "backend-developer", "weeks": 6, "hours_per_week": 8})
    assert r.status_code == 202
    job = await wait_job(user, r.json()["job_id"])
    assert job["status"] == "done", job
    rm = (await user.get("/api/v1/roadmaps/latest")).json()
    assert len(rm["weeks"]) == 6

    r = await user.post("/api/v1/interviews", json={"role_slug": "backend-developer"})
    assert r.status_code == 201, r.text
    iv = r.json()
    for _ in range(iv["total_questions"]):
        r = await user.post(
            f"/api/v1/interviews/{iv['id']}/answer",
            json={
                "answer": "REST uses resources and HTTP verbs; for example GET is idempotent, "
                "but POST is not. Status codes signal results."
            },
        )
        assert r.status_code == 202, r.text
        assert (await wait_job(user, r.json()["job_id"]))["status"] == "done"
    report = (await user.get(f"/api/v1/interviews/{iv['id']}/report")).json()
    assert len(report["study_plan"]) == 3

    matches = (await user.get("/api/v1/jobs/matches")).json()
    assert matches["items"]
    summary = (await user.get("/api/v1/progress/summary")).json()
    assert summary["readiness"] is not None
