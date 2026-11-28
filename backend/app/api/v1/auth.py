from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.core.errors import AppError, Unauthorized
from app.core.rate_limit import rate_limit
from app.schemas.auth import LoginIn, RefreshIn, RegisterIn, TokenOut, UserOut
from app.schemas.common import ErrorResponse
from app.services import auth as svc

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE = "sm_refresh"
COOKIE_PATH = "/api/v1/auth"
LIMITED: dict[int | str, dict[str, Any]] = {429: {"model": ErrorResponse, "description": "Rate limited (5/min/IP)"}}


def _set_cookie(resp: Response, token: str, expires: datetime) -> None:
    s = get_settings()
    resp.set_cookie(
        COOKIE,
        token,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path=COOKIE_PATH,
        domain=s.cookie_domain,
        max_age=s.refresh_token_days * 86400,
        expires=expires,
    )


def check_origin(request: Request) -> None:
    """CSRF defence in depth for cookie-authenticated endpoints: browsers always send Origin on POST."""
    origin = request.headers.get("origin")
    if origin is None:
        return  # non-browser client (uses the JSON body token) or very old browser
    same = f"{request.url.scheme}://{request.headers.get('host', '')}"
    if origin == same or origin in get_settings().cors_origins:
        return
    raise AppError("Request origin is not allowed", code="bad_origin", status_code=403)


def _token_out(user: object, access: str, refresh: str, include_refresh: bool) -> TokenOut:
    return TokenOut(
        access_token=access,
        expires_in=get_settings().access_token_minutes * 60,
        refresh_token=refresh if include_refresh else None,
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("auth:register"))],
    responses={409: {"model": ErrorResponse}, **LIMITED},
)
async def register(body: RegisterIn, db: DB, response: Response, include_refresh: bool = Query(False)) -> TokenOut:
    user = await svc.register(db, body.name, body.email, body.password)
    access, refresh, exp = await svc.issue_tokens(db, user)
    await db.commit()
    _set_cookie(response, refresh, exp)
    return _token_out(user, access, refresh, include_refresh)


@router.post(
    "/login",
    response_model=TokenOut,
    dependencies=[Depends(rate_limit("auth:login"))],
    responses={401: {"model": ErrorResponse}, **LIMITED},
)
async def login(body: LoginIn, db: DB, response: Response, include_refresh: bool = Query(False)) -> TokenOut:
    user = await svc.authenticate(db, body.email, body.password)
    access, refresh, exp = await svc.issue_tokens(db, user)
    await db.commit()
    _set_cookie(response, refresh, exp)
    return _token_out(user, access, refresh, include_refresh)


@router.post(
    "/refresh",
    response_model=TokenOut,
    dependencies=[Depends(check_origin), Depends(rate_limit("auth:refresh", per_minute=20))],
    responses={401: {"model": ErrorResponse}, **LIMITED},
)
async def refresh(
    request: Request, response: Response, db: DB, body: RefreshIn | None = None, include_refresh: bool = Query(False)
) -> TokenOut:
    raw = (body.refresh_token if body else None) or request.cookies.get(COOKIE)
    if not raw:
        raise Unauthorized("Missing refresh token", code="missing_refresh_token")
    user, access, new_raw, exp = await svc.rotate_refresh(db, raw)
    await db.commit()
    _set_cookie(response, new_raw, exp)
    return _token_out(user, access, new_raw, include_refresh)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(check_origin)])
async def logout(request: Request, response: Response, db: DB, body: RefreshIn | None = None) -> Response:
    raw = (body.refresh_token if body else None) or request.cookies.get(COOKIE)
    if raw:
        await svc.revoke(db, raw)
        await db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(COOKIE, path=COOKIE_PATH, domain=get_settings().cookie_domain)
    return response


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.get(
    "/google/callback",
    response_model=TokenOut,
    include_in_schema=True,
    summary="Google OAuth callback (optional; see docs/DEPLOYMENT.md)",
)
async def google_callback(code: str, db: DB, response: Response) -> TokenOut:  # pragma: no cover
    user = await svc.google_login(db, code)
    access, refresh, exp = await svc.issue_tokens(db, user)
    await db.commit()
    _set_cookie(response, refresh, exp)
    return _token_out(user, access, refresh, False)
