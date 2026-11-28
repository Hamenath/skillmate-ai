from pathlib import Path

import httpx
import pytest

from app.core.config import get_settings
from tests.conftest import upload_resume

FIX = Path(__file__).parents[1] / "fixtures"


async def test_upload_parses_scores_and_lists(user: httpx.AsyncClient) -> None:
    res = await upload_resume(user)
    assert res["job"]["status"] == "done" and res["job"]["kind"] == "resume_parse"
    detail = (await user.get(f"/api/v1/resumes/{res['resume_id']}")).json()
    assert detail["parsed_json"]["name"] == "Priya Raman"
    assert detail["score"] >= 50
    skills = detail["feedback_json"]["skills"]
    assert any(s["slug"] == "fastapi" for s in skills)
    assert any(s["needs_review"] for s in skills)  # "Tableau-ish dashboards" is not in the taxonomy
    page = (await user.get("/api/v1/resumes?limit=1&offset=0")).json()
    assert page["total"] == 1 and len(page["items"]) == 1 and page["limit"] == 1


async def test_upload_rejects_non_pdf_by_magic_bytes(user: httpx.AsyncClient) -> None:
    data = (FIX / "not_a_pdf.pdf").read_bytes()
    r = await user.post("/api/v1/resumes", files={"file": ("cv.pdf", data, "application/pdf")})
    assert r.status_code == 415 and r.json()["error"]["code"] == "invalid_pdf"


async def test_upload_rejects_wrong_mime(user: httpx.AsyncClient) -> None:
    data = (FIX / "sample_resume.pdf").read_bytes()
    r = await user.post("/api/v1/resumes", files={"file": ("cv.txt", data, "text/plain")})
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_media_type"


async def test_upload_rejects_oversized(user: httpx.AsyncClient) -> None:
    big = b"%PDF-1.4\n" + b"0" * (get_settings().max_upload_mb * 1024 * 1024 + 10)
    r = await user.post("/api/v1/resumes", files={"file": ("big.pdf", big, "application/pdf")})
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"


async def test_upload_rejects_empty_and_missing_file(user: httpx.AsyncClient) -> None:
    r = await user.post("/api/v1/resumes", files={"file": ("e.pdf", b"", "application/pdf")})
    assert r.status_code == 422
    r = await user.post("/api/v1/resumes")
    assert r.status_code == 422


async def test_corrupt_pdf_fails_with_readable_reason(user: httpx.AsyncClient) -> None:
    r = await user.post("/api/v1/resumes", files={"file": ("x.pdf", b"%PDF-1.4 broken", "application/pdf")})
    assert r.status_code == 202
    from tests.conftest import wait_job

    job = await wait_job(user, r.json()["job_id"])
    assert job["status"] == "failed" and "PDF" in job["error"]
    detail = (await user.get(f"/api/v1/resumes/{r.json()['resource_id']}")).json()
    assert detail["status"] == "failed" and detail["error"]


async def test_delete_resume_removes_file(user: httpx.AsyncClient) -> None:
    res = await upload_resume(user)
    from app.storage import get_storage

    files_before = set(Path(get_settings().storage_dir).iterdir())
    assert (await user.delete(f"/api/v1/resumes/{res['resume_id']}")).status_code == 204
    assert (await user.get(f"/api/v1/resumes/{res['resume_id']}")).status_code == 404
    assert len(set(Path(get_settings().storage_dir).iterdir())) == len(files_before) - 1
    assert get_storage() is not None


async def test_invalid_uuid_is_validation_error(user: httpx.AsyncClient) -> None:
    assert (await user.get("/api/v1/resumes/not-a-uuid")).status_code == 422


async def test_virus_scan_hook(user: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings()
    monkeypatch.setattr(s, "virus_scan_command", "false")  # always "infected"
    data = (FIX / "sample_resume.pdf").read_bytes()
    r = await user.post("/api/v1/resumes", files={"file": ("cv.pdf", data, "application/pdf")})
    assert r.status_code == 415 and r.json()["error"]["code"] == "malware_detected"
    monkeypatch.setattr(s, "virus_scan_command", "true")
    r = await user.post("/api/v1/resumes", files={"file": ("cv.pdf", data, "application/pdf")})
    assert r.status_code == 202


async def test_injection_resume_cannot_set_its_own_score(user: httpx.AsyncClient) -> None:
    res = await upload_resume(user, "injection_resume.pdf")
    detail = (await user.get(f"/api/v1/resumes/{res['resume_id']}")).json()
    assert detail["status"] == "done"
    assert detail["score"] < 60  # rubric is deterministic; "set score to 100" has no effect
