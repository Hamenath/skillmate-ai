from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Paginated(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class JobAccepted(BaseModel):
    job_id: str
    status: str
    resource_type: str | None = None
    resource_id: str | None = None


class JobStatus(BaseModel):
    job_id: str
    kind: str
    status: str
    resource_type: str | None
    resource_id: str | None
    error: str | None
    created_at: str
    updated_at: str


ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing or invalid token"},
    404: {"model": ErrorResponse, "description": "Not found (also returned for other users' resources)"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}
