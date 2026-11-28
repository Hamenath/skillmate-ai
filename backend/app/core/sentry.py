from __future__ import annotations

from app.core.config import Settings


def init_sentry(settings: Settings) -> bool:
    """Initialise Sentry only when a DSN is configured (no-op otherwise)."""
    if not settings.sentry_dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(  # type: ignore[call-arg]
        dsn=settings.sentry_dsn, environment=settings.environment, traces_sample_rate=0.1, send_default_pii=False
    )
    return True
