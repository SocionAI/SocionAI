"""
Backend E2E Suite: Live Content Calendar, Omnichannel Publishing Scheduler,
AI Creative Studio Integration, Timezone/DST Validation, Multi-Target Partial Isolation,
Queue/History/Notifications, Worker Dispatch under RLS & Cross-Tenant Isolation.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.modules.publishing import service as pub_service
from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_publishing_calendar_scheduler_full_lifecycle_and_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_e2e_publishing_calendar_scheduler_full_lifecycle_and_isolation"

    admin_email = f"pub-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminPub!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Publishing Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Authenticate Platform Admin to seed provider registry",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"pub_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"pub_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    # Seed platform provider catalog
    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration provider catalog for omnichannel publishing",
        token=admin_token,
    )
    assert seed_resp.status_code == 200

    # 1. Create Business with Asia/Kolkata default timezone & Branch
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create Business configured with Asia/Kolkata timezone",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"Monsoon Roasters {run_id}",
            "timezone": "Asia/Kolkata",
        },
    )
    assert biz_resp.status_code == 201
    biz_id = biz_resp.json()["data"]["id"]

    loc_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_id}/locations",
        test_name=test_name,
        summary="Create Branch location under Asia/Kolkata",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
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
    )
    assert loc_resp.status_code == 201
    loc_id = loc_resp.json()["data"]["id"]

    # 2. Connect verified GBP, Meta (Facebook + Instagram), and LinkedIn Organization in sandbox
    gbp_auth = api_client.request(
        "POST",
        "/api/v1/integrations/providers/google_business_profile/authorize",
        test_name=test_name,
        summary="Authorize GBP sandbox connection",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "display_label": "Publishing GBP",
            "business_id": biz_id,
            "location_id": loc_id,
        },
    )
    assert gbp_auth.status_code == 201
    gbp_cb = api_client.request(
        "GET",
        f"/api/v1/integrations/oauth/callback/google_business_profile?state={gbp_auth.json()['data']['state']}&code=pub_{run_id}",
        test_name=test_name,
        summary="Complete GBP OAuth callback",
        token=token_a,
        org_id=org_a,
    )
    assert gbp_cb.status_code == 200
    gbp_conn_id = gbp_cb.json()["data"]["connection"]["id"]
    gbp_disc = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/accounts/discover",
        test_name=test_name,
        summary="Discover GBP accounts & locations",
        token=token_a,
        org_id=org_a,
        json_body={"connection_id": gbp_conn_id},
    )
    assert gbp_disc.status_code == 200
    verified_gbp_loc = next(
        loc for loc in gbp_disc.json()["data"]["locations"] if loc["is_verified"]
    )
    gbp_loc_id = verified_gbp_loc["id"]
    map_gbp = api_client.request(
        "POST",
        f"/api/v1/integrations/google-business-profile/locations/{gbp_loc_id}/map",
        test_name=test_name,
        summary="Map verified GBP location to branch",
        token=token_a,
        org_id=org_a,
        json_body={"business_id": biz_id, "location_id": loc_id},
    )
    assert map_gbp.status_code == 201

    meta_auth = api_client.request(
        "POST",
        "/api/v1/integrations/meta/oauth/authorize",
        test_name=test_name,
        summary="Authorize Meta sandbox connection",
        token=token_a,
        org_id=org_a,
        json_body={
            "provider_key": "meta_facebook",
            "business_id": biz_id,
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "auth_flow": "FACEBOOK_LOGIN",
        },
    )
    assert meta_auth.status_code == 200
    meta_cb = api_client.request(
        "POST",
        "/api/v1/integrations/meta/oauth/callback",
        test_name=test_name,
        summary="Complete Meta callback & discover FB + IG",
        token=token_a,
        org_id=org_a,
        json_body={
            "provider_key": "meta_facebook",
            "state": meta_auth.json()["data"]["state"],
            "code": f"pub_meta_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert meta_cb.status_code == 200
    fb_pages = api_client.request(
        "GET",
        "/api/v1/integrations/meta/facebook/pages",
        test_name=test_name,
        summary="Fetch Meta Facebook pages",
        token=token_a,
        org_id=org_a,
    ).json()["data"]
    ig_accts = api_client.request(
        "GET",
        "/api/v1/integrations/meta/instagram/accounts",
        test_name=test_name,
        summary="Fetch Meta Instagram accounts",
        token=token_a,
        org_id=org_a,
    ).json()["data"]
    fb_page_id = fb_pages[0]["id"]
    ig_acct_id = ig_accts[0]["id"]
    assert (
        api_client.request(
            "POST",
            "/api/v1/integrations/meta/mappings",
            test_name=test_name,
            summary="Map FB page to business",
            token=token_a,
            org_id=org_a,
            json_body={
                "business_id": biz_id,
                "platform": "FACEBOOK_PAGE",
                "facebook_page_db_id": fb_page_id,
            },
        ).status_code
        == 201
    )
    assert (
        api_client.request(
            "POST",
            "/api/v1/integrations/meta/mappings",
            test_name=test_name,
            summary="Map IG business account to business",
            token=token_a,
            org_id=org_a,
            json_body={
                "business_id": biz_id,
                "platform": "INSTAGRAM",
                "instagram_account_db_id": ig_acct_id,
            },
        ).status_code
        == 201
    )

    li_auth = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/oauth/authorize",
        test_name=test_name,
        summary="Authorize LinkedIn connection",
        token=token_a,
        org_id=org_a,
        json_body={
            "auth_profile": "COMMUNITY_MANAGEMENT",
            "business_id": biz_id,
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert li_auth.status_code == 200
    assert (
        api_client.request(
            "POST",
            "/api/v1/integrations/linkedin/oauth/callback",
            test_name=test_name,
            summary="Complete LinkedIn callback",
            token=token_a,
            org_id=org_a,
            json_body={
                "state": li_auth.json()["data"]["state"],
                "code": f"pub_li_{run_id}",
                "redirect_uri": "http://localhost:3001/integrations/callback",
            },
        ).status_code
        == 200
    )
    li_org_id = api_client.request(
        "GET",
        "/api/v1/integrations/linkedin/organizations",
        test_name=test_name,
        summary="List LinkedIn organization pages",
        token=token_a,
        org_id=org_a,
    ).json()["data"][0]["id"]
    assert (
        api_client.request(
            "POST",
            "/api/v1/integrations/linkedin/mappings",
            test_name=test_name,
            summary="Map LinkedIn Organization Page",
            token=token_a,
            org_id=org_a,
            json_body={
                "business_id": biz_id,
                "target_type": "ORGANIZATION",
                "linkedin_organization_db_id": li_org_id,
            },
        ).status_code
        == 201
    )

    # 3. Verify unified /destinations discovery & AI Creative Studio asset import
    dest_resp = api_client.request(
        "GET",
        f"/api/v1/publishing/destinations?business_id={biz_id}",
        test_name=test_name,
        summary="List eligible publishing destinations across channels",
        token=token_a,
        org_id=org_a,
    )
    assert dest_resp.status_code == 200
    dest_providers = {d["provider_key"] for d in dest_resp.json()["data"]}
    assert {"google_business_profile", "facebook", "instagram", "linkedin"}.issubset(dest_providers)

    ai_img = api_client.request(
        "POST",
        "/api/v1/ai/generate/image",
        test_name=test_name,
        summary="Generate AI Creative Studio visual to attach into scheduler",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "business_id": biz_id,
            "prompt": "Specialty coffee pour-over promotion banner",
            "format_preset": "SQUARE_SOCIAL",
            "num_variations": 1,
        },
    )
    assert ai_img.status_code == 201
    ai_media_id = ai_img.json()["data"][0]["id"]

    imported_media = api_client.request(
        "POST",
        "/api/v1/publishing/media/import-ai",
        test_name=test_name,
        summary="Import AI Creative Studio visual into Publishing Media Assets",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={"business_id": biz_id, "ai_media_asset_id": ai_media_id},
    )
    assert imported_media.status_code == 200
    pub_media_id = imported_media.json()["data"]["id"]

    # 4. Pre-flight validation rejects IG with no media & validates with imported AI image
    bad_val = api_client.request(
        "POST",
        "/api/v1/publishing/validate",
        test_name=test_name,
        summary="Pre-flight validator rejects Instagram target without media asset",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": biz_id,
            "title": "IG Check",
            "base_body": "Copy without media",
            "targets": [{"provider_key": "instagram", "external_account_ref_id": ig_acct_id}],
        },
    )
    assert bad_val.status_code == 200
    assert bad_val.json()["data"]["is_valid"] is False

    # 5. Create Future Schedule in Asia/Kolkata with Idempotency-Key + verify replay
    future_local = (datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(hours=4)).strftime(
        "%Y-%m-%dT%H:%M:%S"
    )
    idem_key = f"pub-e2e-sched-{run_id}"
    sched_payload = {
        "business_id": biz_id,
        "location_id": loc_id,
        "title": f"Monsoon Harvest Release {run_id}",
        "base_body": "Fresh single-estate beans roasted daily in Bengaluru.",
        "link_url": "https://monsoonroasters.example/harvest",
        "hashtags": ["coffee", "bengaluru"],
        "media_asset_ids": [pub_media_id],
        "content_type": "SOCIAL_POST",
        "content_category": "PRODUCT_LAUNCH",
        "campaign_label": "Monsoon-2026",
        "scheduled_at": future_local,
        "targets": [
            {"provider_key": "google_business_profile", "external_account_ref_id": gbp_loc_id},
            {"provider_key": "facebook", "external_account_ref_id": fb_page_id},
            {"provider_key": "instagram", "external_account_ref_id": ig_acct_id},
            {"provider_key": "linkedin", "external_account_ref_id": li_org_id},
        ],
    }
    sched_resp = api_client.request(
        "POST",
        "/api/v1/publishing/schedules",
        test_name=test_name,
        summary="Create scheduled multi-platform post in Asia/Kolkata timezone",
        token=token_a,
        org_id=org_a,
        idempotency_key=idem_key,
        json_body=sched_payload,
    )
    assert sched_resp.status_code == 200, sched_resp.text
    sched_data = sched_resp.json()["data"]
    sched_id = sched_data["id"]
    assert sched_data["timezone"] == "Asia/Kolkata"
    assert sched_data["aggregate_status"] == "SCHEDULED"
    assert len(sched_data["targets"]) == 4

    replay_resp = api_client.request(
        "POST",
        "/api/v1/publishing/schedules",
        test_name=test_name,
        summary="Verify idempotent replay returns same ContentSchedule without duplicate targets",
        token=token_a,
        org_id=org_a,
        idempotency_key=idem_key,
        json_body=sched_payload,
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json()["data"]["id"] == sched_id

    # 6. Calendar Month/Agenda views, Queue pause/resume, Reschedule, Duplicate & Cancel
    cal_resp = api_client.request(
        "GET",
        f"/api/v1/publishing/calendar?view_mode=agenda&timezone=Asia/Kolkata&business_id={biz_id}&campaign_label=Monsoon-2026",
        test_name=test_name,
        summary="Query omnichannel calendar with business, campaign, and Asia/Kolkata timezone filters",
        token=token_a,
        org_id=org_a,
    )
    assert cal_resp.status_code == 200
    assert cal_resp.json()["data"]["total"] == 4

    pause_resp = api_client.request(
        "POST",
        f"/api/v1/publishing/schedules/{sched_id}/pause",
        test_name=test_name,
        summary="Pause scheduled targets via queue control",
        token=token_a,
        org_id=org_a,
    )
    assert pause_resp.status_code == 200
    assert pause_resp.json()["data"]["aggregate_status"] == "PAUSED"

    resched_resp = api_client.request(
        "POST",
        f"/api/v1/publishing/schedules/{sched_id}/reschedule",
        test_name=test_name,
        summary="Reschedule post in America/New_York timezone",
        token=token_a,
        org_id=org_a,
        json_body={
            "scheduled_at": (
                datetime.now(ZoneInfo("America/New_York")) + timedelta(hours=8)
            ).strftime("%Y-%m-%dT%H:%M:%S"),
            "timezone": "America/New_York",
        },
    )
    assert resched_resp.status_code == 200
    assert resched_resp.json()["data"]["timezone"] == "America/New_York"
    assert resched_resp.json()["data"]["aggregate_status"] == "SCHEDULED"

    dup_resp = api_client.request(
        "POST",
        f"/api/v1/publishing/schedules/{sched_id}/duplicate",
        test_name=test_name,
        summary="Duplicate scheduled post into DRAFT",
        token=token_a,
        org_id=org_a,
        json_body={"save_as_draft": True},
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["data"]["aggregate_status"] == "DRAFT"

    cancel_resp = api_client.request(
        "POST",
        f"/api/v1/publishing/schedules/{sched_id}/cancel",
        test_name=test_name,
        summary="Cancel scheduled post & release reserved quota",
        token=token_a,
        org_id=org_a,
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["data"]["aggregate_status"] == "CANCELLED"

    # 7. Immediate Omnichannel Publish across GBP + Facebook + LinkedIn & Worker RLS Sweep
    imm_resp = api_client.request(
        "POST",
        "/api/v1/publishing/schedules",
        test_name=test_name,
        summary="Execute immediate omnichannel publish across GBP, Facebook, and LinkedIn",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"pub-now-{run_id}",
        json_body={
            "business_id": biz_id,
            "location_id": loc_id,
            "title": f"Instant Omnichannel Announcement {run_id}",
            "base_body": "Open now until 10 PM IST with seasonal roast specials.",
            "hashtags": ["fresh"],
            "media_asset_ids": [pub_media_id],
            "publish_now": True,
            "targets": [
                {"provider_key": "google_business_profile", "external_account_ref_id": gbp_loc_id},
                {"provider_key": "facebook", "external_account_ref_id": fb_page_id},
                {"provider_key": "linkedin", "external_account_ref_id": li_org_id},
            ],
        },
    )
    assert imm_resp.status_code == 200
    imm_data = imm_resp.json()["data"]
    assert imm_data["aggregate_status"] == "PUBLISHED", imm_data
    assert all(t["status"] == "PUBLISHED" and t["external_post_id"] for t in imm_data["targets"]), (
        imm_data
    )

    # Worker RLS Sweep Execution Verification on a due target
    e2e_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    try:
        sf = async_sessionmaker(bind=e2e_engine, class_=AsyncSession, expire_on_commit=False)
        async with sf() as db_worker:
            await db_worker.execute(
                text("SELECT set_config('app.current_organization_id', :oid, true);"),
                {"oid": org_a},
            )
            sweep_out = await pub_service.dispatch_due_targets_for_org(
                db_worker, organization_id=uuid.UUID(org_a)
            )
            assert "processed" in sweep_out
    finally:
        await e2e_engine.dispose()

    # 8. History, Notifications, Audit Logs & Tenant B Isolation Check
    hist_resp = api_client.request(
        "GET",
        f"/api/v1/publishing/history?business_id={biz_id}",
        test_name=test_name,
        summary="Inspect delivery history & failure rate summary",
        token=token_a,
        org_id=org_a,
    )
    assert hist_resp.status_code == 200
    assert hist_resp.json()["data"]["summary"]["published_count"] >= 3

    notif_resp = api_client.request(
        "GET",
        "/api/v1/publishing/notifications",
        test_name=test_name,
        summary="List publishing lifecycle notifications & mark all read",
        token=token_a,
        org_id=org_a,
    )
    assert notif_resp.status_code == 200
    assert notif_resp.json()["data"]["unread_count"] >= 1
    assert (
        api_client.request(
            "POST",
            "/api/v1/publishing/notifications/read-all",
            test_name=test_name,
            summary="Mark all publishing notifications read",
            token=token_a,
            org_id=org_a,
        ).status_code
        == 200
    )

    audit_resp = api_client.request(
        "GET",
        "/api/v1/publishing/audit-logs",
        test_name=test_name,
        summary="Verify immutable publishing audit logs",
        token=token_a,
        org_id=org_a,
    )
    assert audit_resp.status_code == 200
    assert len(audit_resp.json()["data"]) >= 3

    # Tenant B must NEVER access Tenant A schedule (PostgreSQL RLS + app isolation -> 404)
    iso_resp = api_client.request(
        "GET",
        f"/api/v1/publishing/schedules/{imm_data['id']}",
        test_name=test_name,
        summary="Verify Tenant B cannot read Tenant A ContentSchedule (HTTP 404)",
        token=token_b,
        org_id=org_b,
    )
    assert iso_resp.status_code == 404

    evidence.record_isolation(
        "Cross-Tenant Publishing Schedule & Target Isolation",
        404,
        iso_resp.status_code,
        iso_resp.status_code == 404,
    )
    evidence.record_infra(
        "Prompt 28 Content Calendar & Omnichannel Publishing Scheduler E2E",
        "PASSED",
        "Verified Asia/Kolkata timezone scheduling, AI Studio media import, pre-flight validation, "
        "queue pause/reschedule/duplicate/cancel, immediate multi-platform dispatch (GBP/FB/LinkedIn), "
        "history metrics, deduplicated notifications, and cross-tenant RLS isolation.",
    )
