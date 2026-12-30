"""
Test Suite: Authentication Lifecycle (/api/v1/auth/*), Cookie Fallback & Platform Admin Guards.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.database import get_db_session
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.main import app
from app.modules.identity import services as identity_services
from app.modules.identity.models import User
from app.modules.identity.schemas import UserOrganizationSummaryDTO
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_register_user_with_organization_returns_tokens_and_cookies(client: TestClient) -> None:
    """Registering a user with an organization name issues tokens, cookies, and membership summary."""
    mock_db = create_mock_db_session()
    created_org = create_mock_organization(name="SocionAI Labs")
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # existing user lookup
    ]

    summary = UserOrganizationSummaryDTO(
        organization_id=created_org.id,
        organization_name=created_org.name,
        org_type="STANDARD",
        role="OWNER",
        status="ACTIVE",
    )

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db_session] = _override_db
    try:
        with (
            patch(
                "app.modules.tenancy.services.create_organization",
                new=AsyncMock(return_value=created_org),
            ) as mock_create_org,
            patch(
                "app.modules.identity.services.list_user_organization_summaries",
                new=AsyncMock(return_value=[summary]),
            ),
        ):
            res = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "Founder@Example.com",
                    "password": "StrongPassword!123",
                    "full_name": "Alex Founder",
                    "organization_name": "SocionAI Labs",
                    "org_type": "STANDARD",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 201
    mock_create_org.assert_awaited_once()
    body = res.json()
    assert body["success"] is True
    assert body["data"]["access_token"]
    assert body["data"]["refresh_token"]
    assert body["data"]["user"]["email"] == "founder@example.com"
    assert body["data"]["default_organization_id"] == str(created_org.id)
    assert "access_token" in res.cookies
    assert "refresh_token" in res.cookies


def test_register_duplicate_email_returns_conflict(client: TestClient) -> None:
    """Duplicate email registration returns 409 Conflict."""
    existing = create_mock_user(email="taken@example.com")
    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=existing)

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db_session] = _override_db
    try:
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": "taken@example.com",
                "password": "StrongPassword!123",
                "full_name": "Duplicate User",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CONFLICT_ERROR"


def test_bootstrap_admin_conflict_when_admin_exists(client: TestClient) -> None:
    """Platform admin bootstrap rejects creation if an administrator already exists."""
    existing_admin = create_mock_user(email="root@platform.example.com")
    existing_admin.is_platform_admin = True
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(),
        create_mock_result(scalar=existing_admin),
    ]

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db_session] = _override_db
    try:
        with patch.object(
            identity_services.settings, "BOOTSTRAP_ADMIN_TOKEN", SecretStr("test-token")
        ):
            res = client.post(
                "/api/v1/auth/bootstrap-admin",
                headers={"X-Bootstrap-Token": "test-token"},
                json={
                    "email": "second-admin@platform.example.com",
                    "password": "StrongPassword!123",
                    "full_name": "Second Admin",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CONFLICT_ERROR"


@pytest.mark.parametrize("token", [None, "wrong-token"])
def test_bootstrap_rejects_missing_or_invalid_token(client: TestClient, token: str | None) -> None:
    with patch.object(identity_services.settings, "BOOTSTRAP_ADMIN_TOKEN", SecretStr("test-token")):
        res = client.post(
            "/api/v1/auth/bootstrap-admin",
            headers={"X-Bootstrap-Token": token} if token else {},
            json={
                "email": "admin@platform.example.com",
                "password": "StrongPassword!123",
                "full_name": "Platform Admin",
            },
        )
    assert res.status_code == 403


def test_bootstrap_disabled_without_configured_token(client: TestClient) -> None:
    with patch.object(identity_services.settings, "BOOTSTRAP_ADMIN_TOKEN", SecretStr("")):
        res = client.post(
            "/api/v1/auth/bootstrap-admin",
            headers={"X-Bootstrap-Token": "anything"},
            json={
                "email": "admin@platform.example.com",
                "password": "StrongPassword!123",
                "full_name": "Platform Admin",
            },
        )
    assert res.status_code == 403


def test_login_success_invalid_password_and_disabled_user(client: TestClient) -> None:
    """Login verifies hashed credentials and rejects invalid passwords or disabled accounts."""
    now = datetime.now(timezone.utc)
    active_user = User(
        id=uuid.uuid4(),
        email="member@example.com",
        password_hash=hash_password("CorrectPass!99"),
        full_name="Active Member",
        is_active=True,
        is_verified=True,
        is_platform_admin=False,
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )
    disabled_user = User(
        id=uuid.uuid4(),
        email="disabled@example.com",
        password_hash=hash_password("CorrectPass!99"),
        full_name="Disabled Member",
        is_active=False,
        is_verified=True,
        is_platform_admin=False,
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=active_user),
        create_mock_result(all_items=[]),
        create_mock_result(scalar=active_user),
        create_mock_result(scalar=disabled_user),
    ]

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db_session] = _override_db
    try:
        ok_res = client.post(
            "/api/v1/auth/login",
            json={"email": "member@example.com", "password": "CorrectPass!99"},
        )
        assert ok_res.status_code == 200
        assert ok_res.json()["data"]["access_token"]
        assert "access_token" in ok_res.cookies

        bad_res = client.post(
            "/api/v1/auth/login",
            json={"email": "member@example.com", "password": "WrongPassword"},
        )
        assert bad_res.status_code == 401
        assert bad_res.json()["error"]["code"] == "UNAUTHORIZED"

        disabled_res = client.post(
            "/api/v1/auth/login",
            json={"email": "disabled@example.com", "password": "CorrectPass!99"},
        )
        assert disabled_res.status_code == 403
        assert disabled_res.json()["error"]["code"] == "ACCOUNT_DISABLED"
    finally:
        app.dependency_overrides.clear()


def test_refresh_token_body_cookie_and_access_token_rejection(client: TestClient) -> None:
    """Refresh accepts a valid refresh token and rejects access tokens or missing tokens."""
    user = create_mock_user(email="refresh@example.com")
    user.is_platform_admin = False

    valid_refresh = create_refresh_token(subject=user.id, extra_claims={"email": user.email})
    access_instead_of_refresh = create_access_token(
        subject=user.id, extra_claims={"email": user.email}
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),
        create_mock_result(all_items=[]),
    ]

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db_session] = _override_db
    try:
        res_ok = client.post("/api/v1/auth/refresh", json={"refresh_token": valid_refresh})
        assert res_ok.status_code == 200
        assert res_ok.json()["data"]["refresh_token"]

        res_wrong_type = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": access_instead_of_refresh}
        )
        assert res_wrong_type.status_code == 401

        client.cookies.clear()
        res_missing = client.post("/api/v1/auth/refresh")
        assert res_missing.status_code == 401
    finally:
        client.cookies.clear()
        app.dependency_overrides.clear()


def test_me_and_logout_with_bearer_and_cookie_fallback(client: TestClient) -> None:
    """GET /auth/me resolves user via HttpOnly access_token cookie and POST /auth/logout succeeds."""
    user = create_mock_user(email="cookie-user@example.com")
    user.is_platform_admin = False
    access_token = create_access_token(subject=user.id, extra_claims={"email": user.email})

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=user),
        create_mock_result(all_items=[]),
    ]

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db_session] = _override_db
    try:
        unauth = client.get("/api/v1/auth/me")
        assert unauth.status_code == 401

        client.cookies.set("access_token", access_token)
        me_res = client.get("/api/v1/auth/me")
        assert me_res.status_code == 200
        assert me_res.json()["data"]["user"]["email"] == "cookie-user@example.com"
    finally:
        client.cookies.clear()
        app.dependency_overrides.clear()

    logout_res = client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    assert logout_res.json()["data"]["message"] == "Logged out successfully."


def test_admin_organizations_requires_platform_admin(client: TestClient) -> None:
    """Platform admin routes reject regular tenant users with 403 and allow platform admins."""
    regular_user = create_mock_user(email="tenant-owner@example.com")
    regular_user.is_platform_admin = False
    org = create_mock_organization(name="Tenant One")

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalars=[org])

    with fastapi_dependency_overrides(
        app,
        user=regular_user,
        org=org,
        role="OWNER",
        mock_db=mock_db,
    ):
        denied = client.get("/api/v1/admin/organizations")
        assert denied.status_code == 403

    platform_admin = create_mock_user(email="superadmin@socionai.local")
    platform_admin.is_platform_admin = True
    platform_admin.platform_role = "SUPER_ADMIN"
    with fastapi_dependency_overrides(
        app,
        user=platform_admin,
        org=org,
        role="OWNER",
        mock_db=mock_db,
    ):
        allowed = client.get("/api/v1/admin/organizations")
        assert allowed.status_code == 200
        assert len(allowed.json()["data"]) == 1
