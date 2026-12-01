"""Prompt 33: regressions for password migration and strict session validation."""

import base64
import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import Response

from app.core import security
from app.modules.identity import router, services
from app.modules.identity.schemas import UserLoginDTO
from tests.tenancy_helpers import create_mock_db_session, create_mock_result, create_mock_user


def legacy_hash(password: str) -> str:
    salt = b"legacy-test-salt!"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"pbkdf2_sha256$600000${salt.hex()}${digest.hex()}"


def signed_token(payload: object, algorithm: str = "HS256") -> str:
    def encode(value: object) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    body = f"{encode({'alg': algorithm, 'typ': 'JWT'})}.{encode(payload)}"
    digest = hmac.new(security.settings.JWT_SECRET_KEY.encode(), body.encode(), hashlib.sha256)
    signature = base64.urlsafe_b64encode(digest.digest()).decode().rstrip("=")
    return f"{body}.{signature}"


def test_argon_passwords_are_salted_and_legacy_hashes_still_verify() -> None:
    first = security.hash_password("Strong!Password99")
    second = security.hash_password("Strong!Password99")
    assert first.startswith("$argon2id$")
    assert first != second
    assert security.verify_password("Strong!Password99", first)
    assert not security.verify_password("Wrong!Password99", first)
    assert security.verify_password("Legacy!Password99", legacy_hash("Legacy!Password99"))
    assert not security.verify_password("wrong", legacy_hash("Legacy!Password99"))
    assert not security.verify_password("anything", "$argon2id$invalid")


@pytest.mark.parametrize(
    "claim,value",
    [
        ("exp", None),
        ("exp", True),
        ("exp", 0),
        ("exp", "9999999999"),
        ("sub", ""),
        ("sub", None),
        ("type", "unknown"),
        ("type", None),
    ],
)
def test_signed_tokens_require_valid_claims(claim: str, value: object) -> None:
    payload = {"sub": "test-user", "type": "access", "exp": int(time.time()) + 60}
    payload[claim] = value
    assert security.decode_access_token(signed_token(payload)) is None


def test_token_algorithm_and_payload_shape_are_validated() -> None:
    payload = {"sub": "test-user", "type": "access", "exp": int(time.time()) + 60}
    assert security.decode_access_token(signed_token(payload)) is not None
    assert security.decode_access_token(signed_token(payload, "none")) is None
    assert security.decode_access_token(signed_token([])) is None
    assert security.decode_access_token(security.create_refresh_token("test-user")) is None


@pytest.mark.parametrize(
    "environment,secure",
    [("development", False), ("qa", True), ("staging", True), ("production", True)],
)
def test_session_cookies_are_strict_and_secure_outside_local_dev(
    environment: str, secure: bool
) -> None:
    response = Response()
    with patch.object(router.settings, "ENVIRONMENT", environment):
        router._attach_session_cookies(response, "access-test-token", "refresh-test-token")
    cookies = response.headers.getlist("set-cookie")
    assert len(cookies) == 2
    for cookie in cookies:
        assert "HttpOnly" in cookie
        assert "SameSite=strict" in cookie
        assert ("; Secure" in cookie) is secure


@pytest.mark.asyncio
async def test_successful_login_upgrades_legacy_hash_without_resetting_password() -> None:
    user = create_mock_user()
    user.password_hash = legacy_hash("Legacy!Password99")
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=user)
    with patch.object(services, "list_user_organization_summaries", new=AsyncMock(return_value=[])):
        authenticated, _ = await services.authenticate_user(
            db, UserLoginDTO(email=user.email, password="Legacy!Password99")
        )
    assert authenticated.password_hash.startswith("$argon2id$")
    assert security.verify_password("Legacy!Password99", authenticated.password_hash)
