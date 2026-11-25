"""
Idempotent Development & Sandbox Role-Based Seed Script.

Seeds realistic, strictly non-production accounts across ALL platform roles
and portals, plus baseline public subscription plans, coupon, and taxonomy:

  Admin Console (http://localhost:3000):
    - Platform Administrator (is_platform_admin=True, ENTERPRISE OWNER)

  Customer & Agency Portal (http://localhost:3001):
    - Standard Business Org ("DAMCO Demo Retail Group") roles:
        OWNER, ADMIN, MEMBER, COLLABORATOR, VIEWER
    - Partner Agency Org ("DAMCO Partner Agency") OWNER

Security Guardrail:
  Refuses execution when ENVIRONMENT == "production".
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "apps" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.modules.billing.models import (
    BillingCycle,
    Coupon,
    CouponDiscountType,
    FeatureCatalogue,
    PlanFeature,
    PlanType,
    SubscriptionPlan,
)
from app.modules.business.services import seed_default_taxonomy
from app.modules.identity.models import User
from app.modules.integrations.services import seed_default_integration_catalogue
from app.modules.tenancy.models import (
    AgencyProfile,
    MemberRole,
    MembershipStatus,
    Organization,
    OrganizationMembership,
    OrgStatus,
    OrgType,
)
from sqlalchemy import select

DEFAULT_ROLES: list[dict[str, str | bool]] = [
    {
        "portal": "Admin Console (:3000)",
        "role": "PLATFORM_ADMIN (ENTERPRISE OWNER)",
        "email": "admin@damco.example.com",
        "password": "AdminPass123!",
        "full_name": "DAMCO Platform Administrator",
        "is_platform_admin": True,
        "org_key": "admin",
        "member_role": MemberRole.OWNER.value,
    },
    {
        "portal": "Customer Portal (:3001)",
        "role": "OWNER (Standard Org)",
        "email": "owner@damco.example.com",
        "password": "OwnerPass123!",
        "full_name": "Demo Organization Owner",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.OWNER.value,
    },
    {
        "portal": "Customer Portal (:3001)",
        "role": "ADMIN (Standard Org)",
        "email": "orgadmin@damco.example.com",
        "password": "OrgAdminPass123!",
        "full_name": "Demo Organization Admin",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.ADMIN.value,
    },
    {
        "portal": "Customer Portal (:3001)",
        "role": "MEMBER (Standard Org)",
        "email": "member@damco.example.com",
        "password": "MemberPass123!",
        "full_name": "Demo Organization Member",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.MEMBER.value,
    },
    {
        "portal": "Customer Portal (:3001)",
        "role": "COLLABORATOR (Standard Org)",
        "email": "collaborator@damco.example.com",
        "password": "CollabPass123!",
        "full_name": "Demo External Collaborator",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.COLLABORATOR.value,
    },
    {
        "portal": "Customer Portal (:3001)",
        "role": "VIEWER (Standard Org)",
        "email": "viewer@damco.example.com",
        "password": "ViewerPass123!",
        "full_name": "Demo Read-Only Viewer",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.VIEWER.value,
    },
    {
        "portal": "Customer Portal (:3001)",
        "role": "AGENCY OWNER (Agency Org)",
        "email": "agency@damco.example.com",
        "password": "AgencyPass123!",
        "full_name": "DAMCO Partner Agency Director",
        "is_platform_admin": False,
        "org_key": "agency",
        "member_role": MemberRole.OWNER.value,
    },
]


async def _get_or_create_user(
    db,
    *,
    email: str,
    password: str,
    full_name: str,
    is_platform_admin: bool,
) -> User:
    user = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()
    if not user:
        user = User(
            id=uuid.uuid4(),
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            is_active=True,
            is_verified=True,
            is_platform_admin=is_platform_admin,
        )
        db.add(user)
        await db.flush()
    else:
        user.is_active = True
        user.is_verified = True
        user.is_platform_admin = is_platform_admin
        user.password_hash = hash_password(password)
    return user


async def _get_or_create_org(
    db,
    *,
    name: str,
    org_type: str,
    primary_email: str,
    created_by: uuid.UUID,
) -> Organization:
    org = (
        await db.execute(
            select(Organization).where(
                Organization.name == name, Organization.is_deleted.is_(False)
            )
        )
    ).scalar_one_or_none()
    if not org:
        org = Organization(
            id=uuid.uuid4(),
            name=name,
            org_type=org_type,
            primary_email=primary_email,
            status=OrgStatus.ACTIVE.value,
            is_verified=True,
            created_by=created_by,
        )
        db.add(org)
        await db.flush()
    return org


async def _ensure_membership(
    db, *, org_id: uuid.UUID, user_id: uuid.UUID, role: str
) -> None:
    mem = (
        await db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if not mem:
        db.add(
            OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=org_id,
                user_id=user_id,
                role=role,
                status=MembershipStatus.ACTIVE.value,
            )
        )
    else:
        mem.role = role
        mem.status = MembershipStatus.ACTIVE.value


async def _seed_billing_and_taxonomy(db) -> None:
    await seed_default_taxonomy(db)
    await seed_default_integration_catalogue(db)

    catalogue_items = [
        ("business.count", "Active Business Profiles", "PLATFORM", "businesses"),
        ("branch.count", "Branch Locations", "PLATFORM", "branches"),
        ("ai.copy.generate", "AI Copy Generations", "AI", "generations"),
        (
            "integration.connections.max",
            "External Platform Connections",
            "INTEGRATIONS",
            "connections",
        ),
        (
            "integration.social_accounts.max",
            "Connected Social Accounts",
            "INTEGRATIONS",
            "accounts",
        ),
        (
            "integration.business_profiles.max",
            "Connected Business Profiles",
            "INTEGRATIONS",
            "profiles",
        ),
        (
            "integration.ads_accounts.max",
            "Connected Advertising Accounts",
            "INTEGRATIONS",
            "accounts",
        ),
        (
            "integration.analytics_properties.max",
            "Connected Analytics Properties",
            "INTEGRATIONS",
            "properties",
        ),
        ("gbp.sync", "Google Business Profile Sync", "INTEGRATIONS", "sync_jobs"),
        (
            "gbp.reviews.reply",
            "Google Business Profile Review Replies",
            "REPUTATION",
            "replies",
        ),
        (
            "gbp.posts.publish",
            "Google Business Profile Local Posts",
            "PUBLISHING",
            "posts",
        ),
    ]
    for f_key, f_name, f_cat, f_unit in catalogue_items:
        exists = (
            await db.execute(
                select(FeatureCatalogue).where(FeatureCatalogue.feature_key == f_key)
            )
        ).scalar_one_or_none()
        if not exists:
            db.add(
                FeatureCatalogue(
                    id=uuid.uuid4(),
                    feature_key=f_key,
                    name=f_name,
                    description=f_name,
                    category=f_cat,
                    default_unit=f_unit,
                    is_active=True,
                )
            )
    await db.flush()

    default_plans = [
        {
            "code": "STARTER_MONTHLY",
            "name": "Growth Starter",
            "description": "Multi-location brand & AI copy starter tier",
            "plan_type": PlanType.STANDARD.value,
            "price": Decimal("79.00"),
            "tier_level": 1,
            "biz": 5,
            "branch": 15,
            "ai": 500,
        },
        {
            "code": "AGENCY_MONTHLY",
            "name": "Partner Agency Pro",
            "description": "Multi-client agency orchestration tier",
            "plan_type": PlanType.AGENCY.value,
            "price": Decimal("249.00"),
            "tier_level": 2,
            "biz": 25,
            "branch": 100,
            "ai": 3000,
        },
    ]
    for p in default_plans:
        plan = (
            await db.execute(
                select(SubscriptionPlan).where(SubscriptionPlan.code == p["code"])
            )
        ).scalar_one_or_none()
        if not plan:
            plan = SubscriptionPlan(
                id=uuid.uuid4(),
                code=p["code"],
                name=p["name"],
                description=p["description"],
                plan_type=p["plan_type"],
                billing_cycle=BillingCycle.MONTHLY.value,
                price=p["price"],
                currency="USD",
                trial_days=14,
                tier_level=p["tier_level"],
                is_active=True,
                is_public=True,
                features_payload=[],
                limits_payload={"max_users": 25},
                metadata_payload={"seeded": True},
            )
            db.add(plan)
            await db.flush()
        for fk, allowance in (
            ("business.count", p["biz"]),
            ("branch.count", p["branch"]),
            ("ai.copy.generate", p["ai"]),
            (
                "integration.connections.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 50,
            ),
            (
                "integration.social_accounts.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 50,
            ),
            (
                "integration.business_profiles.max",
                5 if p["plan_type"] == PlanType.STANDARD.value else 25,
            ),
            (
                "integration.ads_accounts.max",
                2 if p["plan_type"] == PlanType.STANDARD.value else 15,
            ),
            (
                "integration.analytics_properties.max",
                2 if p["plan_type"] == PlanType.STANDARD.value else 15,
            ),
            ("gbp.sync", 500 if p["plan_type"] == PlanType.STANDARD.value else 5000),
            (
                "gbp.reviews.reply",
                250 if p["plan_type"] == PlanType.STANDARD.value else 2500,
            ),
            (
                "gbp.posts.publish",
                100 if p["plan_type"] == PlanType.STANDARD.value else 1000,
            ),
        ):
            existing_pf = (
                await db.execute(
                    select(PlanFeature).where(
                        PlanFeature.plan_id == plan.id,
                        PlanFeature.feature_key == fk,
                    )
                )
            ).scalar_one_or_none()
            if not existing_pf:
                db.add(
                    PlanFeature(
                        id=uuid.uuid4(),
                        plan_id=plan.id,
                        feature_key=fk,
                        is_enabled=True,
                        allowance=allowance,
                        period="MONTHLY",
                        is_unlimited=False,
                    )
                )

    coupon = (
        await db.execute(select(Coupon).where(Coupon.code == "DAMCO25"))
    ).scalar_one_or_none()
    if not coupon:
        db.add(
            Coupon(
                id=uuid.uuid4(),
                code="DAMCO25",
                discount_type=CouponDiscountType.PERCENTAGE.value,
                discount_value=Decimal("25.00"),
                currency="USD",
                max_redemptions=1000,
                times_redeemed=0,
                is_active=True,
                eligible_plan_ids=[],
            )
        )


async def seed_all() -> dict[str, object]:
    """Seeds all non-production role accounts, baseline plans, coupon, and taxonomy."""
    settings = get_settings()
    if settings.ENVIRONMENT == "production":
        raise RuntimeError(
            "Refusing to seed default development credentials in production environment."
        )

    async with AsyncSessionLocal() as db:
        users_by_email: dict[str, User] = {}
        for acct in DEFAULT_ROLES:
            u = await _get_or_create_user(
                db,
                email=str(acct["email"]),
                password=str(acct["password"]),
                full_name=str(acct["full_name"]),
                is_platform_admin=bool(acct["is_platform_admin"]),
            )
            users_by_email[str(acct["email"])] = u

        admin_org = await _get_or_create_org(
            db,
            name="DAMCO Platform Administration",
            org_type=OrgType.ENTERPRISE.value,
            primary_email="admin@damco.example.com",
            created_by=users_by_email["admin@damco.example.com"].id,
        )
        retail_org = await _get_or_create_org(
            db,
            name="DAMCO Demo Retail Group",
            org_type=OrgType.STANDARD.value,
            primary_email="owner@damco.example.com",
            created_by=users_by_email["owner@damco.example.com"].id,
        )
        agency_org = await _get_or_create_org(
            db,
            name="DAMCO Partner Agency",
            org_type=OrgType.AGENCY.value,
            primary_email="agency@damco.example.com",
            created_by=users_by_email["agency@damco.example.com"].id,
        )

        agency_profile = (
            await db.execute(
                select(AgencyProfile).where(
                    AgencyProfile.organization_id == agency_org.id
                )
            )
        ).scalar_one_or_none()
        if not agency_profile:
            db.add(
                AgencyProfile(
                    id=uuid.uuid4(),
                    organization_id=agency_org.id,
                    specialties=[
                        "Omnichannel Marketing",
                        "Local SEO",
                        "AI Copywriting",
                    ],
                    is_verified=True,
                )
            )

        org_lookup = {
            "admin": admin_org.id,
            "retail": retail_org.id,
            "agency": agency_org.id,
        }
        for acct in DEFAULT_ROLES:
            await _ensure_membership(
                db,
                org_id=org_lookup[str(acct["org_key"])],
                user_id=users_by_email[str(acct["email"])].id,
                role=str(acct["member_role"]),
            )

        await _seed_billing_and_taxonomy(db)
        await db.commit()

        return {
            "seeded_accounts": [
                {
                    "portal": str(a["portal"]),
                    "role": str(a["role"]),
                    "email": str(a["email"]),
                }
                for a in DEFAULT_ROLES
            ],
            "organizations": {
                "admin": str(admin_org.id),
                "retail": str(retail_org.id),
                "agency": str(agency_org.id),
            },
        }


def main() -> None:
    result = asyncio.run(seed_all())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
