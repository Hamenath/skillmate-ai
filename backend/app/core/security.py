"""Password hashing, JWT access tokens and opaque refresh tokens."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import Unauthorized, ValidationFailed

# A compact list of the most common passwords (subset of public breach top lists), all >= 8 chars.
COMMON_PASSWORDS = frozenset(
    {
        "password",
        "password1",
        "password123",
        "12345678",
        "123456789",
        "1234567890",
        "qwerty123",
        "qwertyuiop",
        "iloveyou",
        "11111111",
        "00000000",
        "abc12345",
        "abcd1234",
        "sunshine",
        "princess",
        "football",
        "baseball",
        "welcome1",
        "welcome123",
        "letmein1",
        "admin123",
        "passw0rd",
        "p@ssw0rd",
        "p@ssword",
        "trustno1",
        "1q2w3e4r",
        "1qaz2wsx",
        "qwerty12",
        "zaq12wsx",
        "superman",
        "starwars",
        "whatever",
        "computer",
        "michelle",
        "jennifer",
        "corvette",
        "mercedes",
        "internet",
        "changeme",
        "asdfghjkl",
        "asdf1234",
        "123123123",
        "987654321",
        "88888888",
        "12341234",
        "1234qwer",
        "qwer1234",
        "password!",
        "skillmate",
        "skillmate123",
        "india123",
        "chennai123",
        "bangalore",
        "hyderabad",
    }
)


def validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise ValidationFailed("Password must be at least 8 characters", code="weak_password")
    if len(password.encode()) > 72:
        raise ValidationFailed("Password must be at most 72 bytes", code="weak_password")
    if password.lower() in COMMON_PASSWORDS:
        raise ValidationFailed("This password is too common; choose another", code="weak_password")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_access_token(user_id: uuid.UUID, extra: dict[str, Any] | None = None) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=s.access_token_minutes),
        "jti": uuid.uuid4().hex,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_access_token(token: str) -> uuid.UUID:
    s = get_settings()
    try:
        payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise Unauthorized("Access token expired", code="token_expired")
    except jwt.PyJWTError:
        raise Unauthorized("Invalid access token", code="invalid_token")
    if payload.get("type") != "access":
        raise Unauthorized("Invalid token type", code="invalid_token")
    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        raise Unauthorized("Invalid access token", code="invalid_token")


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
