import uuid

import jwt
import pytest

from app.core.config import get_settings
from app.core.errors import Unauthorized, ValidationFailed
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    validate_password_strength,
    verify_password,
)


def test_password_hash_roundtrip() -> None:
    h = hash_password("a-Very-good-pass")
    assert h.startswith("$2b$") and verify_password("a-Very-good-pass", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", "not-a-bcrypt-hash")


@pytest.mark.parametrize("pw", ["short", "password123", "Password123", "12345678", "x" * 80])
def test_weak_passwords_rejected(pw: str) -> None:
    with pytest.raises(ValidationFailed):
        validate_password_strength(pw)


def test_strong_password_accepted() -> None:
    validate_password_strength("Tr1cky-Phrase")


def test_access_token_roundtrip_and_claims() -> None:
    uid = uuid.uuid4()
    tok = create_access_token(uid)
    assert decode_access_token(tok) == uid
    payload = jwt.decode(tok, get_settings().jwt_secret, algorithms=["HS256"])
    assert payload["type"] == "access"
    assert payload["exp"] - payload["iat"] == get_settings().access_token_minutes * 60


def test_tampered_or_wrong_type_tokens_rejected() -> None:
    s = get_settings()
    with pytest.raises(Unauthorized):
        decode_access_token(create_access_token(uuid.uuid4()) + "x")
    with pytest.raises(Unauthorized):
        decode_access_token(jwt.encode({"sub": str(uuid.uuid4()), "type": "refresh"}, s.jwt_secret))
    with pytest.raises(Unauthorized):
        decode_access_token(jwt.encode({"sub": "not-a-uuid", "type": "access"}, s.jwt_secret))
    with pytest.raises(Unauthorized):
        decode_access_token(jwt.encode({"sub": str(uuid.uuid4()), "type": "access"}, "another-secret-entirely"))


def test_refresh_tokens_are_random_and_hashed() -> None:
    a, b = new_refresh_token(), new_refresh_token()
    assert a != b and len(a) >= 40
    assert hash_token(a) != a and len(hash_token(a)) == 64
