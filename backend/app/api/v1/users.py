from __future__ import annotations

from fastapi import APIRouter, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import DB, CurrentUser
from app.api.v1.auth import COOKIE, COOKIE_PATH
from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.models import Profile, Role
from app.schemas.common import ERRORS
from app.schemas.domain import ProfileIn, ProfileOut
from app.services import account
from app.services.quota import llm_calls_today
from app.services.roles import get_role_by_slug

router = APIRouter(tags=["users"], responses=ERRORS)


async def _profile_out(db: DB, user: CurrentUser, prof: Profile) -> ProfileOut:
    role = await db.get(Role, prof.target_role_id) if prof.target_role_id else None
    s = get_settings()
    return ProfileOut(
        education=prof.education,
        experience_level=prof.experience_level,
        target_role_id=prof.target_role_id,
        target_role_slug=role.slug if role else None,
        preferred_cities=prof.preferred_cities or [],
        updated_at=prof.updated_at,
        onboarded=bool(prof.target_role_id and prof.education),
        llm_provider=s.llm_provider,
        llm_calls_today=await llm_calls_today(db, user),
        llm_daily_quota=s.daily_llm_quota(user.plan),
    )


@router.get("/profile", response_model=ProfileOut)
async def get_profile(db: DB, user: CurrentUser) -> ProfileOut:
    prof = await account.get_or_create_profile(db, user.id)
    await db.commit()
    return await _profile_out(db, user, prof)


@router.put("/profile", response_model=ProfileOut)
async def put_profile(body: ProfileIn, db: DB, user: CurrentUser) -> ProfileOut:
    prof = await account.get_or_create_profile(db, user.id)
    if body.target_role_slug:
        try:
            prof.target_role_id = (await get_role_by_slug(db, body.target_role_slug)).id
        except Exception:
            raise ValidationFailed("Unknown target role", details={"field": "target_role_slug"})
    else:
        prof.target_role_id = None
    prof.education = body.education
    prof.experience_level = body.experience_level
    prof.preferred_cities = body.preferred_cities
    await db.commit()
    await db.refresh(prof)
    return await _profile_out(db, user, prof)


@router.delete(
    "/users/me", status_code=status.HTTP_204_NO_CONTENT, summary="Permanently delete my account, files and all data"
)
async def delete_me(db: DB, user: CurrentUser) -> Response:
    await account.delete_account(db, user)
    await db.commit()
    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    resp.delete_cookie(COOKIE, path=COOKIE_PATH, domain=get_settings().cookie_domain)
    return resp


@router.get("/users/me/export", summary="Export all my data as JSON")
async def export_me(db: DB, user: CurrentUser) -> JSONResponse:
    data = await account.export_data(db, user)
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="skillmate-export.json"'})
