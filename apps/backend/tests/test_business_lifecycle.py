"""
Test Suite: Business Profile Lifecycle, Taxonomy, Search, Multi-Business & Archival.
"""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.entitlements import EntitlementDecision
from app.main import app
from app.modules.business.models import BusinessRole
from tests.business_helpers import (
    create_mock_business,
    create_mock_category,
    create_mock_industry,
    create_mock_member_assignment,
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


def test_create_business_success(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Authorized organization member can create a business profile within plan quota."""
    user = create_mock_user()
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    allowed_decision = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Business quota available.",
        feature_key="business.count",
        allowance=5,
        consumed=1,
    )
    monkeypatch.setattr(
        "app.modules.business.services.check_entitlement",
        AsyncMock(return_value=allowed_decision),
    )

    # 1. Organization FOR UPDATE lock, 2. Active count, 3. Subscription sync, 4. Slug uniqueness check
    mock_db.execute.side_effect = [
        create_mock_result(scalar=org),
        create_mock_result(scalar=1),
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
    ]

    payload = {
        "organization_id": str(org.id),
        "name": "Apex Digital Labs",
        "legal_name": "Apex Digital Labs Inc",
        "website": "https://apexdigital.example.com",
        "email": "contact@apexdigital.example.com",
        "phone": "+12025550144",
        "brand_name": "Apex",
        "brand_tagline": "Pioneering Automation",
        "country": "US",
        "timezone": "America/New_York",
        "currency": "USD",
        "primary_keywords": ["ai", "marketing"],
        "marketing_preferences": {"newsletter": True},
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BUSINESS_CREATE.value],
        mock_db=mock_db,
    ):
        response = client.post("/api/v1/businesses", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["name"] == "Apex Digital Labs"
        assert data["data"]["slug"] == "apex-digital-labs"
        assert data["data"]["status"] == "ACTIVE"


def test_get_business_details(client: TestClient) -> None:
    """Assigned business member can fetch business details by business ID."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id, name="Starlight Cafe")
    assignment = create_mock_member_assignment(
        business.id, user.id, location_id=None, role=BusinessRole.VIEWER
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[assignment]),  # authorize_business_access
        create_mock_result(scalar=business),  # get_business
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BUSINESS_VIEW.value],
        mock_db=mock_db,
    ):
        response = client.get(f"/api/v1/businesses/{business.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["id"] == str(business.id)
        assert data["data"]["name"] == "Starlight Cafe"


def test_update_business_profile(client: TestClient) -> None:
    """Update marketing metadata and contact info."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id, name="Old Name")

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=business)

    update_payload = {
        "name": "New Brand Name",
        "short_description": "Updated short description for marketing.",
        "phone": "+12025550199",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BUSINESS_UPDATE.value],
        mock_db=mock_db,
    ):
        response = client.patch(f"/api/v1/businesses/{business.id}", json=update_payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["name"] == "New Brand Name"
        assert data["data"]["slug"] == "new-brand-name"


def test_search_and_filter_businesses(client: TestClient) -> None:
    """Filter businesses by search keyword, category, and active status."""
    user = create_mock_user()
    org = create_mock_organization()
    b1 = create_mock_business(org.id, name="Alpha Logistics")
    b2 = create_mock_business(org.id, name="Beta Retail")

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=2),
        create_mock_result(scalars=[b1, b2]),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BUSINESS_VIEW.value],
        mock_db=mock_db,
    ):
        response = client.get("/api/v1/businesses?search=Logistics&status=ACTIVE")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]) == 2
        assert data["meta"]["total"] == 2


def test_business_activate_deactivate_archive_and_restore(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deactivate, activate, archive (soft-delete), and restore a business with quota re-check."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id, name="Temporary Business")

    allowed_decision = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Business quota available.",
        feature_key="business.count",
        allowance=5,
        consumed=1,
    )
    monkeypatch.setattr(
        "app.modules.business.services.check_entitlement",
        AsyncMock(return_value=allowed_decision),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=business),  # deactivate get_business
        create_mock_result(scalar=business),  # activate get_business
        create_mock_result(scalar=business),  # archive get_business
        create_mock_result(scalar=None),  # archive sync_capacity sub lookup
        create_mock_result(scalar=business),  # restore get_business
        create_mock_result(scalar=org),  # restore org lock
        create_mock_result(scalar=1),  # restore active_count check
        create_mock_result(scalar=None),  # restore sync_capacity sub lookup
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[
            Permission.BUSINESS_DELETE.value,
            Permission.BUSINESS_MANAGE.value,
        ],
        mock_db=mock_db,
    ):
        deactivate_resp = client.post(f"/api/v1/businesses/{business.id}/deactivate")
        assert deactivate_resp.status_code == 200
        assert deactivate_resp.json()["data"]["status"] == "INACTIVE"

        activate_resp = client.post(f"/api/v1/businesses/{business.id}/activate")
        assert activate_resp.status_code == 200
        assert activate_resp.json()["data"]["status"] == "ACTIVE"

        archive_resp = client.post(f"/api/v1/businesses/{business.id}/archive")
        assert archive_resp.status_code == 200
        assert archive_resp.json()["data"]["status"] == "ARCHIVED"

        restore_resp = client.post(f"/api/v1/businesses/{business.id}/restore")
        assert restore_resp.status_code == 200
        assert restore_resp.json()["data"]["status"] == "ACTIVE"


def test_multiple_businesses_per_organization(client: TestClient) -> None:
    """An organization can own multiple distinct businesses."""
    user = create_mock_user()
    org = create_mock_organization()
    b1 = create_mock_business(org.id, name="Retail Brand")
    b2 = create_mock_business(org.id, name="Hospitality Brand")
    b3 = create_mock_business(org.id, name="Consulting Firm")

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=3),
        create_mock_result(scalars=[b1, b2, b3]),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BUSINESS_VIEW.value],
        mock_db=mock_db,
    ):
        response = client.get("/api/v1/businesses")
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 3
        assert {b["name"] for b in data["data"]} == {
            "Retail Brand",
            "Hospitality Brand",
            "Consulting Firm",
        }


def test_taxonomy_categories_and_industries_lifecycle(client: TestClient) -> None:
    """Fetch, create, and deactivate configurable categories and industries."""
    user = create_mock_user()
    org = create_mock_organization()
    cat = create_mock_category(name="Retail")
    ind = create_mock_industry(name="Technology", code="TECH")

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[cat]),
        create_mock_result(scalars=[ind]),
        create_mock_result(scalar=cat),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BUSINESS_VIEW.value, Permission.BUSINESS_MANAGE.value],
        mock_db=mock_db,
    ):
        cat_resp = client.get("/api/v1/businesses/categories")
        assert cat_resp.status_code == 200
        assert cat_resp.json()["data"][0]["name"] == "Retail"

        ind_resp = client.get("/api/v1/businesses/industries")
        assert ind_resp.status_code == 200
        assert ind_resp.json()["data"][0]["code"] == "TECH"

        patch_cat = client.patch(
            f"/api/v1/businesses/categories/{cat.id}",
            json={"is_active": False},
        )
        assert patch_cat.status_code == 200
        assert patch_cat.json()["data"]["is_active"] is False
