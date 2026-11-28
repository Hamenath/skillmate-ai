import uuid

import httpx
import pytest

from app.core.rate_limit import get_limiter


def _email() -> str:
    return f"a-{uuid.uuid4().hex[:8]}@example.com"


async def test_register_login_me(anon: httpx.AsyncClient) -> None:
    email = _email()
    r = await anon.post("/api/v1/auth/register", json={"name": "Asha", "email": email, "password": "correct-horse-9"})
    assert r.status_code == 201
    assert r.json()["user"]["email"] == email
    assert "sm_refresh" in r.cookies
    assert r.json()["refresh_token"] is None  # browsers get the cookie only
    r = await anon.post("/api/v1/auth/login", json={"email": email.upper(), "password": "correct-horse-9"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = await anon.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == email


async def test_register_validation_and_duplicates(anon: httpx.AsyncClient) -> None:
    email = _email()
    r = await anon.post("/api/v1/auth/register", json={"name": "A", "email": "not-an-email", "password": "x" * 10})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    r = await anon.post("/api/v1/auth/register", json={"name": "A", "email": email, "password": "short"})
    assert r.status_code == 422
    r = await anon.post("/api/v1/auth/register", json={"name": "A", "email": email, "password": "password123"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "weak_password"
    assert (
        await anon.post("/api/v1/auth/register", json={"name": "A", "email": email, "password": "Good-pass-123"})
    ).status_code == 201
    r = await anon.post("/api/v1/auth/register", json={"name": "B", "email": email, "password": "Good-pass-123"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


async def test_login_wrong_password_and_unknown_user(user: httpx.AsyncClient, anon: httpx.AsyncClient) -> None:
    r = await anon.post("/api/v1/auth/login", json={"email": user.email, "password": "wrong-password"})  # type: ignore[attr-defined]
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"
    r = await anon.post("/api/v1/auth/login", json={"email": _email(), "password": "whatever-123"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


async def test_refresh_rotates_and_reuse_is_rejected(anon: httpx.AsyncClient) -> None:
    email = _email()
    r = await anon.post(
        "/api/v1/auth/register?include_refresh=true", json={"name": "R", "email": email, "password": "Rotate-me-123"}
    )
    rt1 = r.json()["refresh_token"]
    r = await anon.post("/api/v1/auth/refresh?include_refresh=true", json={"refresh_token": rt1})
    assert r.status_code == 200
    rt2 = r.json()["refresh_token"]
    assert rt2 != rt1
    # reusing the rotated token fails and revokes the whole family (rt2 too)
    r = await anon.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert r.status_code == 401 and r.json()["error"]["code"] == "refresh_token_reused"
    r = await anon.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert r.status_code == 401


async def test_refresh_via_cookie_and_logout(anon: httpx.AsyncClient) -> None:
    r = await anon.post("/api/v1/auth/register", json={"name": "C", "email": _email(), "password": "Cookie-pass-1"})
    assert r.status_code == 201
    r = await anon.post("/api/v1/auth/refresh")
    assert r.status_code == 200 and r.json()["access_token"]
    old_cookie = anon.cookies.get("sm_refresh")
    r = await anon.post("/api/v1/auth/logout")
    assert r.status_code == 204
    r = await anon.post("/api/v1/auth/refresh", json={"refresh_token": old_cookie})
    assert r.status_code == 401
    r = await anon.post("/api/v1/auth/refresh")
    assert r.status_code == 401 and r.json()["error"]["code"] == "missing_refresh_token"


async def test_refresh_with_garbage_token(anon: httpx.AsyncClient) -> None:
    r = await anon.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-real-token"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_refresh_token"


@pytest.mark.parametrize("header", [None, "Bearer garbage", "Basic abc"])
async def test_protected_route_requires_valid_token(anon: httpx.AsyncClient, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}
    r = await anon.get("/api/v1/auth/me", headers=headers)
    assert r.status_code == 401
    assert set(r.json()["error"]) == {"code", "message", "details"}


async def test_login_rate_limited_after_five_attempts(anon: httpx.AsyncClient) -> None:
    get_limiter().reset()
    codes = [
        (await anon.post("/api/v1/auth/login", json={"email": _email(), "password": "nope-nope-1"})).status_code
        for _ in range(6)
    ]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429
    r = await anon.post("/api/v1/auth/login", json={"email": _email(), "password": "nope-nope-1"})
    assert r.json()["error"]["code"] == "rate_limited"
    assert int(r.headers["Retry-After"]) > 0


async def test_expired_access_token(anon: httpx.AsyncClient, user: httpx.AsyncClient) -> None:
    from datetime import UTC, datetime, timedelta

    import jwt

    from app.core.config import get_settings

    s = get_settings()
    token = jwt.encode(
        {"sub": user.user_id, "type": "access", "exp": datetime.now(UTC) - timedelta(minutes=1)},  # type: ignore[attr-defined]
        s.jwt_secret,
        algorithm=s.jwt_algorithm,
    )
    r = await anon.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_expired"


async def test_refresh_rejects_foreign_origin(anon: httpx.AsyncClient) -> None:
    r = await anon.post("/api/v1/auth/register", json={"name": "O", "email": _email(), "password": "Origin-pass-1"})
    assert r.status_code == 201
    r = await anon.post("/api/v1/auth/refresh", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "bad_origin"
    r = await anon.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = await anon.post("/api/v1/auth/refresh", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    r = await anon.post("/api/v1/auth/refresh", headers={"Origin": "http://test"})
    assert r.status_code == 200


async def test_cookie_flags(anon: httpx.AsyncClient) -> None:
    r = await anon.post("/api/v1/auth/register", json={"name": "F", "email": _email(), "password": "Cookie-flags-1"})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api/v1/auth" in cookie
