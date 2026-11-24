"""
Test Suite: Customer Subscription Lifecycle Transitions & Dunning Policies.
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from app.modules.billing.models import (
    SubscriptionStatus,
)
from tests.billing_helpers import (
    create_mock_billing_profile,
    create_mock_plan,
    create_mock_subscription,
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


def test_get_current_tenant_subscription(client: TestClient) -> None:
    """Authorized tenant member can fetch current active subscription."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_MONTHLY", name="Professional", price=Decimal("99.00"))
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=sub)

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/subscriptions/current")

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ACTIVE"
    assert body["data"]["plan_code"] == "PRO_MONTHLY"


def test_subscription_checkout_flow(client: TestClient) -> None:
    """Initiating checkout creates a hosted checkout session and stages subscription."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_MONTHLY", price=Decimal("99.00"))
    profile = create_mock_billing_profile(org.id)

    mock_db = create_mock_db_session()
    # 1. get_plan_by_code
    # 2. get_or_create_billing_profile
    # 3. get_tenant_subscription (None -> new sub)
    # 4. generate_invoice_number count for sandbox checkout invoice
    mock_db.execute.side_effect = [
        create_mock_result(scalar=plan),
        create_mock_result(scalar=profile),
        create_mock_result(scalar=None),
        create_mock_result(scalar=0),
    ]

    payload = {
        "plan_code": "PRO_MONTHLY",
        "billing_cycle": "MONTHLY",
        "payment_provider": "mock",
        "success_url": "https://app.damco.com/success",
        "cancel_url": "https://app.damco.com/cancel",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.SUBSCRIPTIONS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/subscriptions/checkout", json=payload)

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "checkout_url" in body["data"]
    assert body["data"]["amount_due"] == "99.00"
    assert mock_db.commit.called


def test_subscription_checkout_with_trial(client: TestClient) -> None:
    """Selecting a plan with trial_days stages subscription in TRIALING status."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="TRIAL_PLAN", price=Decimal("49.00"), trial_days=14)
    profile = create_mock_billing_profile(org.id)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=plan),
        create_mock_result(scalar=profile),
        create_mock_result(scalar=None),
        create_mock_result(scalar=0),
    ]

    payload = {
        "plan_code": "TRIAL_PLAN",
        "billing_cycle": "MONTHLY",
        "payment_provider": "mock",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.SUBSCRIPTIONS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/subscriptions/checkout", json=payload)

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["status"] == "TRIALING"


def test_cancel_subscription_at_period_end(client: TestClient) -> None:
    """Cancelling at period end marks cancel_at_period_end=True without immediate revocation."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_MONTHLY")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=sub)

    payload = {
        "immediate": False,
        "reason": "Scaling down marketing spend",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.SUBSCRIPTIONS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/subscriptions/cancel", json=payload)

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert sub.cancel_at_period_end is True
    assert sub.status == "ACTIVE"


def test_cancel_subscription_immediate(client: TestClient) -> None:
    """Immediate cancellation marks status=CANCELLED and sets cancelled_at."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_MONTHLY")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=sub)

    payload = {
        "immediate": True,
        "reason": "Business closure",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.SUBSCRIPTIONS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/subscriptions/cancel", json=payload)

    assert res.status_code == 200
    assert sub.status == "CANCELLED"
    assert sub.cancelled_at is not None


def test_renew_subscription_extends_period(client: TestClient) -> None:
    """Renewing subscription extends current_period_end and ensures ACTIVE status."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_MONTHLY")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.PAST_DUE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=sub),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.SUBSCRIPTIONS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/subscriptions/renew")

    assert res.status_code == 200
    assert sub.status == "ACTIVE"
    assert sub.grace_period_end_at is None
