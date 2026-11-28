"""Registration, login, refresh-token rotation with reuse detection, logout, optional Google OAuth."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Conflict, Unauthorized
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    validate_password_strength,
    verify_password,
)
from app.models import Profile, RefreshToken, User

log = get_logger(__name__)
# Constant-time-ish defence against user enumeration: verify against a dummy hash when the user is unknown.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


async def register(db: AsyncSession, name: str, email: str, password: str) -> User:
    validate_password_strength(password)
    email = email.strip().lower()
    if (await db.execute(select(User.id).where(User.email == email))).first():
        raise Conflict("An account with this email already exists", code="email_taken")
    user = User(name=name.strip(), email=email, password_hash=hash_password(password), plan="free")
    db.add(user)
    await db.flush()
    db.add(Profile(user_id=user.id, preferred_cities=[]))
    await db.flush()
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = (await db.execute(select(User).where(User.email == email.strip().lower()))).scalar_one_or_none()
    if user is None or user.deleted_at is not None or not user.password_hash:
        verify_password(password, _DUMMY_HASH)
        raise Unauthorized("Invalid email or password", code="invalid_credentials")
    if not verify_password(password, user.password_hash):
        raise Unauthorized("Invalid email or password", code="invalid_credentials")
    return user


async def issue_tokens(db: AsyncSession, user: User) -> tuple[str, str, datetime]:
    raw = new_refresh_token()
    expires = datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days)
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(raw), expires_at=expires))
    await db.flush()
    return create_access_token(user.id), raw, expires


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


async def rotate_refresh(db: AsyncSession, raw: str) -> tuple[User, str, str, datetime]:
    rt = (await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))).scalar_one_or_none()
    if rt is None:
        raise Unauthorized("Invalid refresh token", code="invalid_refresh_token")
    now = datetime.now(UTC)
    if rt.revoked_at is not None:
        # Reuse of a rotated/revoked token: assume theft and revoke every session of this user.
        await revoke_all(db, rt.user_id)
        await db.commit()
        log.warning("refresh_token_reuse_detected", extra={"user_id": str(rt.user_id)})
        raise Unauthorized("Refresh token has already been used", code="refresh_token_reused")
    if _aware(rt.expires_at) <= now:
        raise Unauthorized("Refresh token expired", code="refresh_token_expired")
    user = await db.get(User, rt.user_id)
    if user is None or user.deleted_at is not None:
        raise Unauthorized("Invalid refresh token", code="invalid_refresh_token")
    rt.revoked_at = now
    access, new_raw, expires = await issue_tokens(db, user)
    return user, access, new_raw, expires


async def revoke(db: AsyncSession, raw: str) -> None:
    rt = (await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))).scalar_one_or_none()
    if rt and rt.revoked_at is None:
        rt.revoked_at = datetime.now(UTC)


async def revoke_all(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def google_login(db: AsyncSession, code: str) -> User:  # pragma: no cover - needs Google credentials
    """Exchange an OAuth code for Google user info and find-or-create the user. See docs/DEPLOYMENT.md."""
    import httpx

    s = get_settings()
    if not (s.google_client_id and s.google_client_secret and s.google_redirect_uri):
        raise Unauthorized("Google sign-in is not configured", code="oauth_not_configured")
    async with httpx.AsyncClient(timeout=10) as client:
        tok = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": s.google_client_id,
                "client_secret": s.google_client_secret,
                "redirect_uri": s.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if tok.status_code != 200:
            raise Unauthorized("Google sign-in failed", code="oauth_failed")
        info = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {tok.json()['access_token']}"},
        )
    data = info.json()
    if not data.get("email_verified"):
        raise Unauthorized("Google account email is not verified", code="oauth_failed")
    user = (await db.execute(select(User).where(User.google_sub == data["sub"]))).scalar_one_or_none()
    if user is None:
        user = (await db.execute(select(User).where(User.email == data["email"].lower()))).scalar_one_or_none()
        if user is None:
            user = User(name=data.get("name") or data["email"].split("@")[0], email=data["email"].lower(), plan="free")
            db.add(user)
            await db.flush()
            db.add(Profile(user_id=user.id, preferred_cities=[]))
        user.google_sub = data["sub"]
    await db.flush()
    return user
