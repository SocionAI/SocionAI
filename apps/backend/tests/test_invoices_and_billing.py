"""
Test Suite: Sequential Invoices, Financial Decimal Arithmetic, Taxes & Coupons.
"""

import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from app.modules.billing import services
from app.modules.billing.models import CouponDiscountType
from tests.billing_helpers import (
    create_mock_billing_profile,
    create_mock_coupon,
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


def test_get_and_update_billing_profile(client: TestClient) -> None:
    """Tenant can inspect and update billing legal name, tax id, and primary address."""
    user = create_mock_user()
    org = create_mock_organization()
    profile = create_mock_billing_profile(org.id)

    mock_db = create_mock_db_session()
    # 1st: get_billing_profile
    # 2nd: update_billing_profile
    mock_db.execute.side_effect = [
        create_mock_result(scalar=profile),
        create_mock_result(scalar=profile),
    ]

    update_payload = {
        "legal_name": "SocionAI Global Enterprise LLC",
        "billing_email": "finance@socionai.com",
        "tax_id": "US-EIN-987654321",
        "currency": "USD",
        "address": {
            "address_line1": "500 Howard Street",
            "city": "San Francisco",
            "state_or_province": "CA",
            "postal_code": "94105",
            "country": "US",
        },
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value, Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        res_get = client.get("/api/v1/billing/profile")
        res_patch = client.patch("/api/v1/billing/profile", json=update_payload)

    assert res_get.status_code == 200
    assert res_patch.status_code == 200
    assert profile.legal_name == "SocionAI Global Enterprise LLC"
    assert profile.billing_email == "finance@socionai.com"
    assert mock_db.commit.called


@pytest.mark.asyncio
async def test_invoice_number_generation_preserves_full_uuid_identity() -> None:
    """Invoice identifiers fit the existing field and need no tenant-visible counter."""
    mock_db = create_mock_db_session()
    inv_num = await services.generate_invoice_number(mock_db)
    prefix, year, identifier = inv_num.split("-")
    assert prefix == "INV"
    assert len(year) == 4 and year.isdecimal()
    assert len(inv_num) == 41
    parsed = uuid.UUID(hex=identifier)
    assert parsed.version == 4
    assert parsed.hex == identifier
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_exact_decimal_financial_and_tax_calculations() -> None:
    """Verifies exact decimal arithmetic without floating point imprecision."""
    mock_db = create_mock_db_session()
    org_id = uuid.uuid4()
    profile_id = uuid.uuid4()

    # Mock count for invoice number
    mock_db.execute.side_effect = [
        create_mock_result(scalar=0),
        create_mock_result(scalar=None),  # re-query loaded invoice
    ]

    line_items = [
        {"description": "Professional Plan", "quantity": 1, "unit_price": "99.99"},
        {"description": "Extra AI Tokens Pack", "quantity": 2, "unit_price": "25.50"},
    ]
    # Subtotal: 99.99 + 51.00 = 150.99
    # Discount: 20.00 -> Taxable: 130.99
    # Tax Rate: 8.25% -> 130.99 * 0.0825 = 10.806675 -> 10.81 (ROUND_HALF_UP)
    # Total: 130.99 + 10.81 = 141.80

    inv = await services.generate_invoice(
        db=mock_db,
        organization_id=org_id,
        billing_profile_id=profile_id,
        line_items_data=line_items,
        discount_amount=Decimal("20.00"),
        tax_rate_percent=Decimal("8.25"),
        currency="USD",
    )

    assert inv.subtotal_amount == Decimal("150.99")
    assert inv.discount_amount == Decimal("20.00")
    assert inv.tax_amount == Decimal("10.81")
    assert inv.total_amount == Decimal("141.80")


def test_coupon_validation_and_discount_rules(client: TestClient) -> None:
    """Validating a valid percentage coupon returns coupon details and eligibility."""
    user = create_mock_user()
    org = create_mock_organization()
    coupon = create_mock_coupon(
        code="SAVE25",
        discount_type=CouponDiscountType.PERCENTAGE.value,
        discount_value=Decimal("25.00"),
        eligible_plan_ids=["PRO_MONTHLY", "GROWTH_MONTHLY"],
    )

    mock_db = create_mock_db_session()
    # 1. Coupon lookup
    # 2. Previous redemption check (None -> not redeemed yet)
    mock_db.execute.side_effect = [
        create_mock_result(scalar=coupon),
        create_mock_result(scalar=None),
    ]

    validate_payload = {
        "code": "SAVE25",
        "plan_code": "PRO_MONTHLY",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/coupons/validate", json=validate_payload)

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["code"] == "SAVE25"
    assert body["data"]["discount_value"] == "25.00"


def test_list_and_get_invoices(client: TestClient) -> None:
    """Authorized tenant member can list and retrieve invoices."""
    user = create_mock_user()
    org = create_mock_organization()
    profile = create_mock_billing_profile(org.id)
    inv = create_mock_invoice(org.id, profile.id, invoice_number="INV-2026-000100")

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[inv]),
        create_mock_result(scalar=inv),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res_list = client.get("/api/v1/invoices")
        res_get = client.get(f"/api/v1/invoices/{inv.id}")

    assert res_list.status_code == 200
    assert len(res_list.json()["data"]) == 1
    assert res_get.status_code == 200
    assert res_get.json()["data"]["invoice_number"] == "INV-2026-000100"
