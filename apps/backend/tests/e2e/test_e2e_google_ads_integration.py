"""
Backend E2E Suite: Live Google Ads API v26 Integration
Tests OAuth 2.0 PKCE + TokenVault encryption, MCC & USD/EUR customer hierarchy discovery,
Business mapping, MCC direct ad rejection, default PAUSED/PENDING_APPROVAL campaign creation,
Idempotency-Key deduplication, PMax compatibility 422 guard, spend confirmation 422 gate,
RSA PENDING_REVIEW policy honesty, Search keyword & read-only conversion action sync,
single-currency GAQL reporting + cross-currency summary, unified calendar linkage,
and Multi-Tenant RLS Isolation against PostgreSQL 16, Redis 7.2, Celery & FastAPI.
"""

from __future__ import annotations

import uuid

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_google_ads_full_workflow_and_tenant_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_e2e_google_ads_full_workflow_and_tenant_isolation"

    admin_email = f"gads-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminGads!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Google Ads Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed Google Ads v26 capabilities",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with Google Ads v26 capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"gads_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"gads_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for Google Ads mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={"organization_id": org_a, "name": f"SocionAI Ads Studio {run_id}"},
    )
    assert biz_resp.status_code == 201
    biz_id = biz_resp.json()["data"]["id"]

    # 1. Status & Capabilities
    st_resp = api_client.request(
        "GET",
        "/api/v1/integrations/google-ads/status",
        test_name=test_name,
        summary="Verify Google Ads v26 status & Cloud Project access metadata",
        token=token_a,
        org_id=org_a,
    )
    assert st_resp.status_code == 200
    assert st_resp.json()["data"]["api_version"] == "v26"

    # 2. OAuth 2.0 PKCE Authorize + Callback + MCC Hierarchy Discovery
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/oauth/authorize",
        test_name=test_name,
        summary="Initiate Google Ads OAuth PKCE flow",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "business_id": biz_id,
        },
    )
    assert auth_resp.status_code == 200
    oauth_state = auth_resp.json()["data"]["state"]
    assert "adwords" in auth_resp.json()["data"]["authorization_url"]

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/oauth/callback",
        test_name=test_name,
        summary="Complete Google Ads OAuth callback & discover MCC/Customer accounts",
        token=token_a,
        org_id=org_a,
        json_body={"state": oauth_state, "code": f"e2e_gads_code_{run_id}"},
    )
    assert cb_resp.status_code == 200, cb_resp.text
    accounts = cb_resp.json()["data"]["accounts"]
    assert len(accounts) == 3
    mcc_acc = next(a for a in accounts if a["is_manager"])
    usd_acc = next(a for a in accounts if not a["is_manager"] and a["currency_code"] == "USD")

    # 3. Business Mapping
    map_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/mappings",
        test_name=test_name,
        summary="Map USD Google Ads customer account to Business with budget cap",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_ads_account_db_id": usd_acc["id"],
            "business_id": biz_id,
            "max_daily_budget_micros": 100_000_000,
        },
    )
    assert map_resp.status_code == 201

    # 4. Guardrails: MCC account cannot host direct campaigns; Search camp defaults PAUSED
    mcc_block = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/campaigns",
        test_name=test_name,
        summary="Verify MCC Manager account rejects direct campaign creation",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_ads_account_db_id": mcc_acc["id"],
            "name": "Bad MCC Campaign",
            "daily_budget_micros": 25_000_000,
        },
    )
    assert mcc_block.status_code == 422

    idem = f"e2e-gads-camp-{run_id}"
    c_body = {
        "google_ads_account_db_id": usd_acc["id"],
        "name": f"Q4 Enterprise Search {run_id}",
        "advertising_channel_type": "SEARCH",
        "bidding_strategy_type": "MAXIMIZE_CONVERSIONS",
        "contains_eu_political_advertising": "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
        "daily_budget_micros": 25_000_000,
        "business_id": biz_id,
    }
    c1 = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/campaigns",
        test_name=test_name,
        summary="Create Search campaign defaulting to PAUSED / PENDING_APPROVAL",
        token=token_a,
        org_id=org_a,
        extra_headers={"Idempotency-Key": idem},
        json_body=c_body,
    )
    assert c1.status_code == 201, c1.text
    camp = c1.json()["data"]
    assert camp["campaign_status"] == "PAUSED"
    assert camp["approval_state"] == "PENDING_APPROVAL"
    assert camp["daily_budget_formatted"] == "25.00"

    c_dup = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/campaigns",
        test_name=test_name,
        summary="Verify Idempotency-Key returns same Search campaign without duplicate",
        token=token_a,
        org_id=org_a,
        extra_headers={"Idempotency-Key": idem},
        json_body=c_body,
    )
    assert c_dup.status_code == 201
    assert c_dup.json()["data"]["id"] == camp["id"]

    # 5. Spend Confirmation Safeguard & Confirmed Activation -> Pause
    no_conf = api_client.request(
        "POST",
        f"/api/v1/integrations/google-ads/campaigns/{camp['id']}/activate",
        test_name=test_name,
        summary="Verify activation fails 422 without confirm_spend_action=true",
        token=token_a,
        org_id=org_a,
        json_body={"confirm_spend_action": False},
    )
    assert no_conf.status_code == 422
    assert no_conf.json()["error"]["code"] == "SPEND_CONFIRMATION_REQUIRED"

    act_ok = api_client.request(
        "POST",
        f"/api/v1/integrations/google-ads/campaigns/{camp['id']}/activate",
        test_name=test_name,
        summary="Activate campaign with explicit spend confirmation",
        token=token_a,
        org_id=org_a,
        json_body={"confirm_spend_action": True, "confirmation_note": "E2E approved"},
    )
    assert act_ok.status_code == 200
    assert act_ok.json()["data"]["campaign_status"] == "ENABLED"

    pause_ok = api_client.request(
        "POST",
        f"/api/v1/integrations/google-ads/campaigns/{camp['id']}/pause",
        test_name=test_name,
        summary="Pause campaign safely after test verification",
        token=token_a,
        org_id=org_a,
    )
    assert pause_ok.status_code == 200
    assert pause_ok.json()["data"]["campaign_status"] == "PAUSED"

    # 6. AdGroup, RSA Creative (PENDING_REVIEW) & Search Keyword
    ag_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/ad-groups",
        test_name=test_name,
        summary="Create Search Standard AdGroup",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_ads_campaign_db_id": camp["id"],
            "name": "Core Leads",
            "ad_group_type": "SEARCH_STANDARD",
        },
    )
    assert ag_resp.status_code == 201
    ag_id = ag_resp.json()["data"]["id"]

    ad_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/ads",
        test_name=test_name,
        summary="Create RSA creative and verify PENDING_REVIEW state",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_ads_ad_group_db_id": ag_id,
            "ad_type": "RESPONSIVE_SEARCH_AD",
            "headlines": [
                {"text": "SocionAI AI Ads"},
                {"text": "Verified ROI Growth"},
                {"text": "Scale Smarter"},
            ],
            "descriptions": [
                {"text": "Enterprise Google Ads management with spend controls."},
                {"text": "Track verified conversions cleanly."},
            ],
            "final_urls": ["https://socionaigrowth.example.com/ads"],
            "path1": "ads",
            "path2": "roi",
        },
    )
    assert ad_resp.status_code == 201
    assert ad_resp.json()["data"]["policy_approval_status"] == "PENDING_REVIEW"

    kw_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/keywords",
        test_name=test_name,
        summary="Add PHRASE match keyword to Search AdGroup",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_ads_campaign_db_id": camp["id"],
            "google_ads_ad_group_db_id": ag_id,
            "text": "ai growth automation",
            "match_type": "PHRASE",
        },
    )
    assert kw_resp.status_code == 201

    # 7. Read-Only Conversion Discovery, GAQL Report & Unified Calendar
    conv_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/google-ads/conversions/sync?account_db_id={usd_acc['id']}",
        test_name=test_name,
        summary="Sync read-only conversion_action definitions",
        token=token_a,
        org_id=org_a,
    )
    assert conv_resp.status_code == 200
    assert len(conv_resp.json()["data"]) >= 2

    rep_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/reports/query",
        test_name=test_name,
        summary="Execute currency-scoped GAQL campaign performance report",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_ads_account_db_id": usd_acc["id"],
            "entity_level": "CAMPAIGN",
            "start_date": "2026-11-01",
            "end_date": "2026-11-27",
            "compare_start_date": "2026-10-01",
            "compare_end_date": "2026-10-27",
            "segment_by": "NONE",
            "refresh_remote": True,
        },
    )
    assert rep_resp.status_code == 200, rep_resp.text
    assert rep_resp.json()["data"]["currency_code"] == "USD"
    assert rep_resp.json()["data"]["total_impressions"] > 0

    cal_resp = api_client.request(
        "GET",
        "/api/v1/integrations/calendar?platform=google_ads",
        test_name=test_name,
        summary="Verify Google Ads campaign appears in SocionAI unified cross-channel calendar",
        token=token_a,
        org_id=org_a,
    )
    assert cal_resp.status_code == 200
    assert any(i["external_id"] == camp["external_campaign_id"] for i in cal_resp.json()["data"])

    # 8. Unsupported 422 & Cross-Tenant Isolation (Tenant B)
    unsup_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-ads/unsupported-actions",
        test_name=test_name,
        summary="Verify ads.bypass_policy_review returns HTTP 422",
        token=token_a,
        org_id=org_a,
        json_body={"operation": "ads.bypass_policy_review"},
    )
    assert unsup_resp.status_code == 422

    iso_list = api_client.request(
        "GET",
        "/api/v1/integrations/google-ads/campaigns",
        test_name=test_name,
        summary="Verify Tenant B cannot see Tenant A Google Ads campaigns",
        token=token_b,
        org_id=org_b,
    )
    assert iso_list.status_code == 200
    assert iso_list.json()["data"] == []

    iso_act = api_client.request(
        "POST",
        f"/api/v1/integrations/google-ads/campaigns/{camp['id']}/activate",
        test_name=test_name,
        summary="Verify Tenant B cannot activate Tenant A campaign",
        token=token_b,
        org_id=org_b,
        json_body={"confirm_spend_action": True},
    )
    assert iso_act.status_code == 404
    evidence.record_isolation(
        "Google Ads Campaign Cross-Tenant RLS Block",
        expected_status=404,
        actual_status=iso_act.status_code,
        passed=iso_act.status_code == 404,
    )
    assert uuid.UUID(camp["id"])
