from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORM


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RefreshIn(BaseModel):
    refresh_token: str | None = Field(default=None, description="Optional: browsers send the httpOnly cookie instead")


class UserOut(ORM):
    id: uuid.UUID
    name: str
    email: str
    plan: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    refresh_token: str | None = Field(
        default=None,
        description="Only returned when ?include_refresh=true "
        "(non-browser clients). Browsers receive it as an httpOnly cookie.",
    )
    user: UserOut
