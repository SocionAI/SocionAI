"""
Test Suite: Branch Management, Geo Validation, International Addresses, Isolation & Agency Access.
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
    create_mock_location,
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


def test_create_branch_location_success(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Create a new branch with validated coordinates, address, and timezone."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)

    allowed_decision = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Branch quota available.",
        feature_key="branch.count",
        allowance=10,
        consumed=2,
    )
    monkeypatch.setattr(
        "app.modules.business.services.check_entitlement",
        AsyncMock(return_value=allowed_decision),
    )

    mock_db = create_mock_db_session()
    # 1. get_business, 2. org FOR UPDATE lock, 3. active count, 4. sync sub, 5. existing count, 6. unset primaries
    mock_db.execute.side_effect = [
        create_mock_result(scalar=business),
        create_mock_result(scalar=org),
        create_mock_result(scalar=1),
        create_mock_result(scalar=None),
        create_mock_result(scalar=1),
        create_mock_result(scalars=[]),
    ]

    payload = {
        "name": "Westside Hub",
        "code": "BR-WEST-01",
        "branch_type": "RETAIL_BRANCH",
        "country": "US",
        "state": "CA",
        "city": "Los Angeles",
        "postal_code": "90001",
        "address_line1": "1000 Wilshire Blvd",
        "latitude": 34.052235,
        "longitude": -118.243683,
        "timezone": "America/Los_Angeles",
        "is_primary": True,
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BRANCH_CREATE.value],
        mock_db=mock_db,
    ):
        response = client.post(f"/api/v1/businesses/{business.id}/locations", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["name"] == "Westside Hub"
        assert data["data"]["city"] == "Los Angeles"
        assert float(data["data"]["latitude"]) == 34.052235
        assert float(data["data"]["longitude"]) == -118.243683
        assert data["data"]["timezone"] == "America/Los_Angeles"
        assert data["data"]["is_primary"] is True


def test_international_address_formats_and_search(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Supports international address conventions (e.g., UAE/UK without postal code/state) and branch search."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    dubai_branch = create_mock_location(business.id, org.id, name="Dubai Mall Flagship")
    dubai_branch.country = "AE"
    dubai_branch.city = "Dubai"
    dubai_branch.state = None
    dubai_branch.postal_code = None
    dubai_branch.timezone = "Asia/Dubai"

    allowed_decision = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Branch quota available.",
        feature_key="branch.count",
        allowance=10,
        consumed=1,
    )
    monkeypatch.setattr(
        "app.modules.business.services.check_entitlement",
        AsyncMock(return_value=allowed_decision),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=business),
        create_mock_result(scalar=org),
        create_mock_result(scalar=0),
        create_mock_result(scalar=None),
        create_mock_result(scalar=0),
        create_mock_result(scalars=[]),
        # list_locations: 1. get_business, 2. count, 3. scalars
        create_mock_result(scalar=business),
        create_mock_result(scalar=1),
        create_mock_result(scalars=[dubai_branch]),
        # set_primary: 1. get_location, 2. other primaries
        create_mock_result(scalar=dubai_branch),
        create_mock_result(scalars=[]),
    ]

    intl_payload = {
        "name": "Dubai Mall Flagship",
        "country": "AE",
        "city": "Dubai",
        "address_line1": "Financial Center Road, Downtown Dubai",
        "latitude": 25.197197,
        "longitude": 55.279745,
        "timezone": "Asia/Dubai",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[
            Permission.BRANCH_CREATE.value,
            Permission.BRANCH_VIEW.value,
            Permission.BRANCH_MANAGE.value,
        ],
        mock_db=mock_db,
    ):
        res_create = client.post(f"/api/v1/businesses/{business.id}/locations", json=intl_payload)
        assert res_create.status_code == 201
        assert res_create.json()["data"]["country"] == "AE"
        assert res_create.json()["data"]["postal_code"] is None

        res_list = client.get(f"/api/v1/businesses/{business.id}/locations?search=Dubai&country=AE")
        assert res_list.status_code == 200
        assert len(res_list.json()["data"]) == 1

        res_primary = client.post(
            f"/api/v1/businesses/{business.id}/locations/{dubai_branch.id}/set-primary"
        )
        assert res_primary.status_code == 200
        assert res_primary.json()["data"]["is_primary"] is True


def test_invalid_geographic_coordinates_rejected(client: TestClient) -> None:
    """Latitude outside [-90, 90] or Longitude outside [-180, 180] must be rejected with 422."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BRANCH_CREATE.value],
    ):
        bad_lat = {
            "name": "Invalid Branch",
            "country": "US",
            "city": "Nowhere",
            "address_line1": "123 Test St",
            "latitude": 95.0,
            "longitude": 0.0,
            "timezone": "UTC",
        }
        res_lat = client.post(f"/api/v1/businesses/{business.id}/locations", json=bad_lat)
        assert res_lat.status_code == 422

        bad_lon = {
            "name": "Invalid Branch",
            "country": "US",
            "city": "Nowhere",
            "address_line1": "123 Test St",
            "latitude": 0.0,
            "longitude": -195.0,
            "timezone": "UTC",
        }
        res_lon = client.post(f"/api/v1/businesses/{business.id}/locations", json=bad_lon)
        assert res_lon.status_code == 422


def test_invalid_timezone_rejected(client: TestClient) -> None:
    """Unrecognized timezone string must be rejected with 422."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BRANCH_CREATE.value],
    ):
        bad_tz = {
            "name": "Invalid TZ Branch",
            "country": "US",
            "city": "Nowhere",
            "address_line1": "123 Test St",
            "timezone": "Mars/Olympus_Mons",
        }
        res = client.post(f"/api/v1/businesses/{business.id}/locations", json=bad_tz)
        assert res.status_code == 422


def test_branch_level_authorization(client: TestClient) -> None:
    """Branch manager assigned only to Branch 1 can access Branch 1 and is denied access to Branch 2."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    branch_1 = create_mock_location(business.id, org.id, name="Assigned Branch 1")
    branch_2 = create_mock_location(business.id, org.id, name="Unassigned Branch 2")
    assignment = create_mock_member_assignment(
        business.id, user.id, location_id=branch_1.id, role=BusinessRole.BRANCH_MANAGER
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[assignment]),  # authorize Branch 1 -> allowed
        create_mock_result(scalar=branch_1),  # get_location Branch 1
        create_mock_result(scalars=[assignment]),  # authorize Branch 2 -> denied 403
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BRANCH_VIEW.value],
        mock_db=mock_db,
    ):
        ok_resp = client.get(f"/api/v1/businesses/{business.id}/locations/{branch_1.id}")
        assert ok_resp.status_code == 200
        assert ok_resp.json()["data"]["name"] == "Assigned Branch 1"

        denied_resp = client.get(f"/api/v1/businesses/{business.id}/locations/{branch_2.id}")
        assert denied_resp.status_code == 403
        assert denied_resp.json()["error"]["code"] == "FORBIDDEN"


def test_cross_organization_access_prevention(client: TestClient) -> None:
    """Tenant A cannot access Tenant B's businesses or branches."""
    user_a = create_mock_user()
    org_a = create_mock_organization(name="Tenant A")

    org_b = create_mock_organization(name="Tenant B")
    business_b = create_mock_business(org_b.id, name="Secret Tenant B Business")
    branch_b = create_mock_location(business_b.id, org_b.id, name="Secret Branch")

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
        delegated_permissions=[Permission.BUSINESS_VIEW.value, Permission.BRANCH_VIEW.value],
        mock_db=mock_db,
    ):
        res_bus = client.get(f"/api/v1/businesses/{business_b.id}")
        assert res_bus.status_code == 404

        res_loc = client.get(f"/api/v1/businesses/{business_b.id}/locations/{branch_b.id}")
        assert res_loc.status_code == 404


def test_agency_client_business_delegation(client: TestClient) -> None:
    """Authorized agency delegate accesses granted client business and is blocked from restricted ones."""
    agency_employee = create_mock_user()
    client_org = create_mock_organization(name="Client Org")
    allowed_business = create_mock_business(client_org.id, name="Client Brand Allowed")
    restricted_business = create_mock_business(client_org.id, name="Client Brand Restricted")

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=allowed_business)

    with fastapi_dependency_overrides(
        app,
        user=agency_employee,
        org=client_org,
        role="MEMBER",
        delegated_permissions=[Permission.BUSINESS_VIEW.value],
        is_agency_delegate=True,
        restricted_business_ids=[str(allowed_business.id)],
        mock_db=mock_db,
    ):
        ok_res = client.get(f"/api/v1/businesses/{allowed_business.id}")
        assert ok_res.status_code == 200
        assert ok_res.json()["data"]["name"] == "Client Brand Allowed"

        denied_res = client.get(f"/api/v1/businesses/{restricted_business.id}")
        assert denied_res.status_code == 403
        assert denied_res.json()["error"]["code"] == "FORBIDDEN"
