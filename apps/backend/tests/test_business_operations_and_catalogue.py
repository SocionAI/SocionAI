"""
Test Suite: Operating Hours, Timezones, Holiday Closures, Catalogue, Brand & Integrations.
"""

from datetime import date, datetime, time, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from app.modules.business.models import (
    BranchProductOverride,
    BusinessRole,
    CatalogueItemType,
)
from app.modules.business.services import get_location_operating_status
from tests.business_helpers import (
    create_mock_brand_asset,
    create_mock_brand_profile,
    create_mock_business,
    create_mock_location,
    create_mock_member_assignment,
    create_mock_operating_hours,
    create_mock_product,
    create_mock_special_hours,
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


def test_set_and_get_weekly_operating_hours(client: TestClient) -> None:
    """Configure weekly schedules supporting split shifts, 24h days, and closed days."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    branch = create_mock_location(business.id, org.id)

    mock_db = create_mock_db_session()
    h1 = create_mock_operating_hours(
        branch.id, day_of_week=0, open_time=time(9, 0), close_time=time(13, 0)
    )
    h2 = create_mock_operating_hours(
        branch.id, day_of_week=0, open_time=time(16, 0), close_time=time(22, 0)
    )
    h3 = create_mock_operating_hours(branch.id, day_of_week=6, is_closed=True)

    mock_db.execute.side_effect = [
        create_mock_result(scalar=branch),  # PUT get_location
        create_mock_result(),  # delete old hours
        create_mock_result(scalar=branch),  # GET get_location
        create_mock_result(scalars=[h1, h2, h3]),  # GET hours list
    ]

    payload = {
        "periods": [
            {
                "day_of_week": 0,
                "period_index": 0,
                "open_time": "09:00:00",
                "close_time": "13:00:00",
            },
            {
                "day_of_week": 0,
                "period_index": 1,
                "open_time": "16:00:00",
                "close_time": "22:00:00",
            },
            {"day_of_week": 6, "period_index": 0, "is_closed": True},
        ]
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BRANCH_MANAGE.value, Permission.BRANCH_VIEW.value],
        mock_db=mock_db,
    ):
        put_resp = client.put(
            f"/api/v1/businesses/{business.id}/locations/{branch.id}/hours", json=payload
        )
        assert put_resp.status_code == 200
        assert len(put_resp.json()["data"]) == 3

        get_resp = client.get(f"/api/v1/businesses/{business.id}/locations/{branch.id}/hours")
        assert get_resp.status_code == 200
        data = get_resp.json()["data"]
        assert len(data) == 3
        assert data[2]["is_closed"] is True


def test_operating_hours_validation_rejects_contradictions(client: TestClient) -> None:
    """Rejects periods marked simultaneously closed and 24h, or open without start/end times."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    branch = create_mock_location(business.id, org.id)

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BRANCH_MANAGE.value],
    ):
        res_both = client.put(
            f"/api/v1/businesses/{business.id}/locations/{branch.id}/hours",
            json={"periods": [{"day_of_week": 0, "is_closed": True, "is_24_hours": True}]},
        )
        assert res_both.status_code == 422

        res_missing_times = client.put(
            f"/api/v1/businesses/{business.id}/locations/{branch.id}/hours",
            json={"periods": [{"day_of_week": 0, "is_closed": False, "is_24_hours": False}]},
        )
        assert res_missing_times.status_code == 422


def test_special_hours_and_holiday_closures(client: TestClient) -> None:
    """Add holiday closures and query special hours."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    branch = create_mock_location(business.id, org.id)
    special = create_mock_special_hours(
        branch.id, specific_date=date(2026, 12, 25), holiday_name="Christmas Day"
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=branch),
        create_mock_result(scalar=None),
        create_mock_result(scalar=branch),
        create_mock_result(scalars=[special]),
    ]

    payload = {
        "specific_date": "2026-12-25",
        "holiday_name": "Christmas Day",
        "is_closed": True,
        "notes": "Public Holiday",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="ADMIN",
        delegated_permissions=[Permission.BRANCH_MANAGE.value, Permission.BRANCH_VIEW.value],
        mock_db=mock_db,
    ):
        post_resp = client.post(
            f"/api/v1/businesses/{business.id}/locations/{branch.id}/special-hours", json=payload
        )
        assert post_resp.status_code == 200
        assert post_resp.json()["data"]["holiday_name"] == "Christmas Day"

        list_resp = client.get(
            f"/api/v1/businesses/{business.id}/locations/{branch.id}/special-hours"
        )
        assert list_resp.status_code == 200
        assert len(list_resp.json()["data"]) == 1


@pytest.mark.asyncio
async def test_timezone_aware_operating_status_evaluation() -> None:
    """Evaluates local timezone open/closed status and special holiday closure overrides."""
    org = create_mock_organization()
    business = create_mock_business(org.id)
    tokyo_branch = create_mock_location(business.id, org.id, name="Tokyo Branch")
    tokyo_branch.timezone = "Asia/Tokyo"  # UTC+9

    # 2026-11-25 01:00 UTC == 2026-11-25 10:00 JST (Wednesday, weekday=2)
    ref_utc = datetime(2026, 11, 25, 1, 0, tzinfo=timezone.utc)
    regular_wednesday = create_mock_operating_hours(
        tokyo_branch.id, day_of_week=2, open_time=time(9, 0), close_time=time(18, 0)
    )
    holiday_override = create_mock_special_hours(
        tokyo_branch.id,
        specific_date=date(2026, 11, 25),
        holiday_name="Company Day",
        is_closed=True,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # Call 1 (No special hours -> uses weekly schedule, 10:00 JST is within 09:00-18:00)
        create_mock_result(scalar=tokyo_branch),
        create_mock_result(scalar=None),
        create_mock_result(scalars=[regular_wednesday]),
        # Call 2 (Holiday override active -> closed despite regular hours)
        create_mock_result(scalar=tokyo_branch),
        create_mock_result(scalar=holiday_override),
    ]

    status_open = await get_location_operating_status(
        mock_db, tokyo_branch.id, business_id=business.id, at_utc=ref_utc
    )
    assert status_open.timezone == "Asia/Tokyo"
    assert status_open.is_open_now is True
    assert status_open.source == "WEEKLY_SCHEDULE"

    status_holiday = await get_location_operating_status(
        mock_db, tokyo_branch.id, business_id=business.id, at_utc=ref_utc
    )
    assert status_holiday.is_open_now is False
    assert status_holiday.source == "SPECIAL_HOURS"
    assert status_holiday.holiday_name == "Company Day"


def test_products_services_and_branch_overrides(client: TestClient) -> None:
    """Create products/services and resolve branch-level price and availability overrides."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    branch = create_mock_location(business.id, org.id)
    product = create_mock_product(business.id, name="Artisan Roast Coffee", price=Decimal("6.50"))
    service_item = create_mock_product(
        business.id,
        name="Barista Training",
        price=Decimal("120.00"),
        item_type=CatalogueItemType.SERVICE,
    )
    assignment = create_mock_member_assignment(
        business.id, user.id, location_id=None, role=BusinessRole.MARKETING_MANAGER
    )
    override = BranchProductOverride(
        location_id=branch.id,
        product_id=product.id,
        price_override=Decimal("7.25"),
        is_available_override=True,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[assignment]),  # authorize POST /products
        create_mock_result(scalar=business),  # create_product get_business
        create_mock_result(scalars=[assignment]),  # authorize GET /services
        create_mock_result(scalar=business),  # list_products get_business
        create_mock_result(scalar=1),  # count
        create_mock_result(scalars=[service_item]),  # list
        create_mock_result(scalars=[assignment]),  # authorize GET /locations/{id}/products
        create_mock_result(scalar=branch),  # get_location
        create_mock_result(scalars=[product]),  # active products
        create_mock_result(scalars=[override]),  # overrides
    ]

    payload = {
        "item_type": "PRODUCT",
        "name": "Artisan Roast Coffee",
        "sku_code": "COF-001",
        "description": "Handcrafted single-origin coffee",
        "price": 6.50,
        "currency": "USD",
        "availability_status": "AVAILABLE",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.CATALOGUE_MANAGE.value, Permission.CATALOGUE_VIEW.value],
        mock_db=mock_db,
    ):
        post_resp = client.post(f"/api/v1/businesses/{business.id}/products", json=payload)
        assert post_resp.status_code == 201
        assert post_resp.json()["data"]["name"] == "Artisan Roast Coffee"

        svc_resp = client.get(f"/api/v1/businesses/{business.id}/services")
        assert svc_resp.status_code == 200
        assert svc_resp.json()["data"][0]["item_type"] == "SERVICE"

        branch_cat_resp = client.get(
            f"/api/v1/businesses/{business.id}/locations/{branch.id}/products"
        )
        assert branch_cat_resp.status_code == 200
        resolved_item = branch_cat_resp.json()["data"][0]
        assert resolved_item["base_price"] == "6.50"
        assert resolved_item["effective_price"] == "7.25"
        assert resolved_item["is_overridden"] is True


def test_brand_profile_and_assets_isolation_from_damco(client: TestClient) -> None:
    """Customer brand profiles and assets maintain independent identity from DAMCO branding."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id, name="Customer Brand")
    profile = create_mock_brand_profile(
        business.id, primary_color="#00BCD4", tagline="Customer Tagline"
    )
    asset = create_mock_brand_asset(business.id, asset_name="Storefront Light Logo")
    assignment = create_mock_member_assignment(
        business.id, user.id, location_id=None, role=BusinessRole.MARKETING_MANAGER
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[assignment]),  # authorize GET brand
        create_mock_result(scalar=business),
        create_mock_result(scalar=profile),
        create_mock_result(scalars=[assignment]),  # authorize PUT brand
        create_mock_result(scalar=business),
        create_mock_result(scalar=profile),
        create_mock_result(scalars=[assignment]),  # authorize POST brand asset
        create_mock_result(scalar=business),
        create_mock_result(scalars=[assignment]),  # authorize GET brand assets
        create_mock_result(scalar=business),
        create_mock_result(scalars=[asset]),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.BRAND_VIEW.value, Permission.BRAND_MANAGE.value],
        mock_db=mock_db,
    ):
        get_resp = client.get(f"/api/v1/businesses/{business.id}/brand")
        assert get_resp.status_code == 200
        data = get_resp.json()["data"]
        assert data["primary_color"] == "#00BCD4"
        assert "DAMCO" not in data["tagline"]

        put_resp = client.put(
            f"/api/v1/businesses/{business.id}/brand",
            json={"primary_color": "#4CAF50", "tagline": "Eco-friendly Solutions"},
        )
        assert put_resp.status_code == 200
        assert put_resp.json()["data"]["primary_color"] == "#4CAF50"

        asset_resp = client.post(
            f"/api/v1/businesses/{business.id}/brand/assets",
            json={
                "asset_type": "LOGO",
                "asset_name": "Storefront Light Logo",
                "asset_url": "https://cdn.example.com/light-logo.png",
                "file_format": "image/png",
                "file_size_bytes": 42000,
            },
        )
        assert asset_resp.status_code == 201

        list_assets = client.get(f"/api/v1/businesses/{business.id}/brand/assets")
        assert list_assets.status_code == 200
        assert len(list_assets.json()["data"]) == 1


def test_integration_placeholders_reject_plaintext_secrets(client: TestClient) -> None:
    """External platform metadata accepts readiness metadata and strictly rejects token secrets."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=business),  # PUT upsert get_business
        create_mock_result(scalar=None),  # PUT existing check
        create_mock_result(scalar=business),  # GET list get_business
        create_mock_result(scalars=[]),  # GET placeholders
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BUSINESS_MANAGE.value, Permission.BUSINESS_VIEW.value],
        mock_db=mock_db,
    ):
        # Attempt to smuggle plaintext access_token -> 422
        bad_resp = client.put(
            f"/api/v1/businesses/{business.id}/integrations",
            json={
                "platform": "GOOGLE_BUSINESS_PROFILE",
                "account_identifier": "locations/12345",
                "config_metadata": {"access_token": "ya29.plaintext_secret"},
            },
        )
        assert bad_resp.status_code == 422

        ok_resp = client.put(
            f"/api/v1/businesses/{business.id}/integrations",
            json={
                "platform": "GOOGLE_BUSINESS_PROFILE",
                "account_identifier": "locations/12345",
                "connection_status": "DISCONNECTED",
                "config_metadata": {"sync_enabled": True},
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["data"]["platform"] == "GOOGLE_BUSINESS_PROFILE"

        list_resp = client.get(f"/api/v1/businesses/{business.id}/integrations")
        assert list_resp.status_code == 200


def test_integration_listing_applies_branch_scope(client: TestClient) -> None:
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    branch = create_mock_location(business.id, org.id)
    assignment = create_mock_member_assignment(
        business.id, user.id, location_id=branch.id, role=BusinessRole.BRANCH_MANAGER
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[assignment]),
        create_mock_result(scalar=business),
        create_mock_result(scalars=[]),
    ]

    with fastapi_dependency_overrides(app, user=user, org=org, role="MEMBER", mock_db=mock_db):
        response = client.get(f"/api/v1/businesses/{business.id}/integrations")

    assert response.status_code == 200
    statement = mock_db.execute.await_args_list[-1].args[0].compile()
    assert "location_id IN" in str(statement)
    assert [branch.id] in statement.params.values()
