"""
Idempotent Development & Sandbox Role-Based Seed Script.

Seeds realistic, strictly non-production accounts across ALL platform roles
and portals, plus baseline public subscription plans, coupon, and taxonomy:

  Admin Console (http://localhost:3002):
    - Platform Administrator (is_platform_admin=True, ENTERPRISE OWNER)

  Customer Portal (http://localhost:3000):
    - Standard Business Org ("SocionAI Demo Retail Group") roles:
        OWNER, ADMIN, MEMBER, COLLABORATOR, VIEWER

  Partner Portal (http://localhost:3001):
    - Partner Agency Org ("SocionAI Partner Agency") OWNER

Security Guardrail:
  Requires DEV/testing/sandbox, sandbox mode and an explicit migration connection.
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "apps" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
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
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

DEFAULT_ROLES: list[dict[str, str | bool]] = [
    {
        "portal": "Admin Console (:3002)",
        "role": "PLATFORM_ADMIN (ENTERPRISE OWNER)",
        "key": "platform_admin",
        "email": "admin@socionai.example.com",
        "password": "AdminPass123!",
        "full_name": "SocionAI Platform Administrator",
        "is_platform_admin": True,
        "org_key": "admin",
        "member_role": MemberRole.OWNER.value,
    },
    {
        "portal": "Customer Portal (:3000)",
        "role": "OWNER (Standard Org)",
        "key": "org_owner",
        "email": "owner@socionai.example.com",
        "password": "OwnerPass123!",
        "full_name": "Demo Organization Owner",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.OWNER.value,
    },
    {
        "portal": "Customer Portal (:3000)",
        "role": "ADMIN (Standard Org)",
        "key": "org_admin",
        "email": "orgadmin@socionai.example.com",
        "password": "OrgAdminPass123!",
        "full_name": "Demo Organization Admin",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.ADMIN.value,
    },
    {
        "portal": "Customer Portal (:3000)",
        "role": "MEMBER (Standard Org)",
        "key": "org_member",
        "email": "member@socionai.example.com",
        "password": "MemberPass123!",
        "full_name": "Demo Organization Member",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.MEMBER.value,
    },
    {
        "portal": "Customer Portal (:3000)",
        "role": "COLLABORATOR (Standard Org)",
        "key": "org_collaborator",
        "email": "collaborator@socionai.example.com",
        "password": "CollabPass123!",
        "full_name": "Demo External Collaborator",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.COLLABORATOR.value,
    },
    {
        "portal": "Customer Portal (:3000)",
        "role": "VIEWER (Standard Org)",
        "key": "org_viewer",
        "email": "viewer@socionai.example.com",
        "password": "ViewerPass123!",
        "full_name": "Demo Read-Only Viewer",
        "is_platform_admin": False,
        "org_key": "retail",
        "member_role": MemberRole.VIEWER.value,
    },
    {
        "portal": "Partner Portal (:3001)",
        "role": "AGENCY OWNER (Agency Org)",
        "key": "agency_owner",
        "email": "agency@socionai.example.com",
        "password": "AgencyPass123!",
        "full_name": "SocionAI Partner Agency Director",
        "is_platform_admin": False,
        "org_key": "agency",
        "member_role": MemberRole.OWNER.value,
    },
]


SEEDED_ACCOUNT_KEYS: tuple[str, ...] = (
    "platform_admin",
    "org_owner",
    "org_admin",
    "org_member",
    "org_collaborator",
    "org_viewer",
    "agency_owner",
)


def seeded_email(key: str) -> str:
    """
    Resolves a seeded account address by its logical key.

    Callers (demo seeding, E2E harnesses, scripts) must resolve addresses here instead
    of hardcoding them, so a change of test domain cannot drift out of sync.
    """
    for entry in DEFAULT_ROLES:
        if entry.get("key") == key:
            return str(entry["email"])
    raise KeyError(f"Unknown seeded account key: {key}")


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
            platform_role="SUPER_ADMIN" if is_platform_admin else None,
        )
        db.add(user)
        await db.flush()
    else:
        user.is_active = True
        user.is_verified = True
        user.is_platform_admin = is_platform_admin
        if not is_platform_admin:
            user.platform_role = None
        elif user.platform_role is None:
            user.platform_role = "SUPER_ADMIN"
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
        ("ai.tokens.monthly", "Monthly AI Token Allowance", "AI", "tokens"),
        ("ai.images.monthly", "Monthly AI Image Generations", "AI", "images"),
        ("ai.videos.monthly", "Monthly AI Video Generations", "AI", "videos"),
        ("ai.prompts.max", "Saved Custom AI Prompt Templates", "AI", "templates"),
        ("ai.brand_voices.max", "Custom Brand Voice Profiles", "AI", "profiles"),
        ("ai.library_items.max", "Saved AI Content Library Drafts", "AI", "items"),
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
        (
            "youtube.channels.max",
            "Connected YouTube Channels",
            "INTEGRATIONS",
            "channels",
        ),
        (
            "youtube.videos.monthly",
            "Monthly YouTube Video Uploads",
            "PUBLISHING",
            "videos",
        ),
        (
            "youtube.storage.mb",
            "YouTube Staging Media Storage (MB)",
            "STORAGE",
            "mb",
        ),
        (
            "youtube.analytics.read",
            "YouTube Analytics API Reporting Access",
            "ANALYTICS",
            "reports",
        ),
        (
            "youtube.analytics.history_days",
            "YouTube Analytics Historical Window (Days)",
            "ANALYTICS",
            "days",
        ),
        (
            "pinterest.accounts.max",
            "Connected Pinterest Accounts",
            "INTEGRATIONS",
            "accounts",
        ),
        (
            "pinterest.pins.monthly",
            "Monthly Pinterest Pin Publications",
            "PUBLISHING",
            "pins",
        ),
        (
            "pinterest.storage.mb",
            "Pinterest Staging Media Storage (MB)",
            "STORAGE",
            "mb",
        ),
        (
            "pinterest.analytics.read",
            "Pinterest Analytics API Reporting Access",
            "ANALYTICS",
            "reports",
        ),
        (
            "pinterest.analytics.history_days",
            "Pinterest Analytics Historical Window (Days)",
            "ANALYTICS",
            "days",
        ),
        (
            "whatsapp.wabas.max",
            "Connected WhatsApp Business Accounts",
            "INTEGRATIONS",
            "accounts",
        ),
        (
            "whatsapp.phone_numbers.max",
            "Registered WhatsApp Business Phone Numbers",
            "INTEGRATIONS",
            "numbers",
        ),
        (
            "whatsapp.messages.monthly",
            "Monthly WhatsApp Outbound Messages",
            "MESSAGING",
            "messages",
        ),
        (
            "whatsapp.templates.max",
            "Active WhatsApp Message Templates",
            "MESSAGING",
            "templates",
        ),
        (
            "whatsapp.campaigns.monthly",
            "Monthly WhatsApp Template Broadcasts",
            "MESSAGING",
            "campaigns",
        ),
        (
            "whatsapp.analytics.read",
            "WhatsApp Pricing Analytics Reporting Access",
            "ANALYTICS",
            "reports",
        ),
        (
            "google_ads.accounts.max",
            "Connected Google Ads Accounts",
            "INTEGRATIONS",
            "accounts",
        ),
        (
            "google_ads.campaigns.max",
            "Managed Google Ads Campaigns",
            "ADVERTISING",
            "campaigns",
        ),
        (
            "google_ads.reports.daily",
            "Daily Google Ads GAQL Report Queries",
            "ANALYTICS",
            "queries",
        ),
        (
            "google_ads.analytics.read",
            "Google Ads Performance Analytics Reporting Access",
            "ANALYTICS",
            "reports",
        ),
        (
            "ga4.properties.max",
            "Connected GA4 Properties",
            "INTEGRATIONS",
            "properties",
        ),
        (
            "ga4.reports.daily",
            "Daily GA4 Standard Report Runs",
            "ANALYTICS",
            "reports",
        ),
        (
            "ga4.realtime.requests",
            "Daily GA4 Realtime Report Requests",
            "ANALYTICS",
            "requests",
        ),
        (
            "ga4.custom_reports.max",
            "Saved Custom GA4 Report Definitions",
            "ANALYTICS",
            "definitions",
        ),
        (
            "ga4.history_days",
            "GA4 Historical Lookback Window (Days)",
            "ANALYTICS",
            "days",
        ),
        (
            "ga4.exports.monthly",
            "Monthly GA4 Report CSV Exports",
            "ANALYTICS",
            "exports",
        ),
        (
            "publishing.scheduled.max",
            "Active Scheduled Publishing Targets",
            "PUBLISHING",
            "targets",
        ),
        (
            "publishing.posts.monthly",
            "Monthly Omnichannel Published Targets",
            "PUBLISHING",
            "posts",
        ),
        (
            "publishing.media.mb",
            "Content Scheduler S3 Media Staging (MB)",
            "STORAGE",
            "mb",
        ),
        (
            "approvals.workflows.max",
            "Configurable Approval Workflows",
            "COLLABORATION",
            "workflows",
        ),
        (
            "approvals.submissions.monthly",
            "Monthly Approval Submissions",
            "COLLABORATION",
            "submissions",
        ),
        (
            "approvals.multistage.enabled",
            "Multi-Stage & Parallel Approval Routing",
            "COLLABORATION",
            "boolean",
        ),
        (
            "approvals.delegation.enabled",
            "Authorized Reviewer Delegation",
            "COLLABORATION",
            "boolean",
        ),
        (
            "approvals.bulk.enabled",
            "Validated Bulk Approval Operations",
            "COLLABORATION",
            "boolean",
        ),
        (
            "approvals.audit_export.enabled",
            "Compliance Approval Audit Exports",
            "COLLABORATION",
            "boolean",
        ),
        (
            "inbox.enabled",
            "Unified Social Inbox & Engagement Hub",
            "INBOX",
            "boolean",
        ),
        (
            "inbox.sla.enabled",
            "Business-Hours Inbox SLA & Escalation Rules",
            "INBOX",
            "boolean",
        ),
        (
            "inbox.ai_assist.enabled",
            "AI Inbox Reply Drafts, Summaries & Lead Detection",
            "INBOX",
            "boolean",
        ),
        (
            "inbox.saved_replies.max",
            "Reusable Inbox Saved Reply Templates",
            "INBOX",
            "templates",
        ),
        (
            "campaigns.max",
            "Omnichannel Marketing Campaigns",
            "CAMPAIGNS",
            "campaigns",
        ),
        (
            "campaigns.active.max",
            "Concurrent Active Marketing Campaigns",
            "CAMPAIGNS",
            "campaigns",
        ),
        (
            "campaigns.budget_controls.enabled",
            "Campaign Budget Ledger & Spend Threshold Alerts",
            "CAMPAIGNS",
            "boolean",
        ),
        (
            "campaigns.analytics.enabled",
            "Campaign Attribution & ROI Analytics",
            "CAMPAIGNS",
            "boolean",
        ),
        (
            "campaigns.export.enabled",
            "Campaign CSV & JSON Report Export",
            "CAMPAIGNS",
            "boolean",
        ),
    ]
    catalogue_items.append(
        (
            "automation.runs.monthly",
            "Monthly Automation Executions",
            "AUTOMATION",
            "executions",
        )
    )
    catalogue_items.extend(
        [
            (
                "analytics.unified.enabled",
                "Consolidated Analytics & BI Hub",
                "ANALYTICS",
                "boolean",
            ),
            (
                "analytics.ai_insights.enabled",
                "AI-Powered BI Insights & Summaries",
                "ANALYTICS",
                "boolean",
            ),
            (
                "reports.custom.max",
                "Saved Custom BI Report Definitions",
                "ANALYTICS",
                "reports",
            ),
            (
                "reports.exports.monthly",
                "Monthly PDF/XLSX/CSV BI Report Exports",
                "ANALYTICS",
                "exports",
            ),
            (
                "reports.schedules.max",
                "Recurring Scheduled BI Report Deliveries",
                "ANALYTICS",
                "schedules",
            ),
            (
                "crm.enabled",
                "Enterprise CRM, Leads & Pipelines",
                "CRM",
                "boolean",
            ),
            (
                "crm.contacts.max",
                "Maximum Managed CRM Contacts",
                "CRM",
                "contacts",
            ),
            (
                "crm.pipelines.max",
                "Custom Sales Pipelines",
                "CRM",
                "pipelines",
            ),
            (
                "crm.segments.max",
                "Dynamic & Static Customer Segments",
                "CRM",
                "segments",
            ),
            (
                "crm.ai_assist.enabled",
                "AI-Powered CRM Scoring & Drafting",
                "CRM",
                "boolean",
            ),
            (
                "crm.import_export.enabled",
                "CRM Bulk CSV/XLSX Import & Export",
                "CRM",
                "boolean",
            ),
            (
                "seo.websites.max",
                "Monitored SEO Websites & Domains",
                "SEO",
                "websites",
            ),
            (
                "seo.keywords.max",
                "Tracked SEO Keywords",
                "SEO",
                "keywords",
            ),
            (
                "seo.audits.monthly",
                "Monthly Automated Website SEO Audits",
                "SEO",
                "audits",
            ),
            (
                "seo.competitors.max",
                "Tracked Competitor Domains",
                "SEO",
                "competitors",
            ),
            (
                "seo.ai_optimizations.monthly",
                "Monthly AI SEO & SMO Optimizations",
                "SEO",
                "optimizations",
            ),
            (
                "seo.backlinks.enabled",
                "Authorized Backlink Provider Connector",
                "SEO",
                "boolean",
            ),
            (
                "creative.projects.max",
                "Creative Studio Projects",
                "CREATIVE",
                "projects",
            ),
            (
                "creative.templates.max",
                "Custom Tenant Design Templates",
                "CREATIVE",
                "templates",
            ),
            (
                "creative.ai_edits.monthly",
                "Monthly AI Image Editing & Adaptation Operations",
                "CREATIVE",
                "operations",
            ),
            (
                "creative.exports.monthly",
                "Monthly High-Resolution Creative Exports",
                "CREATIVE",
                "exports",
            ),
            (
                "brand.assets.max",
                "Centralized Brand Assets",
                "CREATIVE",
                "assets",
            ),
            (
                "brand.storage.mb",
                "Brand Asset & Creative Export Storage (MB)",
                "CREATIVE",
                "mb",
            ),
        ]
    )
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
            "name": "Business Growth Pro",
            "description": "Advanced multi-location business, marketing and team growth tier.",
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
        else:
            plan.name = p["name"]
            plan.description = p["description"]
        for fk, allowance in (
            ("business.count", p["biz"]),
            ("branch.count", p["branch"]),
            ("ai.copy.generate", p["ai"]),
            (
                "ai.tokens.monthly",
                500000 if p["plan_type"] == PlanType.STANDARD.value else 3000000,
            ),
            (
                "ai.images.monthly",
                50 if p["plan_type"] == PlanType.STANDARD.value else 500,
            ),
            (
                "ai.videos.monthly",
                5 if p["plan_type"] == PlanType.STANDARD.value else 50,
            ),
            (
                "ai.prompts.max",
                25 if p["plan_type"] == PlanType.STANDARD.value else 200,
            ),
            (
                "ai.brand_voices.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 100,
            ),
            (
                "ai.library_items.max",
                500 if p["plan_type"] == PlanType.STANDARD.value else 5000,
            ),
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
            (
                "youtube.channels.max",
                2 if p["plan_type"] == PlanType.STANDARD.value else 15,
            ),
            (
                "youtube.videos.monthly",
                30 if p["plan_type"] == PlanType.STANDARD.value else 300,
            ),
            (
                "youtube.storage.mb",
                5120 if p["plan_type"] == PlanType.STANDARD.value else 51200,
            ),
            (
                "youtube.analytics.read",
                500 if p["plan_type"] == PlanType.STANDARD.value else 5000,
            ),
            (
                "youtube.analytics.history_days",
                90 if p["plan_type"] == PlanType.STANDARD.value else 365,
            ),
            (
                "pinterest.accounts.max",
                2 if p["plan_type"] == PlanType.STANDARD.value else 15,
            ),
            (
                "pinterest.pins.monthly",
                60 if p["plan_type"] == PlanType.STANDARD.value else 600,
            ),
            (
                "pinterest.storage.mb",
                2048 if p["plan_type"] == PlanType.STANDARD.value else 20480,
            ),
            (
                "pinterest.analytics.read",
                500 if p["plan_type"] == PlanType.STANDARD.value else 5000,
            ),
            (
                "pinterest.analytics.history_days",
                30 if p["plan_type"] == PlanType.STANDARD.value else 90,
            ),
            (
                "whatsapp.wabas.max",
                2 if p["plan_type"] == PlanType.STANDARD.value else 15,
            ),
            (
                "whatsapp.phone_numbers.max",
                3 if p["plan_type"] == PlanType.STANDARD.value else 30,
            ),
            (
                "whatsapp.messages.monthly",
                5000 if p["plan_type"] == PlanType.STANDARD.value else 50000,
            ),
            (
                "whatsapp.templates.max",
                25 if p["plan_type"] == PlanType.STANDARD.value else 250,
            ),
            (
                "whatsapp.campaigns.monthly",
                10 if p["plan_type"] == PlanType.STANDARD.value else 100,
            ),
            (
                "whatsapp.analytics.read",
                500 if p["plan_type"] == PlanType.STANDARD.value else 5000,
            ),
            (
                "google_ads.accounts.max",
                3 if p["plan_type"] == PlanType.STANDARD.value else 25,
            ),
            (
                "google_ads.campaigns.max",
                15 if p["plan_type"] == PlanType.STANDARD.value else 150,
            ),
            (
                "google_ads.reports.daily",
                200 if p["plan_type"] == PlanType.STANDARD.value else 2000,
            ),
            (
                "google_ads.analytics.read",
                500 if p["plan_type"] == PlanType.STANDARD.value else 5000,
            ),
            (
                "ga4.properties.max",
                3 if p["plan_type"] == PlanType.STANDARD.value else 25,
            ),
            (
                "ga4.reports.daily",
                250 if p["plan_type"] == PlanType.STANDARD.value else 2500,
            ),
            (
                "ga4.realtime.requests",
                120 if p["plan_type"] == PlanType.STANDARD.value else 1200,
            ),
            (
                "ga4.custom_reports.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 100,
            ),
            (
                "ga4.history_days",
                90 if p["plan_type"] == PlanType.STANDARD.value else 365,
            ),
            (
                "ga4.exports.monthly",
                50 if p["plan_type"] == PlanType.STANDARD.value else 500,
            ),
            (
                "publishing.scheduled.max",
                100 if p["plan_type"] == PlanType.STANDARD.value else 1000,
            ),
            (
                "publishing.posts.monthly",
                300 if p["plan_type"] == PlanType.STANDARD.value else 3000,
            ),
            (
                "publishing.media.mb",
                5120 if p["plan_type"] == PlanType.STANDARD.value else 51200,
            ),
            (
                "approvals.workflows.max",
                5 if p["plan_type"] == PlanType.STANDARD.value else 50,
            ),
            (
                "approvals.submissions.monthly",
                300 if p["plan_type"] == PlanType.STANDARD.value else 3000,
            ),
            ("approvals.multistage.enabled", 1),
            ("approvals.delegation.enabled", 1),
            ("approvals.bulk.enabled", 1),
            ("approvals.audit_export.enabled", 1),
            ("inbox.enabled", 1),
            ("inbox.sla.enabled", 1),
            ("inbox.ai_assist.enabled", 1),
            (
                "inbox.saved_replies.max",
                25 if p["plan_type"] == PlanType.STANDARD.value else 250,
            ),
            (
                "campaigns.max",
                30 if p["plan_type"] == PlanType.STANDARD.value else 250,
            ),
            (
                "campaigns.active.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 100,
            ),
            ("campaigns.budget_controls.enabled", 1),
            ("campaigns.analytics.enabled", 1),
            ("campaigns.export.enabled", 1),
            (
                "automation.runs.monthly",
                2000 if p["plan_type"] == PlanType.STANDARD.value else 20000,
            ),
            ("analytics.unified.enabled", 1),
            ("analytics.ai_insights.enabled", 1),
            (
                "reports.custom.max",
                15 if p["plan_type"] == PlanType.STANDARD.value else 150,
            ),
            (
                "reports.exports.monthly",
                100 if p["plan_type"] == PlanType.STANDARD.value else 1000,
            ),
            (
                "reports.schedules.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 100,
            ),
            ("crm.enabled", 1),
            (
                "crm.contacts.max",
                5000 if p["plan_type"] == PlanType.STANDARD.value else 100000,
            ),
            (
                "crm.pipelines.max",
                3 if p["plan_type"] == PlanType.STANDARD.value else 25,
            ),
            (
                "crm.segments.max",
                20 if p["plan_type"] == PlanType.STANDARD.value else 250,
            ),
            ("crm.ai_assist.enabled", 1),
            ("crm.import_export.enabled", 1),
            (
                "seo.websites.max",
                5 if p["plan_type"] == PlanType.STANDARD.value else 50,
            ),
            (
                "seo.keywords.max",
                250 if p["plan_type"] == PlanType.STANDARD.value else 5000,
            ),
            (
                "seo.audits.monthly",
                30 if p["plan_type"] == PlanType.STANDARD.value else 300,
            ),
            (
                "seo.competitors.max",
                10 if p["plan_type"] == PlanType.STANDARD.value else 100,
            ),
            (
                "seo.ai_optimizations.monthly",
                100 if p["plan_type"] == PlanType.STANDARD.value else 1000,
            ),
            ("seo.backlinks.enabled", 1),
            (
                "creative.projects.max",
                25 if p["plan_type"] == PlanType.STANDARD.value else 250,
            ),
            (
                "creative.templates.max",
                50 if p["plan_type"] == PlanType.STANDARD.value else 500,
            ),
            (
                "creative.ai_edits.monthly",
                100 if p["plan_type"] == PlanType.STANDARD.value else 1500,
            ),
            (
                "creative.exports.monthly",
                250 if p["plan_type"] == PlanType.STANDARD.value else 3000,
            ),
            (
                "brand.assets.max",
                200 if p["plan_type"] == PlanType.STANDARD.value else 2500,
            ),
            (
                "brand.storage.mb",
                2048 if p["plan_type"] == PlanType.STANDARD.value else 20480,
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
        await db.execute(select(Coupon).where(Coupon.code == "SOCIONAI25"))
    ).scalar_one_or_none()
    if not coupon:
        db.add(
            Coupon(
                id=uuid.uuid4(),
                code="SOCIONAI25",
                discount_type=CouponDiscountType.PERCENTAGE.value,
                discount_value=Decimal("25.00"),
                currency="USD",
                max_redemptions=1000,
                times_redeemed=0,
                is_active=True,
                eligible_plan_ids=[],
            )
        )


@asynccontextmanager
async def seed_database_session() -> AsyncIterator[AsyncSession]:
    """Use an explicit temporary administrative connection only for controlled DEV seeding."""
    settings = get_settings()
    if (
        settings.ENVIRONMENT not in {"development", "testing", "sandbox"}
        or not settings.ENABLE_SANDBOX_MODE
    ):
        raise RuntimeError(
            "Default account seeding requires DEV/testing/sandbox with sandbox mode enabled."
        )
    if (
        not settings.MIGRATION_DATABASE_URL
        or not settings.MIGRATION_DATABASE_URL.strip()
    ):
        raise RuntimeError(
            "Default account seeding requires an explicit MIGRATION_DATABASE_URL."
        )
    seed_engine = create_async_engine(
        settings.MIGRATION_DATABASE_URL.strip(), poolclass=NullPool, echo=False
    )
    try:
        session_factory = async_sessionmaker(bind=seed_engine, expire_on_commit=False)
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
    finally:
        await seed_engine.dispose()


async def seed_all() -> dict[str, object]:
    """Seed DEV role accounts and catalogues using the isolated administrative session."""
    async with seed_database_session() as db:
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
            name="SocionAI Platform Administration",
            org_type=OrgType.ENTERPRISE.value,
            primary_email="admin@socionai.example.com",
            created_by=users_by_email["admin@socionai.example.com"].id,
        )
        retail_org = await _get_or_create_org(
            db,
            name="SocionAI Demo Retail Group",
            org_type=OrgType.STANDARD.value,
            primary_email="owner@socionai.example.com",
            created_by=users_by_email["owner@socionai.example.com"].id,
        )
        agency_org = await _get_or_create_org(
            db,
            name="SocionAI Partner Agency",
            org_type=OrgType.AGENCY.value,
            primary_email="agency@socionai.example.com",
            created_by=users_by_email["agency@socionai.example.com"].id,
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
        from app.modules.analytics.catalog import ensure_catalog_seeded

        await ensure_catalog_seeded(db)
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
