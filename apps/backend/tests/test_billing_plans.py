"""
Test Suite: Administrative & Public SaaS Subscription Plans.
"""

import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from app.modules.billing.models import FeatureCatalogue
from tests.billing_helpers import create_mock_plan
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


def test_list_public_subscription_plans(client: TestClient) -> None:
    """Public plans endpoint lists active plans without requiring auth."""
    mock_db = create_mock_db_session()
    plan1 = create_mock_plan(code="STARTER", name="Starter Plan", price=Decimal("29.00"))
    plan2 = create_mock_plan(code="PRO", name="Professional Plan", price=Decimal("99.00"))

    mock_db.execute.return_value = create_mock_result(scalars=[plan1, plan2])

    with fastapi_dependency_overrides(
        app,
        user=create_mock_user(),
        org=create_mock_organization(),
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/plans")

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert len(body["data"]) == 2
    assert body["data"][0]["code"] == "STARTER"
    assert body["data"][1]["code"] == "PRO"


def test_get_subscription_plan_by_code(client: TestClient) -> None:
    """Public plans endpoint retrieves plan by unique code."""
    mock_db = create_mock_db_session()
    plan = create_mock_plan(
        code="ENTERPRISE",
        name="Enterprise Plan",
        price=Decimal("499.00"),
        features=[{"feature_key": "ai.tokens", "allowance": 1000000}],
    )
    mock_db.execute.return_value = create_mock_result(scalar=plan)

    with fastapi_dependency_overrides(
        app,
        user=create_mock_user(),
        org=create_mock_organization(),
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/plans/ENTERPRISE")

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["code"] == "ENTERPRISE"
    assert body["data"]["price"] == "499.00"


def test_admin_create_subscription_plan(client: TestClient) -> None:
    """Platform administrator with BILLING_ADMIN_MANAGE can create a new plan with features."""
    user = create_mock_user()
    user.is_platform_admin = True
    user.platform_role = "SUPER_ADMIN"
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    # 1st query: check code exists (None)
    # 2nd query: re-query loaded plan
    created_plan = create_mock_plan(
        code="AGENCY_TIER",
        name="Agency Growth Tier",
        price=Decimal("199.00"),
        trial_days=14,
        features=[{"feature_key": "social.facebook.publish", "is_unlimited": True}],
    )
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=created_plan),
    ]

    payload = {
        "code": "AGENCY_TIER",
        "name": "Agency Growth Tier",
        "description": "Multi-client agency growth plan",
        "plan_type": "AGENCY",
        "billing_cycle": "MONTHLY",
        "price": "199.00",
        "currency": "USD",
        "trial_days": 14,
        "tier_level": 3,
        "is_public": True,
        "features": [
            {
                "feature_key": "social.facebook.publish",
                "is_enabled": True,
                "allowance": 0,
                "period": "MONTHLY",
                "is_unlimited": True,
            }
        ],
        "limits": {"client_workspaces": 10},
        "metadata": {"tag": "agency-special"},
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.PLANS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/admin/plans", json=payload)

    assert res.status_code == 201
    body = res.json()
    assert body["success"] is True
    assert body["data"]["code"] == "AGENCY_TIER"
    assert mock_db.commit.called


def test_non_admin_cannot_create_subscription_plan(client: TestClient) -> None:
    """User without PLANS_MANAGE is rejected with 403 Forbidden."""
    user = create_mock_user()
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    payload = {
        "code": "HACKED_TIER",
        "name": "Free Everything",
        "price": "0.00",
        "features": [],
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/admin/plans", json=payload)

    assert res.status_code == 403
    assert res.json()["success"] is False


def test_admin_update_subscription_plan(client: TestClient) -> None:
    """Platform administrator can update plan pricing and feature allowances."""
    user = create_mock_user()
    user.is_platform_admin = True
    user.platform_role = "SUPER_ADMIN"
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    plan = create_mock_plan(code="PRO_MONTHLY", name="Professional", price=Decimal("99.00"))
    mock_db.execute.side_effect = [
        create_mock_result(scalar=plan),
        create_mock_result(scalar=plan),
    ]

    payload = {
        "price": "109.00",
        "name": "Professional Plus",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.PLANS_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.patch(f"/api/v1/admin/plans/{plan.id}", json=payload)

    assert res.status_code == 200
    assert res.json()["success"] is True
    assert mock_db.commit.called


def test_feature_catalogue_management(client: TestClient) -> None:
    """Platform administrator can register and list feature catalogue capabilities."""
    user = create_mock_user()
    user.is_platform_admin = True
    user.platform_role = "SUPER_ADMIN"
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    cat_entry = FeatureCatalogue(
        id=uuid.uuid4(),
        feature_key="ai.tokens.gemini",
        name="Gemini 1.5 Pro Token Quota",
        description="Generative token usage",
        category="AI",
        default_unit="TOKENS",
        is_active=True,
    )
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalars=[cat_entry]),
    ]

    create_payload = {
        "feature_key": "ai.tokens.gemini",
        "name": "Gemini 1.5 Pro Token Quota",
        "description": "Generative token usage",
        "category": "AI",
        "default_unit": "TOKENS",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.PLANS_MANAGE.value],
        mock_db=mock_db,
    ):
        res_create = client.post("/api/v1/admin/feature-catalogue", json=create_payload)
        res_list = client.get("/api/v1/admin/feature-catalogue")

    assert res_create.status_code == 201
    assert res_list.status_code == 200
    assert len(res_list.json()["data"]) == 1
    assert res_list.json()["data"][0]["feature_key"] == "ai.tokens.gemini"
