"""
Backend E2E Suite 2: Full-Stack HTTP Journeys Across All Backend Modules
(Identity, Tenancy, Invitations, Teams, Agencies, Billing, Usage Reservations,
Business Hierarchy, Operating Hours, Catalogue, Brand, Verification & RLS Isolation).
"""

from __future__ import annotations

import os
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.tenancy.models import (
    MemberRole,
    MembershipStatus,
    Organization,
    OrganizationMembership,
)
from tests.e2e.conftest import EvidenceRecorder, TrackedClient


async def _ensure_platform_admin_account(email: str, password: str, full_name: str) -> None:
    """Ensures an idempotent platform admin account exists for repeatable E2E runs."""
    e2e_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=e2e_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    try:
        async with session_factory() as db:
            existing = (
                await db.execute(select(User).where(User.email == email))
            ).scalar_one_or_none()
            if existing:
                existing.is_active = True
                existing.is_verified = True
                existing.is_platform_admin = True
                existing.platform_role = "SUPER_ADMIN"
                existing.password_hash = hash_password(password)
                mem = (
                    await db.execute(
                        select(OrganizationMembership).where(
                            OrganizationMembership.user_id == existing.id,
                            OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                        )
                    )
                ).scalar_one_or_none()
                if not mem:
                    org = Organization(
                        id=uuid.uuid4(),
                        name="E2E Platform Governance Org",
                        org_type="ENTERPRISE",
                        primary_email=email,
                        status="ACTIVE",
                        is_verified=True,
                        created_by=existing.id,
                    )
                    db.add(org)
                    await db.flush()
                    db.add(
                        OrganizationMembership(
                            id=uuid.uuid4(),
                            organization_id=org.id,
                            user_id=existing.id,
                            role=MemberRole.OWNER.value,
                            status=MembershipStatus.ACTIVE.value,
                        )
                    )
                await db.commit()
                return

            admin_user = User(
                id=uuid.uuid4(),
                email=email,
                password_hash=hash_password(password),
                full_name=full_name,
                is_active=True,
                is_verified=True,
                is_platform_admin=True,
                platform_role="SUPER_ADMIN",
            )
            db.add(admin_user)
            await db.flush()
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
            await db.flush()
            membership = OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=org.id,
                user_id=admin_user.id,
                role=MemberRole.OWNER.value,
                status=MembershipStatus.ACTIVE.value,
            )
            db.add(membership)
            await db.commit()
    finally:
        await e2e_engine.dispose()


async def test_full_platform_e2e_lifecycle_and_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Exercises all backend modules end-to-end against live Postgres, Redis & FastAPI."""
    tname = "test_full_platform_e2e_lifecycle_and_isolation"
    password = "SocionAIE2ePassword!2026"

    # 1. Authenticate Platform Admin (bootstrap or fallback login)
    admin_email = f"e2e-admin-{run_id}@socionai.example.com"
    boot_resp = api_client.request(
        "POST",
        "/api/v1/auth/bootstrap-admin",
        test_name=tname,
        summary="Attempt initial platform admin bootstrap",
        extra_headers={"X-Bootstrap-Token": os.environ.get("BOOTSTRAP_ADMIN_TOKEN", "")},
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

    # 2. Platform Admin creates Feature Catalogue, Subscription Plan & Coupon + seeds Taxonomy & Providers
    for feature_key, feature_name, feature_category, default_unit in (
        (
            "integration.connections.max",
            "External Platform Connections",
            "INTEGRATIONS",
            "connections",
        ),
        (
            "integration.business_profiles.max",
            "Connected Business Profiles",
            "INTEGRATIONS",
            "profiles",
        ),
        (
            "integration.social_accounts.max",
            "Connected Social Accounts",
            "INTEGRATIONS",
            "accounts",
        ),
    ):
        api_client.request(
            "POST",
            "/api/v1/admin/feature-catalogue",
            test_name=tname,
            summary=f"Ensure integration feature {feature_key} exists in catalogue",
            token=admin_token,
            org_id=admin_org_id,
            json_body={
                "feature_key": feature_key,
                "name": feature_name,
                "description": feature_name,
                "category": feature_category,
                "default_unit": default_unit,
            },
        )

    seed_int_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=tname,
        summary="Platform Admin seeds 10 external integration providers",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_int_resp.status_code == 200
    assert seed_int_resp.json()["data"]["seeded_count"] == 12

    feat_key = f"e2e.ai.copy.{run_id}"
    feat_resp = api_client.request(
        "POST",
        "/api/v1/admin/feature-catalogue",
        test_name=tname,
        summary="Admin registers metered AI feature in catalogue",
        token=admin_token,
        org_id=admin_org_id,
        json_body={
            "feature_key": feat_key,
            "name": "E2E AI Copy Generation",
            "description": "Automated copy generation credit",
            "category": "AI",
            "default_unit": "generations",
        },
    )
    assert feat_resp.status_code == 201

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
                {
                    "feature_key": "integration.connections.max",
                    "is_enabled": True,
                    "allowance": 10,
                    "period": "MONTHLY",
                    "is_unlimited": False,
                },
                {
                    "feature_key": "integration.business_profiles.max",
                    "is_enabled": True,
                    "allowance": 5,
                    "period": "MONTHLY",
                    "is_unlimited": False,
                },
                {
                    "feature_key": "integration.social_accounts.max",
                    "is_enabled": True,
                    "allowance": 10,
                    "period": "MONTHLY",
                    "is_unlimited": False,
                },
            ],
            "limits": {"max_users": 10},
            "metadata": {"e2e_run": run_id},
        },
    )
    assert plan_resp.status_code == 201
    plan_id = plan_resp.json()["data"]["id"]

    plan_patch = api_client.request(
        "PATCH",
        f"/api/v1/admin/plans/{plan_id}",
        test_name=tname,
        summary="Admin updates subscription plan description",
        token=admin_token,
        org_id=admin_org_id,
        json_body={"description": f"Verified E2E Plan ({run_id})"},
    )
    assert plan_patch.status_code == 200

    public_plans = api_client.request(
        "GET",
        "/api/v1/plans",
        test_name=tname,
        summary="List public commercial subscription plans",
    )
    assert public_plans.status_code == 200
    assert all(p["code"] != plan_code for p in public_plans.json()["data"])
    admin_plans = api_client.request(
        "GET",
        "/api/v1/admin/plans",
        test_name=tname,
        summary="Verify test plans remain available to administrators",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert admin_plans.status_code == 200
    assert any(p["code"] == plan_code for p in admin_plans.json()["data"])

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

    cats_resp = api_client.request(
        "GET",
        "/api/v1/businesses/categories",
        test_name=tname,
        summary="Verify seeded business categories",
    )
    assert cats_resp.status_code == 200
    assert len(cats_resp.json()["data"]) >= 1

    # 3. Register Tenant A Owner + verify /auth/me + /auth/refresh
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

    # 4. Tenant A Subscription, Coupon, Quota Reserve/Confirm/Release, Billing Profile & Invoices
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

    ent_check = api_client.request(
        "GET",
        "/api/v1/entitlements/check/business.count",
        test_name=tname,
        summary="Verify Tenant A business.count entitlement",
        token=token_a,
        org_id=org_a_id,
    )
    assert ent_check.status_code == 200
    assert ent_check.json()["data"]["is_allowed"] is True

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

    reserve_rel_resp = api_client.request(
        "POST",
        "/api/v1/usage/reserve",
        test_name=tname,
        summary="Reserve 4 AI units for zero-penalty release test",
        token=token_a,
        org_id=org_a_id,
        json_body={"feature_key": "ai.copy.generate", "units": 4, "ttl_minutes": 15},
    )
    assert reserve_rel_resp.status_code == 201
    rel_res_id = reserve_rel_resp.json()["data"]["id"]

    release_resp = api_client.request(
        "POST",
        f"/api/v1/usage/release/{rel_res_id}",
        test_name=tname,
        summary="Phase 4 release unused reservation",
        token=token_a,
        org_id=org_a_id,
    )
    assert release_resp.status_code == 200

    usage_summary = api_client.request(
        "GET",
        "/api/v1/usage/summary",
        test_name=tname,
        summary="Verify Tenant A FinOps usage ledger summary",
        token=token_a,
        org_id=org_a_id,
    )
    assert usage_summary.status_code == 200

    billing_prof_patch = api_client.request(
        "PATCH",
        "/api/v1/billing/profile",
        test_name=tname,
        summary="Update Tenant A billing profile",
        token=token_a,
        org_id=org_a_id,
        json_body={"legal_name": "Alpha Retail Group LLC", "billing_email": owner_a_email},
    )
    assert billing_prof_patch.status_code == 200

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

    # 5. Invitations, Memberships & Teams in Tenant A
    teammate_email = f"member-c-{run_id}@tenant-a.example.com"
    reg_c = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=tname,
        summary="Register Teammate User C before org invitation",
        json_body={
            "email": teammate_email,
            "password": password,
            "full_name": "Tenant A Member C",
            "organization_name": f"Personal Sandbox {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg_c.status_code == 201
    token_c = reg_c.json()["data"]["access_token"]
    user_c_id = reg_c.json()["data"]["user"]["id"]

    invite_resp = api_client.request(
        "POST",
        f"/api/v1/organizations/{org_a_id}/invitations",
        test_name=tname,
        summary="Tenant A invites User C as COLLABORATOR",
        token=token_a,
        org_id=org_a_id,
        json_body={"email": teammate_email, "role": "COLLABORATOR", "expires_in_days": 7},
    )
    assert invite_resp.status_code == 201
    invite_token = invite_resp.json()["data"]["invitation_token"]

    my_invites = api_client.request(
        "GET",
        "/api/v1/invitations/me",
        test_name=tname,
        summary="User C inspects pending incoming invitations",
        token=token_c,
    )
    assert my_invites.status_code == 200
    assert len(my_invites.json()["data"]) >= 1

    accept_resp = api_client.request(
        "POST",
        f"/api/v1/invitations/{invite_token}/accept",
        test_name=tname,
        summary="User C accepts organization invitation",
        token=token_c,
    )
    assert accept_resp.status_code == 200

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
    team_id = team_resp.json()["data"]["id"]

    assign_team_resp = api_client.request(
        "POST",
        f"/api/v1/organizations/{org_a_id}/teams/{team_id}/members",
        test_name=tname,
        summary="Assign accepted member User C to Growth Squad team",
        token=token_a,
        org_id=org_a_id,
        json_body={"user_id": user_c_id},
    )
    assert assign_team_resp.status_code == 200

    # 6. Business, Branches, Operating Hours, Catalogue, Brand, Verification & Integration Readiness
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
    loc_a_id = loc_resp.json()["data"]["id"]

    hours_put = api_client.request(
        "PUT",
        f"/api/v1/businesses/{biz_a_id}/locations/{loc_a_id}/hours",
        test_name=tname,
        summary="Set weekly operating hours for primary branch",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "periods": [
                {
                    "day_of_week": d,
                    "period_index": 0,
                    "open_time": "08:00:00",
                    "close_time": "20:00:00",
                    "is_closed": False,
                    "is_24_hours": False,
                }
                for d in range(5)
            ]
        },
    )
    assert hours_put.status_code == 200

    hours_status = api_client.request(
        "GET",
        f"/api/v1/businesses/{biz_a_id}/locations/{loc_a_id}/hours/status",
        test_name=tname,
        summary="Query timezone-aware open/closed operating status",
        token=token_a,
        org_id=org_a_id,
    )
    assert hours_status.status_code == 200

    prod_cat_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_a_id}/product-categories",
        test_name=tname,
        summary="Create catalogue category for Alpha Cafe",
        token=token_a,
        org_id=org_a_id,
        json_body={"name": "Espresso Drinks", "display_order": 1, "is_active": True},
    )
    assert prod_cat_resp.status_code == 201
    prod_cat_id = prod_cat_resp.json()["data"]["id"]

    prod_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_a_id}/products",
        test_name=tname,
        summary="Create signature product in catalogue",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "category_id": prod_cat_id,
            "item_type": "PRODUCT",
            "name": "Cold Brew Nitro",
            "price": "5.50",
            "currency": "USD",
        },
    )
    assert prod_resp.status_code == 201
    prod_id = prod_resp.json()["data"]["id"]

    override_resp = api_client.request(
        "PUT",
        f"/api/v1/businesses/{biz_a_id}/locations/{loc_a_id}/products/{prod_id}/override",
        test_name=tname,
        summary="Apply Manhattan branch price override",
        token=token_a,
        org_id=org_a_id,
        json_body={"price_override": "6.25", "is_available_override": True},
    )
    assert override_resp.status_code == 200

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

    asset_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_a_id}/brand/assets",
        test_name=tname,
        summary="Register customer brand asset",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "asset_type": "LOGO",
            "asset_name": "Alpha Cafe Mark",
            "asset_url": "http://localhost:9000/marketing-platform-media/alpha-logo.png",
            "file_format": "png",
        },
    )
    assert asset_resp.status_code == 201

    verif_submit = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_a_id}/verification",
        test_name=tname,
        summary="Submit business internal verification request",
        token=token_a,
        org_id=org_a_id,
        json_body={"submission_notes": "E2E business registration verification"},
    )
    assert verif_submit.status_code == 201

    verif_history = api_client.request(
        "GET",
        f"/api/v1/businesses/{biz_a_id}/verification/history",
        test_name=tname,
        summary="Fetch business verification transition history",
        token=token_a,
        org_id=org_a_id,
    )
    assert verif_history.status_code == 200
    assert len(verif_history.json()["data"]) >= 1

    integ_put = api_client.request(
        "PUT",
        f"/api/v1/businesses/{biz_a_id}/integrations",
        test_name=tname,
        summary="Save GBP integration readiness placeholder (no raw tokens)",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "location_id": loc_a_id,
            "platform": "GOOGLE_BUSINESS_PROFILE",
            "account_identifier": "gbp-manhattan-001",
            "connection_status": "DISCONNECTED",
            "sync_status": "IDLE",
            "config_metadata": {"sandbox": True},
        },
    )
    assert integ_put.status_code == 200

    # 7. Agency Org Profile & Scoped Access Request / Approval Workflow
    agency_email = f"agency-{run_id}@agency.example.com"
    reg_agency = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=tname,
        summary="Register Agency Organization Account",
        json_body={
            "email": agency_email,
            "password": password,
            "full_name": "Agency Director",
            "organization_name": f"Spark Growth Agency {run_id}",
            "org_type": "AGENCY",
        },
    )
    assert reg_agency.status_code == 201
    token_agency = reg_agency.json()["data"]["access_token"]
    org_agency_id = reg_agency.json()["data"]["default_organization_id"]

    agency_prof = api_client.request(
        "POST",
        "/api/v1/agencies",
        test_name=tname,
        summary="Register Agency capabilities profile",
        token=token_agency,
        org_id=org_agency_id,
        json_body={
            "organization_id": org_agency_id,
            "specialties": ["Local SEO", "AI Campaigns"],
        },
    )
    assert agency_prof.status_code == 201

    acc_req = api_client.request(
        "POST",
        f"/api/v1/agencies/{org_agency_id}/access-requests",
        test_name=tname,
        summary="Agency requests scoped access to Tenant A",
        token=token_agency,
        org_id=org_agency_id,
        json_body={
            "client_org_id": org_a_id,
            "requested_permissions": ["business:view", "posts:publish"],
        },
    )
    assert acc_req.status_code == 201
    req_id = acc_req.json()["data"]["id"]

    approve_req = api_client.request(
        "POST",
        f"/api/v1/organizations/{org_a_id}/agency-requests/{req_id}/approve",
        test_name=tname,
        summary="Tenant A approves agency access scoped to Alpha Cafe",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "granted_permissions": ["business:view"],
            "restricted_business_ids": [biz_a_id],
        },
    )
    assert approve_req.status_code == 200

    # 8. Subscription Cancel / Renew Lifecycle + Logout check
    cancel_sub = api_client.request(
        "POST",
        "/api/v1/subscriptions/cancel",
        test_name=tname,
        summary="Schedule Tenant A subscription cancellation at period end",
        token=token_a,
        org_id=org_a_id,
        json_body={"reason": "E2E cycle check", "immediate": False},
    )
    assert cancel_sub.status_code == 200
    assert cancel_sub.json()["data"]["cancel_at_period_end"] is True

    renew_sub = api_client.request(
        "POST",
        "/api/v1/subscriptions/renew",
        test_name=tname,
        summary="Verify renewal requires confirmed payment",
        token=token_a,
        org_id=org_a_id,
    )
    assert renew_sub.status_code == 409
    assert renew_sub.json()["error"]["code"] == "PAYMENT_CONFIRMATION_REQUIRED"

    # 9. Tenant B Registration & Live Multi-Tenant Isolation Proof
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

    cross_teams = api_client.request(
        "GET",
        f"/api/v1/organizations/{org_a_id}/teams",
        test_name=tname,
        summary="Isolation: Tenant B attempts reading Org A Teams",
        token=token_b,
        org_id=org_a_id,
    )
    assert cross_teams.status_code == 403
    evidence.record_isolation("Tenant B -> GET Org A Teams", 403, cross_teams.status_code, True)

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

    # 10. Platform Admin Audit, Org Suspend/Reinstate & Privilege Separation Check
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

    suspend_resp = api_client.request(
        "POST",
        f"/api/v1/organizations/{org_b_id}/suspend",
        test_name=tname,
        summary="Admin suspends Tenant B organization",
        token=admin_token,
    )
    assert suspend_resp.status_code == 200
    assert suspend_resp.json()["data"]["status"] == "SUSPENDED"

    reinstate_resp = api_client.request(
        "POST",
        f"/api/v1/organizations/{org_b_id}/reinstate",
        test_name=tname,
        summary="Admin reinstates Tenant B organization",
        token=admin_token,
    )
    assert reinstate_resp.status_code == 200
    assert reinstate_resp.json()["data"]["status"] == "ACTIVE"

    audit_resp = api_client.request(
        "GET",
        f"/api/v1/organizations/{org_b_id}/audit-logs",
        test_name=tname,
        summary="Verify immutable organization audit log trail",
        token=token_b,
        org_id=org_b_id,
    )
    assert audit_resp.status_code == 200
    assert len(audit_resp.json()["data"]) >= 1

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

    # 11. Prompt 17 External Integration Framework, OAuth PKCE, Vault, Discovery, Mapping, Sync & Webhook E2E
    import hashlib
    import hmac
    import json
    import time

    providers_resp = api_client.request(
        "GET",
        "/api/v1/integrations/providers",
        test_name=tname,
        summary="List all 12 seeded external integration providers",
    )
    assert providers_resp.status_code == 200
    assert providers_resp.json()["meta"]["total"] == 12

    gbp_caps_resp = api_client.request(
        "GET",
        "/api/v1/integrations/providers/google_business_profile/capabilities",
        test_name=tname,
        summary="Verify GBP capability matrix marks unsupported review deletion accurately",
    )
    assert gbp_caps_resp.status_code == 200
    cap_by_key = {c["capability_key"]: c for c in gbp_caps_resp.json()["data"]}
    assert cap_by_key["reviews.delete"]["is_supported"] is False

    # Initiate OAuth PKCE S256 for Facebook under Tenant A business
    oauth_init = api_client.request(
        "POST",
        "/api/v1/integrations/providers/facebook/authorize",
        test_name=tname,
        summary="Tenant A initiates PKCE OAuth flow for Facebook",
        token=token_a,
        org_id=org_a_id,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "business_id": biz_a_id,
            "display_label": "Alpha Retail FB E2E",
        },
    )
    assert oauth_init.status_code == 201
    oauth_state = oauth_init.json()["data"]["state"]
    assert oauth_init.json()["data"]["pkce_enabled"] is True

    # Exchange code in callback
    cb_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/oauth/callback/facebook?state={oauth_state}&code=e2e_mock_code_{run_id}",
        test_name=tname,
        summary="Complete OAuth callback, encrypt tokens in vault & auto-discover accounts",
        token=token_a,
        org_id=org_a_id,
    )
    assert cb_resp.status_code == 200
    assert "mock_access_" not in cb_resp.text
    assert "mock_refresh_" not in cb_resp.text
    conn_a_id = cb_resp.json()["data"]["connection"]["id"]

    # Replay of consumed state must fail
    replay_cb = api_client.request(
        "GET",
        f"/api/v1/integrations/oauth/callback/facebook?state={oauth_state}&code=e2e_replay",
        test_name=tname,
        summary="Security: Replayed OAuth state rejected",
        token=token_a,
        org_id=org_a_id,
    )
    assert replay_cb.status_code == 400
    assert replay_cb.json()["error"]["code"] == "REPLAYED_OAUTH_STATE"

    # Discover accounts & map first account to Tenant A Business
    acct_list = api_client.request(
        "GET",
        f"/api/v1/integrations/connections/{conn_a_id}/accounts",
        test_name=tname,
        summary="List discovered Facebook Pages for connection",
        token=token_a,
        org_id=org_a_id,
    )
    assert acct_list.status_code == 200
    discovered_acct = acct_list.json()["data"][0]
    ext_acct_id = discovered_acct["id"]
    ext_route_key = discovered_acct["provider_account_id"]

    map_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/connections/{conn_a_id}/accounts/{ext_acct_id}/map",
        test_name=tname,
        summary="Map discovered Facebook Page to Tenant A Business",
        token=token_a,
        org_id=org_a_id,
        json_body={"business_id": biz_a_id},
    )
    assert map_resp.status_code == 201

    # Trigger inline sync & check health
    sync_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/connections/{conn_a_id}/sync",
        test_name=tname,
        summary="Execute incremental integration sync job with checkpoint",
        token=token_a,
        org_id=org_a_id,
        json_body={"sync_mode": "MANUAL", "resource_type": "pages", "execute_inline": True},
    )
    assert sync_resp.status_code == 202
    assert sync_resp.json()["data"]["status"] == "SUCCEEDED"

    hc_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/connections/{conn_a_id}/health-check",
        test_name=tname,
        summary="Run connection health check against Token Vault",
        token=token_a,
        org_id=org_a_id,
    )
    assert hc_resp.status_code == 200
    assert hc_resp.json()["data"]["healthy"] is True

    # Key rotation test
    rot_resp = api_client.request(
        "POST",
        "/api/v1/integrations/vault/rotate-key",
        test_name=tname,
        summary="Rotate Token Vault encryption key with fresh AES-256-GCM IVs",
        token=token_a,
        org_id=org_a_id,
        json_body={"force": True},
    )
    assert rot_resp.status_code == 200
    assert rot_resp.json()["data"]["rotated_credentials_count"] >= 1

    # Signed inbound webhook (HMAC-SHA256)
    wh_body = json.dumps(
        {
            "event_id": f"e2e_wh_{run_id}",
            "event_type": "page.comment",
            "account_id": ext_route_key,
            "timestamp": int(time.time()),
        }
    ).encode("utf-8")
    wh_sig = (
        "sha256=" + hmac.new(b"mock_webhook_signing_secret", wh_body, hashlib.sha256).hexdigest()
    )
    wh_resp = api_client._client.post(
        "/api/v1/integrations/webhooks/facebook",
        content=wh_body,
        headers={"X-Hub-Signature-256": wh_sig, "Content-Type": "application/json"},
    )
    assert wh_resp.status_code == 200
    assert wh_resp.json()["data"]["status"] == "accepted"

    # Cross-tenant isolation: Tenant B cannot access Tenant A's integration connection
    cross_conn = api_client.request(
        "GET",
        f"/api/v1/integrations/connections/{conn_a_id}",
        test_name=tname,
        summary="Isolation: Tenant B attempts reading Tenant A integration connection",
        token=token_b,
        org_id=org_b_id,
    )
    assert cross_conn.status_code == 404
    evidence.record_isolation(
        "Tenant B -> GET Tenant A IntegrationConnection", 404, cross_conn.status_code, True
    )

    logout_resp = api_client.request(
        "POST",
        "/api/v1/auth/logout",
        test_name=tname,
        summary="Logout Tenant A session cleanly",
        token=token_a,
    )
    assert logout_resp.status_code == 200
