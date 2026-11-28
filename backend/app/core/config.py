"""Application settings, loaded only from environment variables (and an optional .env file)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SkillMate AI"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Database / queue
    database_url: str = "postgresql+asyncpg://skillmate:skillmate@localhost:5432/skillmate"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str | None = None
    celery_task_always_eager: bool = False

    # Auth
    jwt_secret: str = Field(default="change-me-in-production-please-32b", min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None

    # HTTP
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173", "http://localhost:8080"]
    behind_https: bool = False
    auth_rate_limit_per_minute: int = 5
    rate_limit_enabled: bool = True

    # Quotas
    free_daily_llm_calls: int = 20
    pro_daily_llm_calls: int = 200

    # AI
    llm_provider: Literal["mock", "gemini", "openai"] = "mock"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: float = 60.0
    embedding_provider: Literal["hash", "sentence-transformers"] = "hash"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    skill_similarity_threshold: float = 0.82
    interview_questions: int = 5

    # Storage
    storage_backend: Literal["local", "s3"] = "local"
    storage_dir: Path = Path("/tmp/skillmate-uploads")  # noqa: S108 - overridden via env in deploys
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str | None = None
    max_upload_mb: int = 5
    virus_scan_command: str | None = None

    # Data
    data_dir: Path = REPO_ROOT / "data"

    # Observability
    sentry_dsn: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            if v.strip().startswith("["):
                return json.loads(v)
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def daily_llm_quota(self, plan: str) -> int:
        return self.pro_daily_llm_calls if plan == "pro" else self.free_daily_llm_calls


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.environment == "production":
        if s.jwt_secret.startswith("change-me") or len(s.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be a random value of at least 32 characters in production")
        if s.cookie_samesite == "none" and not s.cookie_secure:
            raise RuntimeError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true")
    return s
