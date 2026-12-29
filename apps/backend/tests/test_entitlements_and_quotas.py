"""
Test Suite: Centralized SaaS Entitlement Engine, Feature Gating & Quota Limits.
"""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from app.modules.billing.models import (
    OverrideType,
    SubscriptionEntitlementOverride,
    SubscriptionStatus,
    UsageAggregate,
)
from tests.billing_helpers import (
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


def test_entitlement_allowed_when_unlimited(client: TestClient) -> None:
    """Feature flagged as unlimited is immediately permitted without quota checks."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="PRO_TIER",
        features=[{"feature_key": "social.facebook.publish", "is_unlimited": True}],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    # 1. Fetch subscription
    # 2. Check override (None)
    # 3. Check plan feature
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),
        create_mock_result(scalar=plan.plan_features[0]),
    ]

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
    assert body["success"] is True
    assert body["data"]["is_allowed"] is True
    assert body["data"]["is_unlimited"] is True
    assert body["data"]["code"] == "ALLOWED_UNLIMITED"


def test_entitlement_denied_when_not_in_plan(client: TestClient) -> None:
    """Feature missing from subscription plan returns is_allowed=False."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="BASIC_TIER", features=[])
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),  # no override
        create_mock_result(scalar=None),  # not in plan
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/entitlements/check/ai.video.generation")

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["is_allowed"] is False
    assert body["data"]["code"] == "FEATURE_NOT_INCLUDED_IN_PLAN"


def test_entitlement_within_quota_returns_remaining(client: TestClient) -> None:
    """Metered feature within allowance reports accurate consumed and remaining units."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="GROWTH",
        features=[{"feature_key": "ai.tokens.gemini", "allowance": 100000, "is_unlimited": False}],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    agg = UsageAggregate(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=sub.id,
        feature_key="ai.tokens.gemini",
        billing_period_start=sub.current_period_start,
        billing_period_end=sub.current_period_end,
        units_consumed=25000,
        units_reserved=5000,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),  # override
        create_mock_result(scalar=plan.plan_features[0]),  # plan feature
        create_mock_result(scalar=agg),  # usage aggregate
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/entitlements/check/ai.tokens.gemini")

    assert res.status_code == 200
    body = res.json()
    assert body["data"]["is_allowed"] is True
    assert body["data"]["allowance"] == 100000
    assert body["data"]["consumed"] == 25000
    # remaining: 100000 - (25000 + 5000 + 1) = 69999
    assert body["data"]["remaining"] == 69999


@pytest.mark.parametrize(
    ("current_workflows", "expected_allowed", "expected_code", "expected_remaining"),
    [
        (3, True, "ALLOWED_WITHIN_QUOTA", 1),
        (5, False, "QUOTA_EXHAUSTED", 0),
        (17, False, "QUOTA_EXHAUSTED", 0),
    ],
)
def test_approval_workflow_entitlement_check_uses_existing_workflow_count(
    client: TestClient,
    current_workflows: int,
    expected_allowed: bool,
    expected_code: str,
    expected_remaining: int,
) -> None:
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="APPROVAL_QUOTA",
        features=[
            {
                "feature_key": "approvals.workflows.max",
                "allowance": 5,
                "is_unlimited": False,
            }
        ],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)
    mock_db = create_mock_db_session()
    mock_db.scalar.return_value = current_workflows
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),
        create_mock_result(scalar=plan.plan_features[0]),
        create_mock_result(scalar=None),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/entitlements/check/approvals.workflows.max")

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["is_allowed"] is expected_allowed
    assert data["code"] == expected_code
    assert data["allowance"] == 5
    assert data["consumed"] == current_workflows
    assert data["remaining"] == expected_remaining


def test_entitlement_denied_when_quota_exhausted(client: TestClient) -> None:
    """When consumed + reserved equals or exceeds allowance, code=QUOTA_EXHAUSTED."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="GROWTH",
        features=[{"feature_key": "social.post.monthly", "allowance": 50, "is_unlimited": False}],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    agg = UsageAggregate(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=sub.id,
        feature_key="social.post.monthly",
        billing_period_start=sub.current_period_start,
        billing_period_end=sub.current_period_end,
        units_consumed=50,
        units_reserved=0,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),
        create_mock_result(scalar=plan.plan_features[0]),
        create_mock_result(scalar=agg),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/entitlements/check/social.post.monthly")

    assert res.status_code == 200
    body = res.json()
    assert body["data"]["is_allowed"] is False
    assert body["data"]["code"] == "QUOTA_EXHAUSTED"
    assert body["data"]["remaining"] == 0


def test_past_due_grace_period_policy(client: TestClient) -> None:
    """In PAST_DUE state: read/view allowed, but publishing/creation blocked."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="PRO_TIER",
        features=[{"feature_key": "analytics.view", "is_unlimited": True}],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.PAST_DUE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),  # view check: sub
        create_mock_result(scalar=None),  # view check: override
        create_mock_result(scalar=plan.plan_features[0]),  # view check: plan_feature
        create_mock_result(scalar=sub),  # publish check: sub (blocked by grace period)
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res_view = client.get("/api/v1/entitlements/check/analytics.view")
        res_publish = client.get("/api/v1/entitlements/check/social.facebook.publish")

    assert res_view.status_code == 200
    # view operation bypasses past due restriction (read allowed)
    # publish is blocked
    assert res_publish.json()["data"]["is_allowed"] is False
    assert res_publish.json()["data"]["code"] == "PAYMENT_PAST_DUE_RESTRICTION"


def test_administrative_override_takes_precedence(client: TestClient) -> None:
    """An active administrative override supersedes default plan settings."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="STANDARD_TIER")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    now = datetime.now(timezone.utc)
    override = SubscriptionEntitlementOverride(
        id=uuid.uuid4(),
        subscription_id=sub.id,
        feature_key="enterprise.custom_branding",
        override_type=OverrideType.ALLOW.value,
        allowance_override=None,
        valid_from=now,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=override),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/entitlements/check/enterprise.custom_branding")

    assert res.status_code == 200
    body = res.json()
    assert body["data"]["is_allowed"] is True
    assert body["data"]["code"] == "ALLOWED_OVERRIDE_UNLIMITED"
