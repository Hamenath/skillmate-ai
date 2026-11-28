"""Resume upload, listing, deletion and the async parse/score job."""

from __future__ import annotations

import asyncio
import re
import shlex
import uuid

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import LLMOutputError, get_llm_client
from app.ai.prompts import render
from app.ai.providers.mock import MockProvider
from app.ai.resume_parser import (
    ParsedResume,
    ResumeFeedback,
    TextExtractionError,
    extract_pdf_text,
    parse_resume,
    score_resume,
)
from app.core.config import get_settings
from app.core.errors import NotFound, PayloadTooLarge, UnsupportedMedia, ValidationFailed
from app.core.logging import get_logger
from app.models import BackgroundJob, Profile, Resume, Role, UsageEvent
from app.services.background import PermanentJobError, create_job, handler, on_fail
from app.services.skills import save_resume_skills
from app.storage import get_storage

log = get_logger(__name__)
PDF_MIME = {"application/pdf", "application/x-pdf"}
PDF_MAGIC = b"%PDF-"


async def read_and_validate_upload(file: UploadFile) -> bytes:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise PayloadTooLarge(
            f"File is larger than {get_settings().max_upload_mb} MB", details={"max_bytes": max_bytes}
        )
    if not data:
        raise ValidationFailed("The uploaded file is empty", code="empty_file")
    if (file.content_type or "").lower() not in PDF_MIME:
        raise UnsupportedMedia("Only PDF files are accepted", details={"content_type": file.content_type})
    if not data.startswith(PDF_MAGIC):
        raise UnsupportedMedia("The file content is not a valid PDF", code="invalid_pdf")
    await virus_scan(data)
    return data


async def virus_scan(data: bytes) -> None:
    """Optional hook: if VIRUS_SCAN_COMMAND is set (e.g. 'clamdscan --no-summary -'), a non-zero exit rejects."""
    cmd = get_settings().virus_scan_command
    if not cmd:
        return
    proc = await asyncio.create_subprocess_exec(
        *shlex.split(cmd),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.communicate(data)
    if proc.returncode != 0:
        raise UnsupportedMedia("The file failed the malware scan", code="malware_detected")


def safe_filename(name: str | None) -> str:
    base = (name or "resume.pdf").replace("\\", "/").split("/")[-1]
    base = re.sub(r"[^\w.\- ()]", "_", base)[:200]
    return base or "resume.pdf"


async def create_resume(
    db: AsyncSession, user_id: uuid.UUID, data: bytes, filename: str | None
) -> tuple[Resume, BackgroundJob]:
    key = await get_storage().save(data, suffix=".pdf")
    resume = Resume(
        user_id=user_id, file_path=key, original_filename=safe_filename(filename), size_bytes=len(data), status="queued"
    )
    db.add(resume)
    await db.flush()
    job = await create_job(db, user_id, "resume_parse", resource_type="resume", resource_id=str(resume.id))
    return resume, job


async def get_resume(db: AsyncSession, user_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
    r = (await db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))).scalar_one_or_none()
    if r is None:
        raise NotFound("Resume not found")
    return r


async def list_resumes(db: AsyncSession, user_id: uuid.UUID, limit: int, offset: int) -> tuple[list[Resume], int]:
    total = (await db.execute(select(func.count()).select_from(Resume).where(Resume.user_id == user_id))).scalar_one()
    rows = (
        (
            await db.execute(
                select(Resume)
                .where(Resume.user_id == user_id)
                .order_by(Resume.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)


async def latest_done_resume(db: AsyncSession, user_id: uuid.UUID) -> Resume | None:
    return (
        await db.execute(
            select(Resume)
            .where(Resume.user_id == user_id, Resume.status == "done")
            .order_by(Resume.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def delete_resume(db: AsyncSession, user_id: uuid.UUID, resume_id: uuid.UUID) -> None:
    r = await get_resume(db, user_id, resume_id)
    await get_storage().delete(r.file_path)
    await db.delete(r)


async def _target_role_title(db: AsyncSession, user_id: uuid.UUID) -> str:
    prof = await db.get(Profile, user_id)
    if prof and prof.target_role_id:
        role = await db.get(Role, prof.target_role_id)
        if role:
            return role.title
    return "a software/data role"


@handler("resume_parse")
async def process_resume(db: AsyncSession, job: BackgroundJob) -> None:
    resume = await get_resume(db, job.user_id, uuid.UUID(str(job.resource_id)))
    if resume.status == "done":
        return
    resume.status = "processing"
    await db.commit()

    data = await get_storage().read(resume.file_path)
    try:
        text = await asyncio.to_thread(extract_pdf_text, data)
    except TextExtractionError as e:
        raise PermanentJobError(str(e))

    client = get_llm_client()
    try:
        parsed = await parse_resume(client, db, job.user_id, text)
    except LLMOutputError as e:
        raise PermanentJobError(
            "We could not understand this resume's structure after several attempts. "
            f"Please check that it is a standard resume. ({e.attempts} attempts)"
        )
    db.add(UsageEvent(user_id=job.user_id, kind="resume_parse"))

    skills = await save_resume_skills(db, job.user_id, parsed)
    canonical = sum(1 for s in skills if s["slug"])
    score, rubric = score_resume(parsed, text, canonical)
    feedback = await _feedback(db, job.user_id, parsed, rubric, score)

    resume.parsed_json = parsed.model_dump()
    resume.score = score
    resume.feedback_json = {"rubric": rubric, **feedback.model_dump(), "skills": skills}
    resume.status = "done"
    resume.error = None


async def _feedback(
    db: AsyncSession, user_id: uuid.UUID, parsed: ParsedResume, rubric: dict[str, object], score: int
) -> ResumeFeedback:
    role = await _target_role_title(db, user_id)
    import json

    prompt = render(
        "resume_feedback",
        "v1",
        target_role=role,
        rubric=json.dumps(rubric),
        parsed_resume=json.dumps(parsed.model_dump())[:12000],
    )
    ctx = {"rubric": rubric, "parsed": parsed.model_dump(), "score": score, "target_role": role}
    try:
        return await get_llm_client().generate_json(
            db=db, user_id=user_id, prompt=prompt, schema=ResumeFeedback, context=ctx, max_retries=1
        )
    except LLMOutputError:
        # Fall back to rubric-derived fixes rather than failing the whole parse.
        log.warning("resume_feedback_fallback")
        resp = await MockProvider()._complete_feedback(ctx)
        return ResumeFeedback.model_validate(resp)


@on_fail("resume_parse")
async def _resume_failed(db: AsyncSession, job: BackgroundJob, reason: str) -> None:
    if job.resource_id:
        r = await db.get(Resume, uuid.UUID(job.resource_id))
        if r:
            r.status = "failed"
            r.error = reason
