"""
Test Suite: Strict Multi-Tenant Isolation for Subscriptions, Billing Profiles & Invoices.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from tests.billing_helpers import (
    create_mock_billing_profile,
    create_mock_invoice,
)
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


def test_cross_tenant_invoice_isolation(client: TestClient) -> None:
    """User from Organization A cannot view or retrieve invoices belonging to Organization B."""
    user_a = create_mock_user(email="user_a@tenant-a.com")
    org_a = create_mock_organization(name="Tenant Alpha")

    org_b = create_mock_organization(name="Tenant Beta")
    profile_b = create_mock_billing_profile(org_b.id)
    inv_b = create_mock_invoice(org_b.id, profile_b.id, invoice_number="INV-2026-B001")

    mock_db = create_mock_db_session()
    # Query filters by (Invoice.id == inv_b.id, Invoice.organization_id == org_a.id) -> returns None
    mock_db.execute.return_value = create_mock_result(scalar=None)

    with fastapi_dependency_overrides(
        app,
        user=user_a,
        org=org_a,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get(f"/api/v1/invoices/{inv_b.id}")

    assert res.status_code == 404
    assert res.json()["success"] is False
    assert "not found" in res.json()["error"]["message"].lower()


def test_billing_profile_scoped_to_active_organization(client: TestClient) -> None:
    """Billing profile query is strictly partitioned by active context organization_id."""
    user = create_mock_user()
    org_a = create_mock_organization(name="Org A")
    profile_a = create_mock_billing_profile(org_a.id, legal_name="Legal Entity A")

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=profile_a)

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org_a,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/billing/profile")

    assert res.status_code == 200
    assert res.json()["data"]["organization_id"] == str(org_a.id)
    assert res.json()["data"]["legal_name"] == "Legal Entity A"


def test_unauthorized_member_cannot_manage_billing(client: TestClient) -> None:
    """Member without BILLING_MANAGE is prohibited from updating billing profiles."""
    user = create_mock_user()
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    payload = {"legal_name": "Unauthorized Modification"}

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BILLING_VIEW.value],  # Has VIEW, lacks MANAGE
        mock_db=mock_db,
    ):
        res = client.patch("/api/v1/billing/profile", json=payload)

    assert res.status_code == 403
    assert res.json()["success"] is False


def test_subscription_required_when_tenant_has_no_plan(client: TestClient) -> None:
    """When an organization has no subscription, feature check returns SUBSCRIPTION_REQUIRED."""
    user = create_mock_user()
    org = create_mock_organization()

    mock_db = create_mock_db_session()
    # Subscription lookup returns None
    mock_db.execute.return_value = create_mock_result(scalar=None)

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/entitlements/check/social.facebook.publish")

    assert res.status_code == 200
    body = res.json()
    assert body["data"]["is_allowed"] is False
    assert body["data"]["code"] == "SUBSCRIPTION_REQUIRED"


def test_cross_tenant_reservation_confirm_and_release_isolated(client: TestClient) -> None:
    """Confirming/releasing a reservation from another organization returns 404."""
    user_a = create_mock_user(email="owner_a@tenant-a.com")
    org_a = create_mock_organization(name="Tenant Alpha")
    foreign_reservation_id = uuid.uuid4()

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user_a,
        org=org_a,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        confirm_res = client.post(f"/api/v1/usage/confirm/{foreign_reservation_id}?actual_units=10")
        release_res = client.post(f"/api/v1/usage/release/{foreign_reservation_id}")

    assert confirm_res.status_code == 404
    assert confirm_res.json()["error"]["code"] == "RESERVATION_NOT_FOUND"
    assert release_res.status_code == 404
    assert release_res.json()["error"]["code"] == "RESERVATION_NOT_FOUND"
    mock_db.commit.assert_not_awaited()


def test_member_without_billing_manage_cannot_confirm_reservation(client: TestClient) -> None:
    """Member without BILLING_MANAGE is rejected with 403 on confirm/release endpoints."""
    user = create_mock_user(email="viewer@tenant.com")
    org = create_mock_organization(name="Tenant Viewer")
    reservation_id = uuid.uuid4()
    mock_db = create_mock_db_session()

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        confirm_res = client.post(f"/api/v1/usage/confirm/{reservation_id}")
        release_res = client.post(f"/api/v1/usage/release/{reservation_id}")

    assert confirm_res.status_code == 403
    assert release_res.status_code == 403
