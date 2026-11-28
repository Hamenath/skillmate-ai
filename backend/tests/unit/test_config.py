import pytest

from app.core.config import Settings


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("http://a.com,http://b.com", ["http://a.com", "http://b.com"]),
        (" http://a.com , ", ["http://a.com"]),
        ('["http://x.com"]', ["http://x.com"]),
    ],
)
def test_cors_origins_from_env(monkeypatch: pytest.MonkeyPatch, raw: str, expected: list[str]) -> None:
    monkeypatch.setenv("CORS_ORIGINS", raw)
    assert Settings().cors_origins == expected


def test_quota_by_plan_and_broker_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    s = Settings(free_daily_llm_calls=3, pro_daily_llm_calls=30, redis_url="redis://r:6379/1")
    assert s.daily_llm_quota("free") == 3 and s.daily_llm_quota("pro") == 30
    assert s.broker_url == "redis://r:6379/1"


def test_production_requires_real_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET", "change-me-in-production-please-32b")
    config.get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError):
            config.get_settings()
    finally:
        monkeypatch.undo()
        config.get_settings.cache_clear()
