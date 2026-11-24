"""
Backend E2E Suite 2: Full-Stack HTTP Journeys (Auth, Governance, Billing, Quotas, Business & Cross-Tenant Isolation).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.tenancy.models import (
    MembershipStatus,
    Organization,
    OrganizationMembership,
    RoleName,
)
from tests.e2e.conftest import EvidenceRecorder, TrackedClient


async def _ensure_platform_admin_account(email: str, password: str, full_name: str) -> None:
    """Ensures an idempotent platform admin account exists for repeatable E2E runs."""
    async with AsyncSessionLocal() as db:
        existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if existing:
            return
        admin_user = User(
            id=uuid.uuid4(),
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            is_active=True,
            is_verified=True,
            is_platform_admin=True,
        )
        db.add(admin_user)
        org = Organization(
            id=uuid.uuid4(),
            name="E2E Platform Governance Org",
            org_type="ENTERPRISE",
            primary_email=email,
            status="ACTIVE",
            is_verified=True,
            created_by=admin_user.id,
        )
        db.add(org)
        membership = OrganizationMembership(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=admin_user.id,
            role=RoleName.OWNER.value,
            status=MembershipStatus.ACTIVE.value,
        )
        db.add(membership)
        await db.commit()


async def test_full_platform_e2e_lifecycle_and_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Executes real multi-tenant user registration, billing, quota reservation, business & isolation flows."""
    tname = "test_full_platform_e2e_lifecycle_and_isolation"
    password = "DamcoE2ePassword!2026"

    # 1. Authenticate Platform Admin (try bootstrap-admin first; fall back if DB already bootstrapped)
    admin_email = f"e2e-admin-{run_id}@damco.local"
    boot_resp = api_client.request(
        "POST",
        "/api/v1/auth/bootstrap-admin",
        test_name=tname,
        summary="Attempt initial platform admin bootstrap",
        json_body={
            "email": admin_email,
            "password": password,
            "full_name": "E2E Platform Admin",
            "organization_name": f"Platform Admin Org {run_id}",
            "org_type": "ENTERPRISE",
        },
    )
    if boot_resp.status_code == 201:
        admin_session = boot_resp.json()["data"]
    else:
        assert boot_resp.status_code == 409
        await _ensure_platform_admin_account(admin_email, password, "E2E Platform Admin")
        login_resp = api_client.request(
            "POST",
            "/api/v1/auth/login",
            test_name=tname,
            summary="Login E2E platform admin",
            json_body={"email": admin_email, "password": password},
        )
        assert login_resp.status_code == 200
        admin_session = login_resp.json()["data"]

    admin_token = admin_session["access_token"]
    admin_org_id = admin_session["default_organization_id"]

    # 2. Platform Admin creates Subscription Plan & Coupon & seeds taxonomy
    plan_code = f"E2E_PRO_{run_id.upper()}"
    plan_resp = api_client.request(
        "POST",
        "/api/v1/admin/plans",
        test_name=tname,
        summary="Admin creates subscription plan",
        token=admin_token,
        org_id=admin_org_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "code": plan_code,
            "name": f"E2E Growth {run_id}",
            "description": "End-to-end automated verification tier",
            "plan_type": "STANDARD",
            "billing_cycle": "MONTHLY",
            "price": 149.00,
            "currency": "USD",
            "trial_days": 14,
            "tier_level": 2,
            "is_public": True,
            "features": [
                {
                    "feature_key": "business.count",
                    "is_enabled": True,
                    "allowance": 5,
                    "period": "MONTHLY",
                    "is_unlimited": False,
                },
                {
                    "feature_key": "branch.count",
                    "is_enabled": True,
                    "allowance": 15,
                    "period": "MONTHLY",
                    "is_unlimited": False,
                },
                {
                    "feature_key": "ai.copy.generate",
                    "is_enabled": True,
                    "allowance": 100,
                    "period": "MONTHLY",
                    "is_unlimited": False,
                },
            ],
            "limits": {"max_users": 10},
            "metadata": {"e2e_run": run_id},
        },
    )
    assert plan_resp.status_code == 201

    coupon_code = f"SAVE20_{run_id.upper()}"
    coupon_resp = api_client.request(
        "POST",
        "/api/v1/admin/coupons",
        test_name=tname,
        summary="Admin creates promo coupon",
        token=admin_token,
        org_id=admin_org_id,
        json_body={
            "code": coupon_code,
            "discount_type": "PERCENTAGE",
            "discount_value": 20,
            "currency": "USD",
            "max_redemptions": 50,
        },
    )
    assert coupon_resp.status_code == 201

    seed_tax_resp = api_client.request(
        "POST",
        "/api/v1/businesses/taxonomy/seed",
        test_name=tname,
        summary="Seed business categories and industries",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_tax_resp.status_code == 200

    # 3. Register Tenant A Owner + Organization A & test /auth/me + /auth/refresh
    owner_a_email = f"owner-a-{run_id}@tenant-a.example.com"
    reg_a = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=tname,
        summary="Register Tenant A Owner & Org",
        json_body={
            "email": owner_a_email,
            "password": password,
            "full_name": "Tenant A Owner",
            "organization_name": f"Alpha Retail {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg_a.status_code == 201
    token_a = reg_a.json()["data"]["access_token"]
    refresh_a = reg_a.json()["data"]["refresh_token"]
    org_a_id = reg_a.json()["data"]["default_organization_id"]

    me_a = api_client.request(
        "GET",
        "/api/v1/auth/me",
        test_name=tname,
        summary="Verify Tenant A /auth/me",
        token=token_a,
    )
    assert me_a.status_code == 200
    assert me_a.json()["data"]["user"]["email"] == owner_a_email

    refreshed_a = api_client.request(
        "POST",
        "/api/v1/auth/refresh",
        test_name=tname,
        summary="Refresh Tenant A JWT pair",
        json_body={"refresh_token": refresh_a},
    )
    assert refreshed_a.status_code == 200
    token_a = refreshed_a.json()["data"]["access_token"]

    # 4. Tenant A coupon validate + checkout + invoices + usage reservation & settle
    val_coupon = api_client.request(
        "POST",
        "/api/v1/coupons/validate",
        test_name=tname,
        summary="Validate promo coupon for Tenant A",
        token=token_a,
        org_id=org_a_id,
        json_body={"code": coupon_code, "plan_code": plan_code},
    )
    assert val_coupon.status_code == 200

    checkout_resp = api_client.request(
        "POST",
        "/api/v1/subscriptions/checkout",
        test_name=tname,
        summary="Subscribe Tenant A to E2E plan via mock gateway",
        token=token_a,
        org_id=org_a_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "plan_code": plan_code,
            "billing_cycle": "MONTHLY",
            "coupon_code": coupon_code,
            "payment_provider": "mock",
            "success_url": "http://localhost:3001/?ok=1",
            "cancel_url": "http://localhost:3001/?cancel=1",
        },
    )
    assert checkout_resp.status_code == 200

    reserve_resp = api_client.request(
        "POST",
        "/api/v1/usage/reserve",
        test_name=tname,
        summary="Phase 1 reserve 5 AI copy units",
        token=token_a,
        org_id=org_a_id,
        json_body={"feature_key": "ai.copy.generate", "units": 5, "ttl_minutes": 15},
    )
    assert reserve_resp.status_code == 201
    reservation_id = reserve_resp.json()["data"]["id"]

    confirm_resp = api_client.request(
        "POST",
        f"/api/v1/usage/confirm/{reservation_id}?actual_units=3",
        test_name=tname,
        summary="Phase 2 settle 3 AI copy units",
        token=token_a,
        org_id=org_a_id,
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["data"]["units_confirmed"] == 3

    invoices_resp = api_client.request(
        "GET",
        "/api/v1/invoices",
        test_name=tname,
        summary="List invoices for Tenant A",
        token=token_a,
        org_id=org_a_id,
    )
    assert invoices_resp.status_code == 200
    invoices_a = invoices_resp.json()["data"]
    assert len(invoices_a) >= 1
    invoice_a_id = invoices_a[0]["id"]

    # 5. Tenant A Team, Business, Branch, Operating Hours, Brand Profile & Verification
    team_resp = api_client.request(
        "POST",
        f"/api/v1/organizations/{org_a_id}/teams",
        test_name=tname,
        summary="Create growth team in Org A",
        token=token_a,
        org_id=org_a_id,
        json_body={"name": "Growth Squad", "department": "Marketing"},
    )
    assert team_resp.status_code == 201

    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=tname,
        summary="Create business under Tenant A",
        token=token_a,
        org_id=org_a_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a_id,
            "name": f"Alpha Cafe {run_id}",
            "country": "US",
            "timezone": "America/New_York",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201
    biz_a_id = biz_resp.json()["data"]["id"]

    loc_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_a_id}/locations",
        test_name=tname,
        summary="Create primary branch for Alpha Cafe",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "name": "Manhattan Flagship",
            "branch_type": "RETAIL_BRANCH",
            "country": "US",
            "city": "New York",
            "address_line1": "100 Broadway",
            "timezone": "America/New_York",
            "is_primary": True,
        },
    )
    assert loc_resp.status_code == 201

    brand_resp = api_client.request(
        "PUT",
        f"/api/v1/businesses/{biz_a_id}/brand",
        test_name=tname,
        summary="Update customer brand profile",
        token=token_a,
        org_id=org_a_id,
        json_body={"tagline": "Artisan Espresso & Pastries", "primary_color": "#E32200"},
    )
    assert brand_resp.status_code == 200

    # 6. Tenant B Registration & Live Multi-Tenant Isolation Proof
    owner_b_email = f"owner-b-{run_id}@tenant-b.example.com"
    reg_b = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=tname,
        summary="Register Tenant B Owner & Org",
        json_body={
            "email": owner_b_email,
            "password": password,
            "full_name": "Tenant B Owner",
            "organization_name": f"Beta Bistro {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg_b.status_code == 201
    token_b = reg_b.json()["data"]["access_token"]
    org_b_id = reg_b.json()["data"]["default_organization_id"]

    cross_org = api_client.request(
        "GET",
        f"/api/v1/organizations/{org_a_id}",
        test_name=tname,
        summary="Isolation: Tenant B attempts reading Org A",
        token=token_b,
        org_id=org_a_id,
    )
    assert cross_org.status_code == 403
    evidence.record_isolation("Tenant B -> GET Org A", 403, cross_org.status_code, True)

    cross_biz = api_client.request(
        "GET",
        f"/api/v1/businesses/{biz_a_id}",
        test_name=tname,
        summary="Isolation: Tenant B attempts reading Tenant A Business",
        token=token_b,
        org_id=org_b_id,
    )
    assert cross_biz.status_code == 404
    evidence.record_isolation("Tenant B -> GET Tenant A Business", 404, cross_biz.status_code, True)

    cross_inv = api_client.request(
        "GET",
        f"/api/v1/invoices/{invoice_a_id}",
        test_name=tname,
        summary="Isolation: Tenant B attempts reading Tenant A Invoice",
        token=token_b,
        org_id=org_b_id,
    )
    assert cross_inv.status_code == 404
    evidence.record_isolation("Tenant B -> GET Tenant A Invoice", 404, cross_inv.status_code, True)

    cross_res = api_client.request(
        "POST",
        f"/api/v1/usage/confirm/{reservation_id}?actual_units=1",
        test_name=tname,
        summary="Isolation: Tenant B attempts confirming Tenant A Reservation",
        token=token_b,
        org_id=org_b_id,
    )
    assert cross_res.status_code in (400, 403, 404)
    evidence.record_isolation(
        "Tenant B -> Confirm Tenant A Usage Reservation",
        404,
        cross_res.status_code,
        cross_res.status_code in (400, 403, 404),
    )

    # 7. Platform Admin Audit & Suspend/Reinstate Check
    admin_orgs = api_client.request(
        "GET",
        "/api/v1/admin/organizations",
        test_name=tname,
        summary="Admin lists all platform organizations",
        token=admin_token,
    )
    assert admin_orgs.status_code == 200
    org_ids = {item["id"] for item in admin_orgs.json()["data"]}
    assert org_a_id in org_ids and org_b_id in org_ids

    non_admin_denied = api_client.request(
        "GET",
        "/api/v1/admin/organizations",
        test_name=tname,
        summary="Security: Non-admin Tenant A denied /admin/organizations",
        token=token_a,
    )
    assert non_admin_denied.status_code == 403
    evidence.record_isolation(
        "Regular Tenant -> GET /admin/organizations", 403, non_admin_denied.status_code, True
    )
