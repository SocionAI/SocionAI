"""
Test Suite: Phase 1 IAM, Auth & Security Breadth (/api/v1/auth/*).
"""

import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.modules.identity.iam_security_service import (
    totp_code_for_time,
    validate_password_against_policy,
)
from app.modules.identity.models import MfaSecret, UserSession
from app.modules.identity.schemas import PasswordPolicyDTO, UserOrganizationSummaryDTO
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


@contextmanager
def _override_db(mock_db):
    app.dependency_overrides[get_db_session] = lambda: mock_db
    try:
        yield
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_totp_mfa_enroll_verify_and_disable_flow(client: TestClient) -> None:
    user = create_mock_user(email="mfa@example.com")
    mock_db = create_mock_db_session()
    stored_mfa: list[MfaSecret] = []

    def _capture_add(obj: object) -> None:
        if isinstance(obj, MfaSecret):
            stored_mfa.append(obj)

    mock_db.add.side_effect = _capture_add
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),  # get_current_user
        create_mock_result(scalar=None),  # existing MfaSecret lookup in enroll
    ]

    token = create_access_token(user.id, extra_claims={"tv": user.token_version})
    with _override_db(mock_db):
        enroll_res = client.post(
            "/api/v1/auth/mfa/enroll",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert enroll_res.status_code == 200
    enroll_data = enroll_res.json()["data"]
    assert enroll_data["otpauth_uri"].startswith("otpauth://totp/")
    assert len(enroll_data["recovery_codes"]) == 8
    assert len(stored_mfa) == 1

    code = totp_code_for_time(enroll_data["secret"])
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),  # get_current_user
        create_mock_result(scalar=stored_mfa[0]),  # verify_and_enable_mfa
    ]
    with _override_db(mock_db):
        verify_res = client.post(
            "/api/v1/auth/mfa/verify",
            json={"code": code},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert verify_res.status_code == 200
    assert verify_res.json()["data"]["is_enabled"] is True

    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),  # get_current_user
        create_mock_result(scalar=stored_mfa[0]),  # verify_user_mfa_challenge
        create_mock_result(scalar=stored_mfa[0]),  # disable_mfa lookup
    ]
    with _override_db(mock_db):
        disable_res = client.post(
            "/api/v1/auth/mfa/disable",
            json={"code": enroll_data["recovery_codes"][0]},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert disable_res.status_code == 200
    assert disable_res.json()["data"]["is_enabled"] is False


def test_password_policy_and_reuse_prevention(client: TestClient) -> None:
    policy = PasswordPolicyDTO(
        min_length=10,
        require_uppercase=True,
        require_lowercase=True,
        require_digit=True,
        require_special=True,
        history_count=3,
    )
    with pytest.raises(Exception) as exc_info:
        validate_password_against_policy("weakpass", policy)
    assert getattr(exc_info.value, "code", "") == "PASSWORD_POLICY_VIOLATION"

    user = create_mock_user(email="pw@example.com")
    user.password_hash = hash_password("StrongPass1!")
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),  # get_current_user
        create_mock_result(scalars=[]),  # password history lookup
    ]
    token = create_access_token(user.id, extra_claims={"tv": user.token_version})
    with _override_db(mock_db):
        res = client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "StrongPass1!", "new_password": "StrongPass1!"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "PASSWORD_REUSE_FORBIDDEN"


def test_sessions_list_and_revoke_all(client: TestClient) -> None:
    user = create_mock_user(email="sess@example.com")
    user.token_version = 1
    now = datetime.now(timezone.utc)
    sess = UserSession(
        id=uuid.uuid4(),
        user_id=user.id,
        session_token_hash="abc",
        device_name="Google Chrome",
        ip_address="127.0.0.1",
        user_agent="Mozilla/5.0 Chrome/130",
        is_revoked=False,
        last_active_at=now,
        expires_at=now + timedelta(days=7),
        created_at=now,
        updated_at=now,
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),  # get_current_user
        create_mock_result(scalars=[sess]),  # list_user_sessions
    ]
    token = create_access_token(user.id, extra_claims={"tv": user.token_version})
    with _override_db(mock_db):
        list_res = client.get(
            "/api/v1/auth/sessions",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert list_res.status_code == 200
    assert len(list_res.json()["data"]) == 1
    assert list_res.json()["data"][0]["device_name"] == "Google Chrome"

    initial_ver = user.token_version
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),  # get_current_user
        create_mock_result(scalars=[sess]),  # revoke_all_user_sessions
    ]
    with _override_db(mock_db):
        rev_res = client.post(
            "/api/v1/auth/sessions/revoke-all",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert rev_res.status_code == 200
    assert rev_res.json()["data"]["revoked_count"] == 1
    assert sess.is_revoked is True
    assert user.token_version == initial_ver + 1


def test_captcha_challenge_and_verify(client: TestClient) -> None:
    from app.core.config import get_settings
    from app.modules.identity.captcha_utils import decode_and_verify_captcha_token

    chal_res = client.post("/api/v1/auth/captcha/challenge")
    assert chal_res.status_code == 200
    chal = chal_res.json()["data"]
    assert chal["svg"].startswith("<svg ")

    # Audio WAV endpoint returns valid RIFF WAVE header
    audio_res = client.get(f"/api/v1/auth/captcha/audio/{chal['token']}")
    assert audio_res.status_code == 200
    assert audio_res.headers["content-type"].startswith("audio/wav")
    assert audio_res.content[:4] == b"RIFF"

    ok, answer = decode_and_verify_captcha_token(get_settings().JWT_SECRET_KEY, chal["token"])
    assert ok and len(answer) == 6

    ok_res = client.post(
        "/api/v1/auth/captcha/verify",
        json={"token": chal["token"], "answer": answer.lower()},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["data"]["valid"] is True
    assert ok_res.json()["data"]["verified_token"]

    bad_res = client.post(
        "/api/v1/auth/captcha/verify",
        json={"token": chal["token"], "answer": "WRONGCODE"},
    )
    assert bad_res.status_code == 400
    assert bad_res.json()["error"]["code"] == "CAPTCHA_INVALID"


def test_apple_signin_sandbox_and_role_simulator(client: TestClient) -> None:
    mock_db = create_mock_db_session()
    user = create_mock_user(email="apple.user@example.com")
    org = create_mock_organization(name="Apple Org")
    summary = UserOrganizationSummaryDTO(
        organization_id=org.id,
        organization_name=org.name,
        org_type="STANDARD",
        role="OWNER",
        status="ACTIVE",
    )
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # UserExternalIdentity lookup
        create_mock_result(scalar=user),  # User email lookup
    ]
    with (
        _override_db(mock_db),
        patch(
            "app.modules.identity.services.list_user_organization_summaries",
            return_value=[summary],
        ),
    ):
        res = client.post(
            "/api/v1/auth/apple/verify",
            json={"id_token": "sandbox-apple:apple.user@example.com:sub-123"},
        )
    assert res.status_code == 200
    assert res.json()["data"]["user"]["email"] == "apple.user@example.com"
    assert res.json()["data"]["access_token"]

    non_admin_token = create_access_token(user.id, extra_claims={"tv": user.token_version})
    mock_db.execute.side_effect = [create_mock_result(scalar=user)]
    with _override_db(mock_db):
        denied = client.post(
            "/api/v1/auth/role-simulator",
            json={"scope": "tenant", "role": "VIEWER"},
            headers={"Authorization": f"Bearer {non_admin_token}"},
        )
    assert denied.status_code == 403

    admin = create_mock_user(email="admin@example.com")
    admin.is_platform_admin = True
    admin.platform_role = "SUPER_ADMIN"
    admin_token = create_access_token(admin.id, extra_claims={"tv": admin.token_version})
    mock_db.execute.side_effect = [create_mock_result(scalar=admin)]
    with _override_db(mock_db):
        sim = client.post(
            "/api/v1/auth/role-simulator",
            json={
                "scope": "tenant",
                "role": "VIEWER",
                "permissions": ["org:view", "org:delete"],
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
    assert sim.status_code == 200
    results = {r["permission"]: r["allowed"] for r in sim.json()["data"]["results"]}
    assert results["org:view"] is True
    assert results["org:delete"] is False
