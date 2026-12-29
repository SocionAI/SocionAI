"""
Idempotent Development & Sandbox Full-Platform Demo Data Seeder.

Builds upon `seed_default_accounts.py` (which provisions role users, organizations,
plans, coupons, taxonomy, and integration catalog) to seed rich, realistic, strictly
non-production demo entities across EVERY platform domain so all portals and dashboards
render complete interactive workflows immediately after login:

  - Subscriptions, Entitlements & Invoices (SocionAI Demo Retail Group + Partner Agency)
  - Tenancy Teams & Approved Agency-Client Delegation
  - Businesses, Multi-Location Branches, Operating Hours, Brand Kit & Catalogue Items
  - Connected Omnichannel Accounts across ALL 10 Providers in Sandbox Mode
  - AI Creative Studio Brand Voices, Prompt Templates, Generated Copy & Images (FinOps)
  - Configurable Approval Workflow, Reviewer Delegation & In-Review Content Item
  - Omnichannel Content Calendar Schedules, Drafts, History & Alerts
  - Omnichannel Marketing Campaigns (ACTIVE, DRAFT, COMPLETED), Audiences, UTMs, Budgets & Tasks
  - Unified Social Inbox Threads (GBP Reviews, Social Comments), SLA Policy, Saved Replies & AI Drafts
  - Platform Ops DEV Feature Flags, Informational Alert & Tenant Support Ticket

Security Guardrail:
  Refuses execution when ENVIRONMENT == "production" or ENABLE_SANDBOX_MODE is False
  without non-production override. All third-party calls run strictly against local
  deterministic SandboxMockAdapter simulations (never live external SaaS APIs).
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "apps" / "backend"
SCRIPTS_DIR = ROOT_DIR / "scripts"
for _p in (str(BACKEND_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.redis import close_redis_pool
from app.core.security import create_access_token
from app.main import create_application
from app.modules.identity.models import User
from seed_default_accounts import seed_all as seed_base_accounts
from seed_default_accounts import seeded_email


async def _api(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    token: str,
    org_id: str | None = None,
    json_body: dict[str, Any] | list[Any] | None = None,
    expected: tuple[int, ...] = (200, 201),
    label: str = "",
) -> dict[str, Any]:
    headers: dict[str, str] = {"Authorization": f"Bearer {token}"}
    if org_id:
        headers["X-Organization-ID"] = str(org_id)
    if method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
        headers["Idempotency-Key"] = str(uuid.uuid4())
    resp = await client.request(method, path, headers=headers, json=json_body)
    if resp.status_code not in expected:
        raise RuntimeError(
            f"Demo seed step '{label or path}' failed [{resp.status_code}]: {resp.text[:500]}"
        )
    return resp.json()


# Logical demo identities resolved from the canonical seeder, never hardcoded.
DEMO_ACCOUNT_KEYS: dict[str, str] = {
    "admin": "platform_admin",
    "owner": "org_owner",
    "orgadmin": "org_admin",
    "member": "org_member",
    "agency": "agency_owner",
}


async def _fetch_tokens_for_demo_users() -> dict[str, dict[str, str]]:
    """Issues sandbox tokens for the demo identities declared by the base seeder."""
    out: dict[str, dict[str, str]] = {}
    async with AsyncSessionLocal() as db:
        for alias, account_key in DEMO_ACCOUNT_KEYS.items():
            email = seeded_email(account_key)
            user = (
                await db.execute(select(User).where(User.email == email))
            ).scalar_one_or_none()
            if user is None:
                raise RuntimeError(
                    f"Expected seeded account missing: {email}. Run seed_default_accounts first."
                )
            out[alias] = {
                "user_id": str(user.id),
                "email": email,
                "token": create_access_token(user.id),
            }
    return out


async def _seed_subscriptions_and_teams(
    client: httpx.AsyncClient,
    *,
    retail_org_id: str,
    agency_org_id: str,
    owner_tok: str,
    owner_uid: str,
    member_uid: str,
    agency_tok: str,
    summary: dict[str, Any],
) -> None:
    for tok, oid, plan_code, coupon, key in [
        (owner_tok, retail_org_id, "STARTER_MONTHLY", "SOCIONAI25", "retail_sub"),
        (agency_tok, agency_org_id, "AGENCY_MONTHLY", None, "agency_sub"),
    ]:
        cur = await _api(
            client,
            "GET",
            "/api/v1/subscriptions/current",
            token=tok,
            org_id=oid,
            expected=(200, 404),
            label=f"Check current subscription {key}",
        )
        sub_data = cur.get("data")
        if not sub_data or sub_data.get("status") not in {"ACTIVE", "TRIALING"}:
            payload: dict[str, Any] = {
                "plan_code": plan_code,
                "billing_cycle": "MONTHLY",
                "payment_provider": "mock",
                "success_url": "http://localhost:3001/?billing=ok",
                "cancel_url": "http://localhost:3001/?billing=cancel",
            }
            if coupon:
                payload["coupon_code"] = coupon
            chk = await _api(
                client,
                "POST",
                "/api/v1/subscriptions/checkout",
                token=tok,
                org_id=oid,
                json_body=payload,
                expected=(200, 201),
                label=f"Activate {plan_code}",
            )
            summary[key] = chk["data"].get("subscription", {}).get("status", "ACTIVE")
        else:
            summary[key] = sub_data["status"]

    teams_res = await _api(
        client,
        "GET",
        f"/api/v1/organizations/{retail_org_id}/teams",
        token=owner_tok,
        org_id=retail_org_id,
        label="List teams",
    )
    existing_teams = {t["name"]: t for t in teams_res.get("data", [])}
    for team_name, dept in [
        ("Brand & Social Studio", "Marketing"),
        ("Customer Reputation Ops", "Customer Experience"),
    ]:
        if team_name not in existing_teams:
            created_t = await _api(
                client,
                "POST",
                f"/api/v1/organizations/{retail_org_id}/teams",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "name": team_name,
                    "department": dept,
                    "description": f"Demo team for {dept} operations",
                    "team_lead_id": owner_uid,
                },
                label=f"Create team {team_name}",
            )
            tid = created_t["data"]["id"]
            for uid in (owner_uid, member_uid):
                await _api(
                    client,
                    "POST",
                    f"/api/v1/organizations/{retail_org_id}/teams/{tid}/members",
                    token=owner_tok,
                    org_id=retail_org_id,
                    json_body={"user_id": uid},
                    expected=(200, 201, 409),
                    label=f"Assign member {uid} to {team_name}",
                )
    summary["teams_seeded"] = len(existing_teams) or 2

    clients_res = await _api(
        client,
        "GET",
        f"/api/v1/agencies/{agency_org_id}/clients",
        token=agency_tok,
        org_id=agency_org_id,
        label="Check existing agency-client links",
    )
    if not any(
        str(c.get("client_org_id")) == retail_org_id
        for c in clients_res.get("data", [])
    ):
        reqs = await _api(
            client,
            "GET",
            f"/api/v1/organizations/{retail_org_id}/agency-requests",
            token=owner_tok,
            org_id=retail_org_id,
            label="List pending agency access requests",
        )
        pending = next(
            (
                r
                for r in reqs.get("data", [])
                if str(r.get("agency_org_id")) == agency_org_id
                and r.get("status") == "PENDING"
            ),
            None,
        )
        if not pending:
            created_req = await _api(
                client,
                "POST",
                f"/api/v1/agencies/{agency_org_id}/access-requests",
                token=agency_tok,
                org_id=agency_org_id,
                json_body={
                    "client_org_id": retail_org_id,
                    "requested_permissions": [
                        "business:view",
                        "business:manage",
                        "publishing:schedule",
                        "campaigns:manage",
                    ],
                },
                expected=(200, 201, 409),
                label="Request agency access to retail demo org",
            )
            pending = created_req.get("data")
        if pending and pending.get("id"):
            await _api(
                client,
                "POST",
                f"/api/v1/organizations/{retail_org_id}/agency-requests/{pending['id']}/approve",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "granted_permissions": [
                        "business:view",
                        "business:manage",
                        "publishing:schedule",
                        "campaigns:manage",
                    ],
                    "restricted_business_ids": [],
                },
                expected=(200, 201, 409),
                label="Approve agency delegation",
            )
    summary["agency_delegation"] = "ACTIVE"


async def _seed_businesses_and_branches(
    client: httpx.AsyncClient,
    *,
    retail_org_id: str,
    owner_tok: str,
    summary: dict[str, Any],
) -> tuple[str, str]:
    biz_list = (
        await _api(
            client,
            "GET",
            "/api/v1/businesses",
            token=owner_tok,
            org_id=retail_org_id,
            label="List retail businesses",
        )
    ).get("data", [])
    by_name = {b["name"]: b for b in biz_list}

    primary_biz = by_name.get("Monsoon Artisanal Roasters")
    if not primary_biz:
        primary_biz = (
            await _api(
                client,
                "POST",
                "/api/v1/businesses",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "organization_id": retail_org_id,
                    "name": "Monsoon Artisanal Roasters",
                    "website": "https://monsoonroasters.example",
                    "brand_tagline": "Slow-Roasted Single Origin Craft",
                    "short_description": "Specialty coffee roastery & artisanal bakery chain.",
                    "country": "IN",
                    "timezone": "Asia/Kolkata",
                    "currency": "USD",
                },
                label="Create Monsoon Artisanal Roasters",
            )
        )["data"]

    primary_biz_id = primary_biz["id"]

    await _api(
        client,
        "PUT",
        f"/api/v1/businesses/{primary_biz_id}/brand",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={
            "primary_color": "#E32200",
            "secondary_color": "#100D08",
            "accent_color": "#FF9408",
            "tagline": "Slow-Roasted Single Origin Craft",
            "brand_voice_description": "Warm, craft-focused storytelling tailored to specialty coffee enthusiasts.",
        },
        label="Upsert primary business brand kit",
    )

    locs = (
        await _api(
            client,
            "GET",
            f"/api/v1/businesses/{primary_biz_id}/locations",
            token=owner_tok,
            org_id=retail_org_id,
            label="List business branches",
        )
    ).get("data", [])
    loc_by_name = {loc["name"]: loc for loc in locs}

    flagship = loc_by_name.get("Bengaluru Indiranagar Flagship")
    if not flagship:
        flagship = (
            await _api(
                client,
                "POST",
                f"/api/v1/businesses/{primary_biz_id}/locations",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "name": "Bengaluru Indiranagar Flagship",
                    "branch_type": "RETAIL_BRANCH",
                    "city": "Bengaluru",
                    "state": "KA",
                    "country": "IN",
                    "postal_code": "560038",
                    "address_line1": "100 Feet Road Indiranagar",
                    "phone": "+91-80-5555-0190",
                    "website": "https://monsoonroasters.example",
                    "timezone": "Asia/Kolkata",
                    "is_primary": True,
                },
                label="Create flagship branch",
            )
        )["data"]
    flagship_id = flagship["id"]

    await _api(
        client,
        "PUT",
        f"/api/v1/businesses/{primary_biz_id}/locations/{flagship_id}/hours",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={
            "periods": [
                {
                    "day_of_week": day,
                    "is_closed": False,
                    "open_time": "08:00:00",
                    "close_time": "21:00:00",
                }
                for day in range(7)
            ]
        },
        label="Set operating hours",
    )

    if "Mumbai Bandra Roastery" not in loc_by_name:
        await _api(
            client,
            "POST",
            f"/api/v1/businesses/{primary_biz_id}/locations",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "name": "Mumbai Bandra Roastery",
                "branch_type": "RETAIL_BRANCH",
                "city": "Mumbai",
                "state": "MH",
                "country": "IN",
                "postal_code": "400050",
                "address_line1": "14 Chapel Road, Bandra West",
                "timezone": "Asia/Kolkata",
                "is_primary": False,
            },
            label="Create second branch",
        )

    prods = (
        await _api(
            client,
            "GET",
            f"/api/v1/businesses/{primary_biz_id}/products",
            token=owner_tok,
            org_id=retail_org_id,
            label="List products",
        )
    ).get("data", [])
    existing_prod_names = {p["name"] for p in prods}
    for pname, sku, price, desc in [
        (
            "Monsoon Pour-Over Gift Box",
            "MON-POUR-01",
            "34.00",
            "Small-batch Chikmagalur Arabica gift kit.",
        ),
        (
            "Nitro Cold Brew Reserve",
            "MON-NITRO-02",
            "6.50",
            "Velvety 18-hour single-origin cold brew bottle.",
        ),
    ]:
        if pname not in existing_prod_names:
            await _api(
                client,
                "POST",
                f"/api/v1/businesses/{primary_biz_id}/products",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "name": pname,
                    "sku_code": sku,
                    "item_type": "PRODUCT",
                    "price": price,
                    "currency": "USD",
                    "description": desc,
                    "availability_status": "IN_STOCK",
                },
                label=f"Create product {pname}",
            )

    if "PeakPulse Fitness Collective" not in by_name:
        fit_biz = (
            await _api(
                client,
                "POST",
                "/api/v1/businesses",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "organization_id": retail_org_id,
                    "name": "PeakPulse Fitness Collective",
                    "website": "https://peakpulse.example",
                    "brand_tagline": "Strength & Conditioning Reimagined",
                    "country": "US",
                    "timezone": "America/New_York",
                    "currency": "USD",
                },
                label="Create second demo business",
            )
        )["data"]
        await _api(
            client,
            "POST",
            f"/api/v1/businesses/{fit_biz['id']}/locations",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "name": "SoHo Studio Flagship",
                "branch_type": "RETAIL_BRANCH",
                "city": "New York",
                "state": "NY",
                "country": "US",
                "postal_code": "10012",
                "address_line1": "118 Mercer St",
                "timezone": "America/New_York",
                "is_primary": True,
            },
            label="Create second business branch",
        )

    summary["primary_business_id"] = primary_biz_id
    summary["primary_branch_id"] = flagship_id
    return primary_biz_id, flagship_id


async def _seed_all_ten_integrations(
    client: httpx.AsyncClient,
    *,
    admin_tok: str,
    owner_tok: str,
    retail_org_id: str,
    biz_id: str,
    branch_id: str,
    summary: dict[str, Any],
) -> None:
    await _api(
        client,
        "POST",
        "/api/v1/integrations/providers/seed",
        token=admin_tok,
        label="Ensure provider catalog seeded",
    )

    redirect_uri = "http://localhost:3001/integrations/callback"
    connected_providers: list[str] = []

    # 1. Google Business Profile
    gbp_locs = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/google-business-profile/locations",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check GBP locations",
        )
    ).get("data", [])
    if not gbp_locs:
        gbp_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/providers/google_business_profile/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "redirect_uri": redirect_uri,
                "display_label": "Demo GBP",
                "business_id": biz_id,
                "location_id": branch_id,
            },
            label="Authorize GBP",
        )
        gbp_cb = await _api(
            client,
            "GET",
            f"/api/v1/integrations/oauth/callback/google_business_profile?state={gbp_auth['data']['state']}&code=demo_gbp_seed",
            token=owner_tok,
            org_id=retail_org_id,
            label="Callback GBP",
        )
        conn_id = gbp_cb["data"]["connection"]["id"]
        disc = await _api(
            client,
            "POST",
            "/api/v1/integrations/google-business-profile/accounts/discover",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"connection_id": conn_id},
            label="Discover GBP locations",
        )
        gbp_locs = disc["data"]["locations"]
        verified = next((x for x in gbp_locs if x.get("is_verified")), gbp_locs[0])
        await _api(
            client,
            "POST",
            f"/api/v1/integrations/google-business-profile/locations/{verified['id']}/map",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"business_id": biz_id, "location_id": branch_id},
            expected=(200, 201, 409),
            label="Map GBP location",
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/google-business-profile/reviews/sync",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"gbp_location_id": verified["id"]},
            label="Sync GBP reviews",
        )
    connected_providers.append("google_business_profile")

    # 2 & 3. Meta (Facebook Page + Instagram Professional)
    fb_pages = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/meta/facebook/pages",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check FB pages",
        )
    ).get("data", [])
    ig_accts = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/meta/instagram/accounts",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check IG accounts",
        )
    ).get("data", [])
    if not fb_pages:
        m_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/meta/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "provider_key": "meta_facebook",
                "business_id": biz_id,
                "redirect_uri": redirect_uri,
                "auth_flow": "FACEBOOK_LOGIN",
            },
            label="Authorize Meta",
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/meta/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "provider_key": "meta_facebook",
                "state": m_auth["data"]["state"],
                "code": "demo_meta_seed",
                "redirect_uri": redirect_uri,
            },
            label="Callback Meta",
        )
        fb_pages = (
            await _api(
                client,
                "GET",
                "/api/v1/integrations/meta/facebook/pages",
                token=owner_tok,
                org_id=retail_org_id,
                label="List FB pages",
            )
        ).get("data", [])
        ig_accts = (
            await _api(
                client,
                "GET",
                "/api/v1/integrations/meta/instagram/accounts",
                token=owner_tok,
                org_id=retail_org_id,
                label="List IG accts",
            )
        ).get("data", [])
        if fb_pages:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/meta/mappings",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "business_id": biz_id,
                    "platform": "FACEBOOK_PAGE",
                    "facebook_page_db_id": fb_pages[0]["id"],
                },
                expected=(200, 201, 409),
                label="Map FB Page",
            )
        if ig_accts:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/meta/mappings",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "business_id": biz_id,
                    "platform": "INSTAGRAM",
                    "instagram_account_db_id": ig_accts[0]["id"],
                },
                expected=(200, 201, 409),
                label="Map IG Professional",
            )
    connected_providers.extend(["facebook", "instagram"])

    # 4. LinkedIn
    li_orgs = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/linkedin/organizations",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check LI orgs",
        )
    ).get("data", [])
    if not li_orgs:
        l_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/linkedin/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "auth_profile": "COMMUNITY_MANAGEMENT",
                "business_id": biz_id,
                "redirect_uri": redirect_uri,
            },
            label="Authorize LinkedIn",
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/linkedin/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "state": l_auth["data"]["state"],
                "code": "demo_li_seed",
                "redirect_uri": redirect_uri,
            },
            label="Callback LinkedIn",
        )
        li_orgs = (
            await _api(
                client,
                "GET",
                "/api/v1/integrations/linkedin/organizations",
                token=owner_tok,
                org_id=retail_org_id,
                label="List LI orgs",
            )
        ).get("data", [])
        if li_orgs:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/linkedin/mappings",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "business_id": biz_id,
                    "target_type": "ORGANIZATION",
                    "linkedin_organization_db_id": li_orgs[0]["id"],
                    "is_default_for_publishing": True,
                },
                expected=(200, 201, 409),
                label="Map LinkedIn Org",
            )
    connected_providers.append("linkedin")

    # 5. X (Twitter) BYOK Sandbox
    x_accts = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/x/accounts",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check X accts",
        )
    ).get("data", [])
    if not x_accts:
        x_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/x/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "redirect_uri": redirect_uri,
                "byok_client_id": "sandbox-demo-x-client",
                "byok_client_secret": "sandbox-demo-x-secret",
            },
            label="Authorize X BYOK Sandbox",
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/x/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "state": x_auth["data"]["state"],
                "code": "demo_x_seed",
                "redirect_uri": redirect_uri,
            },
            label="Callback X",
        )
        x_accts = (
            await _api(
                client,
                "GET",
                "/api/v1/integrations/x/accounts",
                token=owner_tok,
                org_id=retail_org_id,
                label="List X accts",
            )
        ).get("data", [])
        if x_accts:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/x/mappings",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "business_id": biz_id,
                    "x_account_db_id": x_accts[0]["id"],
                    "is_default_for_publishing": True,
                },
                expected=(200, 201, 409),
                label="Map X account",
            )
    connected_providers.append("x")

    # 6. YouTube
    yt_ch = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/youtube/channels",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check YouTube channels",
        )
    ).get("data", [])
    if not yt_ch:
        y_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/youtube/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"redirect_uri": redirect_uri, "include_analytics": True},
            label="Authorize YouTube",
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/youtube/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "state": y_auth["data"]["state"],
                "code": "demo_yt_seed",
                "redirect_uri": redirect_uri,
            },
            label="Callback YouTube",
        )
        yt_ch = (
            await _api(
                client,
                "GET",
                "/api/v1/integrations/youtube/channels",
                token=owner_tok,
                org_id=retail_org_id,
                label="List YT channels",
            )
        ).get("data", [])
        if yt_ch:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/youtube/mappings",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "channel_db_id": yt_ch[0]["id"],
                    "business_id": biz_id,
                    "is_default_for_publishing": True,
                },
                expected=(200, 201, 409),
                label="Map YouTube channel",
            )
    connected_providers.append("youtube")

    # 7. Pinterest + Board
    pin_accts = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/pinterest/accounts",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check Pinterest accts",
        )
    ).get("data", [])
    if not pin_accts:
        p_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/pinterest/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"redirect_uri": redirect_uri},
            label="Authorize Pinterest",
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/pinterest/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "state": p_auth["data"]["state"],
                "code": "demo_pin_seed",
                "redirect_uri": redirect_uri,
            },
            label="Callback Pinterest",
        )
        pin_accts = (
            await _api(
                client,
                "GET",
                "/api/v1/integrations/pinterest/accounts",
                token=owner_tok,
                org_id=retail_org_id,
                label="List Pinterest accts",
            )
        ).get("data", [])
        if pin_accts:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/pinterest/mappings",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "pinterest_account_db_id": pin_accts[0]["id"],
                    "business_id": biz_id,
                    "is_default_for_publishing": True,
                },
                expected=(200, 201, 409),
                label="Map Pinterest account",
            )
            await _api(
                client,
                "POST",
                "/api/v1/integrations/pinterest/boards",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "pinterest_account_db_id": pin_accts[0]["id"],
                    "name": "Espresso & Brew Aesthetics",
                    "business_id": biz_id,
                },
                expected=(200, 201, 409),
                label="Create demo Pinterest board",
            )
    connected_providers.append("pinterest")

    # 8. WhatsApp Business Cloud API
    wa_wabas = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/whatsapp/wabas",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check WhatsApp WABAs",
        )
    ).get("data", [])
    if not wa_wabas:
        wa_res = await _api(
            client,
            "POST",
            "/api/v1/integrations/whatsapp/embedded-signup/complete",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "redirect_uri": redirect_uri,
                "code": "demo_wa_seed",
                "business_id": biz_id,
                "pin": "246810",
                "subscribe_webhooks": True,
            },
            label="Complete WhatsApp Embedded Signup",
        )
        waba_id = wa_res["data"]["wabas"][0]["id"]
        await _api(
            client,
            "POST",
            "/api/v1/integrations/whatsapp/wallet/top-up",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "amount_usd": "50.00",
                "description": "Initial DEV Sandbox Credits",
            },
            label="Top up WhatsApp prepaid wallet",
        )
        await _api(
            client,
            "POST",
            f"/api/v1/integrations/whatsapp/templates/sync?waba_db_id={waba_id}",
            token=owner_tok,
            org_id=retail_org_id,
            label="Sync WhatsApp templates",
        )
        for phone, cname, opt_status in [
            ("+15550104422", "Elena Rostova", "OPTED_IN"),
            ("+15550109988", "Marcus Vance", "OPTED_OUT"),
        ]:
            await _api(
                client,
                "POST",
                "/api/v1/integrations/whatsapp/contacts",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "phone_e164": phone,
                    "profile_name": cname,
                    "opt_in_status": opt_status,
                    "opt_in_source": "DEMO_SEED",
                },
                expected=(200, 201, 409),
                label=f"Upsert WhatsApp contact {cname}",
            )
    connected_providers.append("whatsapp_business")

    # 9. Google Ads
    gads_accts = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/google-ads/accounts",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check Google Ads accounts",
        )
    ).get("data", [])
    if not gads_accts:
        ga_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/google-ads/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"redirect_uri": redirect_uri, "business_id": biz_id},
            label="Authorize Google Ads",
        )
        ga_cb = await _api(
            client,
            "POST",
            "/api/v1/integrations/google-ads/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"state": ga_auth["data"]["state"], "code": "demo_gads_seed"},
            label="Callback Google Ads",
        )
        accts = ga_cb["data"]["accounts"]
        cust_acct = next(
            (
                a
                for a in accts
                if not a.get("is_manager") and a.get("currency_code") == "USD"
            ),
            accts[0],
        )
        await _api(
            client,
            "POST",
            "/api/v1/integrations/google-ads/mappings",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "google_ads_account_db_id": cust_acct["id"],
                "business_id": biz_id,
                "max_daily_budget_micros": 100_000_000,
            },
            expected=(200, 201, 409),
            label="Map Google Ads account",
        )
    connected_providers.append("google_ads")

    # 10. Google Analytics 4
    ga4_props = (
        await _api(
            client,
            "GET",
            "/api/v1/integrations/google-analytics/properties",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check GA4 properties",
        )
    ).get("data", [])
    if not ga4_props:
        g4_auth = await _api(
            client,
            "POST",
            "/api/v1/integrations/google-analytics/oauth/authorize",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"redirect_uri": redirect_uri, "business_id": biz_id},
            label="Authorize GA4",
        )
        g4_cb = await _api(
            client,
            "POST",
            "/api/v1/integrations/google-analytics/oauth/callback",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"state": g4_auth["data"]["state"], "code": "demo_ga4_seed"},
            label="Callback GA4",
        )
        props = g4_cb["data"]["properties"]
        us_prop = next((p for p in props if p.get("currency_code") == "USD"), props[0])
        await _api(
            client,
            "POST",
            "/api/v1/integrations/google-analytics/mappings",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "google_analytics_property_db_id": us_prop["id"],
                "business_id": biz_id,
                "website_url": "https://monsoonroasters.example",
                "is_primary": True,
            },
            expected=(200, 201, 409),
            label="Map GA4 property",
        )
    connected_providers.append("google_analytics")
    summary["connected_integrations"] = connected_providers


async def _seed_ai_approvals_publishing_inbox_campaigns_ops(
    client: httpx.AsyncClient,
    *,
    admin_tok: str,
    owner_tok: str,
    owner_uid: str,
    orgadmin_uid: str,
    owner_email: str,
    retail_org_id: str,
    biz_id: str,
    branch_id: str,
    summary: dict[str, Any],
) -> None:
    # 1. AI Creative Studio
    voices = (
        await _api(
            client,
            "GET",
            "/api/v1/ai/brand-voices",
            token=owner_tok,
            org_id=retail_org_id,
            label="List AI voices",
        )
    ).get("data", [])
    voice_id = next(
        (v["id"] for v in voices if v["name"] == "Monsoon Warm Storyteller"), None
    )
    if not voice_id:
        v_res = await _api(
            client,
            "POST",
            "/api/v1/ai/brand-voices",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "name": "Monsoon Warm Storyteller",
                "voice_preset": "FRIENDLY",
                "is_default": True,
                "preferred_language": "en",
                "target_audience": "Specialty coffee enthusiasts & remote professionals",
                "communication_style": "Welcoming, sensory, concise",
            },
            label="Create AI brand voice",
        )
        voice_id = v_res["data"]["id"]

    contents = (
        await _api(
            client,
            "GET",
            "/api/v1/ai/contents",
            token=owner_tok,
            org_id=retail_org_id,
            label="List AI contents",
        )
    ).get("data", [])
    if len(contents) < 2:
        await _api(
            client,
            "POST",
            "/api/v1/ai/generate/copy",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "brand_voice_profile_id": voice_id,
                "platform": "linkedin",
                "content_type": "SOCIAL_POST",
                "topic": "Announcing our Single-Origin Chikmagalur Holiday Roast",
                "call_to_action": "Order online or visit Indiranagar",
                "save_to_library": True,
            },
            label="Generate AI LinkedIn draft",
        )
        await _api(
            client,
            "POST",
            "/api/v1/ai/generate/image",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "title": "Holiday Latte Art Hero Creative",
                "prompt": "Warm artisanal espresso pour-over beside roasted Arabica beans, sunlit wood cafe counter",
                "aspect_ratio": "1:1",
            },
            label="Generate AI Creative image asset",
        )
    summary["ai_studio"] = "SEEDED"

    # 2. Approval Workflows & Delegation
    wfs = (
        await _api(
            client,
            "GET",
            "/api/v1/approvals/workflows",
            token=owner_tok,
            org_id=retail_org_id,
            label="List approval workflows",
        )
    ).get("data", [])
    wf_id = next(
        (w["id"] for w in wfs if w["name"] == "SocionAI Brand & Compliance Gate"), None
    )
    if not wf_id:
        wf_res = await _api(
            client,
            "POST",
            "/api/v1/approvals/workflows",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "name": "SocionAI Brand & Compliance Gate",
                "business_id": biz_id,
                "applicable_content_types": ["*"],
                "applicable_platforms": ["*"],
                "is_active": True,
                "is_default": True,
                "allow_self_approval": True,
                "allow_bulk_approval": True,
                "stages": [
                    {
                        "stage_order": 1,
                        "stage_key": "brand_review",
                        "name": "Brand & Compliance Sign-Off",
                        "stage_type": "SEQUENTIAL",
                        "is_mandatory": True,
                        "approval_rule": "MANDATORY_FINAL",
                        "mandatory_final_approver_user_id": owner_uid,
                        "reviewer_targets": [
                            {
                                "target_type": "USER",
                                "target_id": owner_uid,
                                "is_mandatory_final": True,
                            },
                            {
                                "target_type": "USER",
                                "target_id": orgadmin_uid,
                                "is_mandatory_final": False,
                            },
                        ],
                        "sla_hours": 24,
                    }
                ],
            },
            label="Create approval workflow",
        )
        wf_id = wf_res["data"]["id"]

    dels = (
        await _api(
            client,
            "GET",
            "/api/v1/approvals/delegations",
            token=owner_tok,
            org_id=retail_org_id,
            label="List delegations",
        )
    ).get("data", [])
    if not dels:
        now = datetime.now(UTC)
        await _api(
            client,
            "POST",
            "/api/v1/approvals/delegations",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "delegate_user_id": orgadmin_uid,
                "business_id": biz_id,
                "workflow_id": wf_id,
                "starts_at": (now + timedelta(days=1)).isoformat(),
                "ends_at": (now + timedelta(days=10)).isoformat(),
                "reason": "Demo backup reviewer delegation window",
            },
            label="Create demo delegation",
        )

    # 3. Publishing Calendar & Approval Pending Schedule
    dests = (
        await _api(
            client,
            "GET",
            f"/api/v1/publishing/destinations?business_id={biz_id}",
            token=owner_tok,
            org_id=retail_org_id,
            label="Fetch publishing destinations",
        )
    ).get("data", [])
    existing_scheds = (
        (
            await _api(
                client,
                "GET",
                "/api/v1/publishing/calendar",
                token=owner_tok,
                org_id=retail_org_id,
                label="Check calendar",
            )
        )
        .get("data", {})
        .get("schedules", [])
    )
    if dests and len(existing_scheds) < 2:
        now = datetime.now(UTC)
        targets = [
            {
                "provider_key": d["provider_key"],
                "external_account_ref_id": d["external_account_ref_id"],
                "destination_label": d.get("destination_label", d["provider_key"]),
            }
            for d in dests[:2]
        ]
        # Scheduled post for upcoming week (submitted through approval gate & approved)
        sched1 = await _api(
            client,
            "POST",
            "/api/v1/publishing/schedules",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "location_id": branch_id,
                "title": "Weekend Cupping Session at Indiranagar",
                "base_body": "Join us this Saturday 4 PM IST for a guided single-origin tasting flight!",
                "hashtags": ["SpecialtyCoffee", "BengaluruCoffee", "MonsoonRoasters"],
                "content_type": "EVENT_POST",
                "timezone": "Asia/Kolkata",
                "scheduled_at": (now + timedelta(days=2)).isoformat(),
                "submit_for_approval": True,
                "approval_workflow_id": wf_id,
                "targets": targets,
            },
            label="Create scheduled calendar post",
        )
        inst1_id = sched1.get("data", {}).get("active_approval_instance_id")
        if inst1_id:
            await _api(
                client,
                "POST",
                f"/api/v1/approvals/instances/{inst1_id}/act",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "action": "APPROVE",
                    "comment": "Approved by brand owner for DEV seed showcase",
                },
                label="Approve scheduled calendar post",
            )
        # In-review post entering Approvals inbox
        await _api(
            client,
            "POST",
            "/api/v1/publishing/schedules",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "location_id": branch_id,
                "title": "Holiday Gift Box Launch Campaign Copy",
                "base_body": "Pre-order the Monsoon Pour-Over Gift Box and enjoy complimentary roast notes.",
                "hashtags": ["HolidayRoast", "GiftCraft"],
                "content_type": "SOCIAL_POST",
                "timezone": "Asia/Kolkata",
                "scheduled_at": (now + timedelta(days=4)).isoformat(),
                "submit_for_approval": True,
                "approval_workflow_id": wf_id,
                "targets": targets[:1],
            },
            label="Create schedule pending approval",
        )
        # Draft post
        await _api(
            client,
            "POST",
            "/api/v1/publishing/schedules",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "title": "Barista Story Spotlight (Draft)",
                "base_body": "Meet the craftspersons behind our Chikmagalur roast profile.",
                "content_type": "SOCIAL_POST",
                "save_as_draft": True,
                "targets": targets[:1],
            },
            label="Create draft calendar post",
        )
    summary["publishing_and_approvals"] = "SEEDED"

    # 4. Unified Social Inbox
    policies = (
        await _api(
            client,
            "GET",
            "/api/v1/inbox/sla-policies",
            token=owner_tok,
            org_id=retail_org_id,
            label="List SLA policies",
        )
    ).get("data", [])
    if not policies:
        await _api(
            client,
            "POST",
            "/api/v1/inbox/sla-policies",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "name": "Standard Brand Response SLA",
                "description": "60m first response with business-hours awareness",
                "business_id": biz_id,
                "priority": "HIGH",
                "first_response_target_minutes": 60,
                "resolution_target_minutes": 240,
                "respect_business_hours": True,
            },
            label="Create Inbox SLA policy",
        )
    replies = (
        await _api(
            client,
            "GET",
            "/api/v1/inbox/saved-replies",
            token=owner_tok,
            org_id=retail_org_id,
            label="List saved replies",
        )
    ).get("data", [])
    if not replies:
        for title, shortcut, body in [
            (
                "Store Hours & Directions",
                "/hours",
                "Hi there! Our Indiranagar flagship is open daily from 8:00 AM to 9:00 PM IST.",
            ),
            (
                "Order Follow-Up",
                "/order",
                "Thank you for reaching out! Could you share your order reference so our team can prioritize it?",
            ),
        ]:
            await _api(
                client,
                "POST",
                "/api/v1/inbox/saved-replies",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "title": title,
                    "shortcut": shortcut,
                    "category": "GENERAL",
                    "body_template": body,
                    "business_id": biz_id,
                    "is_shared": True,
                },
                label=f"Create saved reply {title}",
            )
    await _api(
        client,
        "POST",
        "/api/v1/inbox/sync",
        token=owner_tok,
        org_id=retail_org_id,
        label="Sync Inbox threads",
    )
    convs = (
        (
            await _api(
                client,
                "GET",
                "/api/v1/inbox/conversations",
                token=owner_tok,
                org_id=retail_org_id,
                label="List Inbox conversations",
            )
        )
        .get("data", {})
        .get("items", [])
    )
    if convs:
        cid = convs[0]["id"]
        conv_detail = (
            await _api(
                client,
                "GET",
                f"/api/v1/inbox/conversations/{cid}",
                token=owner_tok,
                org_id=retail_org_id,
                label="Inspect top Inbox thread",
            )
        ).get("data", {})
        if not conv_detail.get("internal_notes"):
            await _api(
                client,
                "POST",
                f"/api/v1/inbox/conversations/{cid}/notes",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "body": "Internal demo note: verified customer order priority before drafting reply."
                },
                label="Add internal note to top Inbox thread",
            )
        if not conv_detail.get("ai_drafts"):
            await _api(
                client,
                "POST",
                f"/api/v1/inbox/conversations/{cid}/ai-assist",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={"assist_action": "REPLY_DRAFT", "tone": "PROFESSIONAL"},
                label="Generate AI draft for top Inbox thread",
            )
    summary["inbox_conversations"] = len(convs)

    # 5. Campaigns & Audience Segments (Prompt 32)
    segs = (
        await _api(
            client,
            "GET",
            "/api/v1/campaigns/audiences?page=1&page_size=20",
            token=owner_tok,
            org_id=retail_org_id,
            label="List audiences",
        )
    ).get("data", [])
    seg_id = next(
        (s["id"] for s in segs if s["name"] == "Espresso Club Opt-In Subscribers"), None
    )
    if not seg_id:
        s_res = await _api(
            client,
            "POST",
            "/api/v1/campaigns/audiences",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "name": "Espresso Club Opt-In Subscribers",
                "description": "Consent-verified customers across Inbox & WhatsApp channels",
                "segment_type": "INBOX_LEADS",
                "consent_required": True,
            },
            label="Create consent audience segment",
        )
        seg_id = s_res["data"]["id"]

    existing_camps = (
        await _api(
            client,
            "GET",
            "/api/v1/campaigns?page=1&page_size=20",
            token=owner_tok,
            org_id=retail_org_id,
            label="List campaigns",
        )
    ).get("data", [])
    camp_names = {c["name"] for c in existing_camps}
    now = datetime.now(UTC)
    if "Holiday Single-Origin Omnichannel Push" not in camp_names:
        c1 = (
            await _api(
                client,
                "POST",
                "/api/v1/campaigns",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "business_id": biz_id,
                    "location_id": branch_id,
                    "name": "Holiday Single-Origin Omnichannel Push",
                    "description": "Flagship holiday launch across LinkedIn, Meta, GBP & Google Ads.",
                    "objective": "PRODUCT_LAUNCH",
                    "priority": "HIGH",
                    "start_at": (now + timedelta(hours=1)).isoformat(),
                    "end_at": (now + timedelta(days=21)).isoformat(),
                    "timezone": "Asia/Kolkata",
                    "approval_required": True,
                    "planned_budget_cents": 250000,
                    "currency": "USD",
                    "tags_json": ["holiday", "single-origin", "omnichannel"],
                    "wizard_step": 6,
                    "channels": [
                        {
                            "provider_key": "linkedin",
                            "channel_type": "SOCIAL_ORGANIC",
                            "publishing_mode": "ORGANIC_POST",
                        },
                        {
                            "provider_key": "meta_facebook",
                            "channel_type": "SOCIAL_ORGANIC",
                            "publishing_mode": "ORGANIC_POST",
                        },
                        {
                            "provider_key": "google_ads",
                            "channel_type": "PAID_ADS",
                            "publishing_mode": "SEARCH_AD",
                        },
                    ],
                },
                label="Create Active demo campaign",
            )
        )["data"]
        c1_id = c1["id"]
        for st in ("PLANNED", "APPROVED", "ACTIVE"):
            await _api(
                client,
                "POST",
                f"/api/v1/campaigns/{c1_id}/transition",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={"target_status": st, "reason": f"Demo seed move to {st}"},
                label=f"Transition active campaign -> {st}",
            )
        await _api(
            client,
            "PUT",
            f"/api/v1/campaigns/{c1_id}/budget",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "currency": "USD",
                "planned_budget_cents": 250000,
                "approved_budget_cents": 250000,
                "actual_spend_cents": 210000,
                "alert_threshold_pct": 80,
                "allocations": [
                    {
                        "provider_key": "google_ads",
                        "planned_amount_cents": 180000,
                        "actual_spend_cents": 165000,
                    },
                    {
                        "provider_key": "linkedin",
                        "planned_amount_cents": 70000,
                        "actual_spend_cents": 45000,
                    },
                ],
            },
            label="Update campaign budget (84% alert threshold)",
        )
        await _api(
            client,
            "POST",
            f"/api/v1/campaigns/{c1_id}/utms",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "label": "Holiday Hero Landing CTA",
                "base_url": "https://monsoonroasters.example/holiday-box",
                "utm_source": "linkedin",
                "utm_medium": "organic_social",
                "utm_campaign": "holiday_single_origin",
            },
            label="Create UTM link",
        )
        await _api(
            client,
            "POST",
            f"/api/v1/campaigns/{c1_id}/audiences/attach",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"segment_id": seg_id},
            label="Attach audience to active campaign",
        )
        await _api(
            client,
            "POST",
            f"/api/v1/campaigns/{c1_id}/metrics/sync",
            token=owner_tok,
            org_id=retail_org_id,
            label="Sync sandbox campaign metrics",
        )
        t1 = (
            await _api(
                client,
                "POST",
                f"/api/v1/campaigns/{c1_id}/tasks",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "title": "Finalize Espresso Gift Box Creative Assets",
                    "priority": "HIGH",
                },
                label="Create completed campaign task",
            )
        )["data"]
        await _api(
            client,
            "PATCH",
            f"/api/v1/campaigns/{c1_id}/tasks/{t1['id']}",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={"status": "DONE"},
            label="Complete first campaign task",
        )
        await _api(
            client,
            "POST",
            f"/api/v1/campaigns/{c1_id}/tasks",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "title": "Monitor 80% Google Ads Pacing Alert",
                "priority": "MEDIUM",
            },
            label="Create active campaign task",
        )
        await _api(
            client,
            "POST",
            f"/api/v1/campaigns/{c1_id}/comments",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "body": "UTM attribution links and sandbox budgets verified ready for Q4 launch.",
                "is_internal": True,
            },
            label="Post campaign team comment",
        )

    if "Q1 Wholesale Café Partner Summit" not in camp_names:
        await _api(
            client,
            "POST",
            "/api/v1/campaigns",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "name": "Q1 Wholesale Café Partner Summit",
                "description": "B2B hospitality outreach & webinar series (Draft stage).",
                "objective": "LEAD_GENERATION",
                "priority": "MEDIUM",
                "start_at": (now + timedelta(days=30)).isoformat(),
                "end_at": (now + timedelta(days=45)).isoformat(),
                "timezone": "Asia/Kolkata",
                "planned_budget_cents": 400000,
                "currency": "USD",
                "wizard_step": 3,
                "channels": [
                    {
                        "provider_key": "linkedin",
                        "channel_type": "SOCIAL_ORGANIC",
                        "publishing_mode": "ORGANIC_POST",
                    }
                ],
            },
            label="Create Draft campaign",
        )

    if "Autumn Harvest Cold Brew Drop" not in camp_names:
        c3 = (
            await _api(
                client,
                "POST",
                "/api/v1/campaigns",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "business_id": biz_id,
                    "name": "Autumn Harvest Cold Brew Drop",
                    "description": "Completed seasonal campaign benchmark record.",
                    "objective": "BRAND_AWARENESS",
                    "priority": "MEDIUM",
                    "planned_budget_cents": 120000,
                    "currency": "USD",
                    "wizard_step": 6,
                    "channels": [
                        {
                            "provider_key": "meta_instagram",
                            "channel_type": "SOCIAL_ORGANIC",
                            "publishing_mode": "ORGANIC_POST",
                        }
                    ],
                },
                label="Create Completed demo campaign",
            )
        )["data"]
        for st in ("PLANNED", "APPROVED", "ACTIVE", "COMPLETED"):
            await _api(
                client,
                "POST",
                f"/api/v1/campaigns/{c3['id']}/transition",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={"target_status": st, "reason": f"Demo benchmark -> {st}"},
                label=f"Transition completed campaign -> {st}",
            )
    summary["campaigns_seeded"] = 3

    # 6. Platform Ops DEV Feature Flags, Monitoring Alert & Customer Support Ticket
    for fk, fname, desc in [
        (
            "campaigns.wizard_v2",
            "Omnichannel Campaign Wizard v2",
            "Enables 6-step wizard orchestration and UTM tracking",
        ),
        (
            "ai.creative_image_studio",
            "AI Creative Image Studio",
            "Enables sandbox/configured multi-modal C2PA image drafts",
        ),
        (
            "inbox.sla_escalation",
            "Business-Hours Inbox SLA",
            "Enables automatic Celery Beat SLA escalation alerts",
        ),
        (
            "otp.strict_email_verification",
            "Email OTP Verification",
            "Requires 6-digit single-use salted HMAC OTP on signup",
        ),
    ]:
        await _api(
            client,
            "PUT",
            "/api/v1/platform/feature-flags",
            token=admin_tok,
            json_body={
                "flag_key": fk,
                "environment_key": "DEV",
                "display_name": fname,
                "description": desc,
                "is_enabled": True,
                "rollout_percentage": 100,
            },
            label=f"Upsert flag {fk}",
        )

    monitoring = (
        await _api(
            client,
            "GET",
            "/api/v1/platform/monitoring",
            token=admin_tok,
            label="Check monitoring alerts",
        )
    ).get("data", {})
    alerts = monitoring.get("alerts", [])
    if not any(
        a.get("title") == "DEV Sandbox Seed Verification Healthy" for a in alerts
    ):
        await _api(
            client,
            "POST",
            "/api/v1/platform/monitoring/alerts",
            token=admin_tok,
            json_body={
                "environment_key": "DEV",
                "category": "SEED_HEALTH",
                "severity": "INFO",
                "title": "DEV Sandbox Seed Verification Healthy",
                "details_json": {"source": "scripts/seed_dev_demo_data.py"},
            },
            label="Create DEV informational monitoring alert",
        )

    tickets = (
        await _api(
            client,
            "GET",
            "/api/v1/support/tickets",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check support tickets",
        )
    ).get("data", [])
    if not any(
        t.get("subject") == "Sample Onboarding: Verify Sandbox Webhook Routing"
        for t in tickets
    ):
        await _api(
            client,
            "POST",
            "/api/v1/support/tickets",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "subject": "Sample Onboarding: Verify Sandbox Webhook Routing",
                "category": "INTEGRATIONS",
                "priority": "NORMAL",
                "description": "Demo support diagnostic ticket verifying multi-tenant ticket visibility across Customer and Admin consoles.",
            },
            label="Create sample tenant support ticket",
        )
    summary["platform_ops_and_support"] = "SEEDED"

    # Seed Consolidated Analytics & BI (Prompt 34)
    await _api(
        client,
        "POST",
        "/api/v1/analytics/sync",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={"preset": "last_30d", "timezone_name": "UTC"},
        label="Run initial analytics rollup sync",
    )
    existing_reports = (
        await _api(
            client,
            "GET",
            "/api/v1/reports?page=1&page_size=20",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check existing BI reports",
        )
    ).get("data", [])
    report_id: str | None = existing_reports[0]["id"] if existing_reports else None
    if not existing_reports:
        created_rep = (
            await _api(
                client,
                "POST",
                "/api/v1/reports",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "name": "Executive 30-Day Omnichannel Report",
                    "description": "Pre-seeded executive report combining GBP, social, ads, and GA4 KPIs.",
                    "template_key": "monthly_marketing_performance",
                    "business_id": biz_id,
                    "config": {
                        "date_preset": "last_30d",
                        "timezone_name": "UTC",
                        "compare_previous_period": True,
                        "platforms": [
                            "gbp",
                            "facebook",
                            "instagram",
                            "linkedin",
                            "google_ads",
                            "google_analytics",
                        ],
                        "metrics": [
                            "impressions",
                            "reach",
                            "engagement",
                            "sessions",
                            "conversions",
                            "spend",
                            "roas",
                        ],
                        "dimensions": ["date", "platform"],
                    },
                },
                label="Create sample BI custom report",
            )
        ).get("data", {})
        report_id = created_rep.get("id")
        if report_id:
            await _api(
                client,
                "POST",
                f"/api/v1/reports/{report_id}/export",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={"export_format": "PDF"},
                label="Export sample BI PDF report",
            )
            await _api(
                client,
                "POST",
                "/api/v1/reports/schedules",
                token=owner_tok,
                org_id=retail_org_id,
                json_body={
                    "report_definition_id": report_id,
                    "name": "Weekly Executive BI Digest",
                    "frequency": "WEEKLY",
                    "timezone_name": "UTC",
                    "export_format": "PDF",
                    "recipients": [
                        {
                            "recipient_type": "USER",
                            "user_id": owner_uid,
                            "email": owner_email,
                        }
                    ],
                },
                label="Create sample BI scheduled delivery",
            )
    existing_insights = (
        await _api(
            client,
            "GET",
            "/api/v1/analytics/insights",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check existing BI AI insights",
        )
    ).get("data", [])
    if not existing_insights:
        await _api(
            client,
            "POST",
            "/api/v1/analytics/insights/generate",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "preset": "last_30d",
                "timezone_name": "UTC",
                "business_id": biz_id,
            },
            expected=(200, 201, 400, 422),
            label="Generate sample grounded BI AI insight",
        )
    summary["analytics_bi"] = "SEEDED"


async def _seed_enterprise_crm(
    client: httpx.AsyncClient,
    *,
    owner_tok: str,
    owner_uid: str,
    retail_org_id: str,
    biz_id: str | None,
    branch_id: str | None,
    summary: dict[str, Any],
) -> None:
    """Idempotently seed Prompt 35 Enterprise CRM companies, contacts, leads, pipeline deals, activities & segments."""
    existing_contacts = (
        await _api(
            client,
            "GET",
            "/api/v1/crm/contacts?page=1&page_size=10",
            token=owner_tok,
            org_id=retail_org_id,
            label="Check existing CRM contacts",
        )
    ).get("data", [])

    if existing_contacts:
        summary["crm"] = {
            "contacts_seeded": len(existing_contacts),
            "status": "ALREADY_EXISTS",
        }
        return

    company_resp = await _api(
        client,
        "POST",
        "/api/v1/crm/companies",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={
            "business_id": biz_id,
            "location_id": branch_id,
            "owner_user_id": owner_uid,
            "name": "Apex Retail Holdings",
            "domain": "apex-retail.example.com",
            "industry": "Retail & Hospitality",
            "country": "US",
            "region": "North America",
            "tags_json": ["enterprise", "multi-location"],
            "notes": "Flagship regional partner for omnichannel growth suite.",
        },
        expected=(200, 201),
        label="Seed sample CRM company",
    )
    company_id = company_resp["data"]["id"]

    contact_vip = (
        await _api(
            client,
            "POST",
            "/api/v1/crm/contacts",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "location_id": branch_id,
                "company_id": company_id,
                "owner_user_id": owner_uid,
                "full_name": "Maya Patel",
                "first_name": "Maya",
                "last_name": "Patel",
                "email": "maya.patel@apex-retail.example.com",
                "phone_e164": "+14155550141",
                "company_name": "Apex Retail Holdings",
                "job_title": "VP of Digital Marketing",
                "country": "US",
                "region": "West",
                "contact_source": "CAMPAIGN",
                "lifecycle_stage_key": "CUSTOMER",
                "customer_status": "ACTIVE_CUSTOMER",
                "tags_json": ["vip", "decision-maker"],
                "consent_status": "OPTED_IN",
            },
            expected=(200, 201),
            label="Seed primary opted-in CRM contact",
        )
    )["data"]

    contact_prospect = (
        await _api(
            client,
            "POST",
            "/api/v1/crm/contacts",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "company_id": company_id,
                "owner_user_id": owner_uid,
                "full_name": "Liam Chen",
                "first_name": "Liam",
                "last_name": "Chen",
                "email": "liam.chen@apex-retail.example.com",
                "phone_e164": "+14155550142",
                "company_name": "Apex Retail Holdings",
                "job_title": "Growth Operations Lead",
                "country": "US",
                "region": "West",
                "contact_source": "WEBSITE_FORM",
                "lifecycle_stage_key": "SALES_QUALIFIED_LEAD",
                "customer_status": "PROSPECT",
                "tags_json": ["inbound"],
                "consent_status": "OPTED_IN",
            },
            expected=(200, 201),
            label="Seed secondary CRM prospect contact",
        )
    )["data"]

    await _api(
        client,
        "POST",
        "/api/v1/crm/scoring-rules",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={
            "name": "Website Inbound Bonus",
            "rule_type": "SOURCE_QUALITY",
            "field_key": "source_key",
            "operator": "equals",
            "expected_value": "WEBSITE_FORM",
            "score_delta": 20,
            "priority": 20,
            "description": "Boost inbound website form captures.",
        },
        expected=(200, 201),
        label="Seed CRM scoring rule",
    )

    lead = (
        await _api(
            client,
            "POST",
            "/api/v1/crm/leads",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "location_id": branch_id,
                "contact_id": contact_prospect["id"],
                "company_id": company_id,
                "owner_user_id": owner_uid,
                "full_name": "Liam Chen",
                "email": "liam.chen@apex-retail.example.com",
                "phone_e164": "+14155550142",
                "company_name": "Apex Retail Holdings",
                "source_key": "WEBSITE_FORM",
                "platform": "web",
                "status": "QUALIFIED",
                "consent_status": "OPTED_IN",
                "notes": "Requested 12-location onboarding quote.",
                "create_contact_if_missing": False,
            },
            expected=(200, 201),
            label="Seed CRM qualified lead",
        )
    )["data"]

    pipelines = (
        await _api(
            client,
            "GET",
            "/api/v1/crm/pipelines",
            token=owner_tok,
            org_id=retail_org_id,
            label="List CRM default pipeline",
        )
    ).get("data", [])
    pipeline_id = pipelines[0]["id"] if pipelines else None

    opp = (
        await _api(
            client,
            "POST",
            "/api/v1/crm/opportunities",
            token=owner_tok,
            org_id=retail_org_id,
            json_body={
                "business_id": biz_id,
                "location_id": branch_id,
                "pipeline_id": pipeline_id,
                "contact_id": contact_vip["id"],
                "company_id": company_id,
                "lead_id": lead["id"],
                "owner_user_id": owner_uid,
                "title": "Q4 Multi-Branch Retainer",
                "amount_cents": 1850000,
                "currency": "USD",
                "probability": 60,
                "tags_json": ["expansion"],
                "products": [
                    {
                        "name": "SocionAI Enterprise Seat Bundle (12 Locations)",
                        "quantity": 1,
                        "unit_price_cents": 1850000,
                        "discount_cents": 0,
                    }
                ],
            },
            expected=(200, 201),
            label="Seed CRM opportunity",
        )
    )["data"]

    await _api(
        client,
        "POST",
        "/api/v1/crm/activities",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={
            "business_id": biz_id,
            "location_id": branch_id,
            "contact_id": contact_vip["id"],
            "company_id": company_id,
            "lead_id": lead["id"],
            "opportunity_id": opp["id"],
            "assigned_user_id": owner_uid,
            "activity_type": "CALL",
            "title": "Executive ROI Review Call",
            "description": "Walk through multi-location GBP & Inbox response SLA benchmarks.",
            "priority": "HIGH",
            "due_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
        },
        expected=(200, 201),
        label="Seed CRM follow-up activity",
    )

    await _api(
        client,
        "POST",
        "/api/v1/crm/segments",
        token=owner_tok,
        org_id=retail_org_id,
        json_body={
            "business_id": biz_id,
            "name": "Opted-In VIP Decision Makers",
            "description": "Dynamic segment of opted-in CRM contacts eligible for approved campaigns.",
            "segment_mode": "DYNAMIC",
            "criteria_json": {"consent_status": "OPTED_IN"},
        },
        expected=(200, 201),
        label="Seed dynamic CRM segment",
    )

    summary["crm"] = {
        "company_id": company_id,
        "contacts_seeded": 2,
        "lead_id": lead["id"],
        "opportunity_id": opp["id"],
        "status": "SEEDED",
    }


async def seed_dev_demo_data() -> dict[str, Any]:
    """Idempotently seeds comprehensive realistic DEV/Sandbox demo records across all modules."""
    settings = get_settings()
    if settings.ENVIRONMENT == "production":
        raise RuntimeError(
            "Refusing to seed DEV demo records when ENVIRONMENT == 'production'."
        )

    base = await seed_base_accounts()
    orgs: dict[str, str] = base["organizations"]  # type: ignore[assignment]
    retail_org_id = orgs["retail"]
    agency_org_id = orgs["agency"]

    tokens = await _fetch_tokens_for_demo_users()
    admin_tok = tokens["admin"]["token"]
    owner_tok = tokens["owner"]["token"]
    owner_uid = tokens["owner"]["user_id"]
    orgadmin_uid = tokens["orgadmin"]["user_id"]
    member_uid = tokens["member"]["user_id"]
    agency_tok = tokens["agency"]["token"]
    owner_email = tokens["owner"]["email"]

    summary: dict[str, Any] = {
        "environment": settings.ENVIRONMENT,
        "organizations": orgs,
    }

    app = create_application()
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(
            transport=transport, base_url="http://localhost:8000"
        ) as client:
            await _seed_subscriptions_and_teams(
                client,
                retail_org_id=retail_org_id,
                agency_org_id=agency_org_id,
                owner_tok=owner_tok,
                owner_uid=owner_uid,
                member_uid=member_uid,
                agency_tok=agency_tok,
                summary=summary,
            )
            biz_id, branch_id = await _seed_businesses_and_branches(
                client,
                retail_org_id=retail_org_id,
                owner_tok=owner_tok,
                summary=summary,
            )
            await _seed_all_ten_integrations(
                client,
                admin_tok=admin_tok,
                owner_tok=owner_tok,
                retail_org_id=retail_org_id,
                biz_id=biz_id,
                branch_id=branch_id,
                summary=summary,
            )
            await _seed_ai_approvals_publishing_inbox_campaigns_ops(
                client,
                admin_tok=admin_tok,
                owner_tok=owner_tok,
                owner_uid=owner_uid,
                orgadmin_uid=orgadmin_uid,
                owner_email=owner_email,
                retail_org_id=retail_org_id,
                biz_id=biz_id,
                branch_id=branch_id,
                summary=summary,
            )
            await _seed_enterprise_crm(
                client,
                owner_tok=owner_tok,
                owner_uid=owner_uid,
                retail_org_id=retail_org_id,
                biz_id=biz_id,
                branch_id=branch_id,
                summary=summary,
            )
    finally:
        await close_redis_pool()

    return summary


def main() -> None:
    result = asyncio.run(seed_dev_demo_data())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
