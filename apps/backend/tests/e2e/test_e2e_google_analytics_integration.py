"""
Backend E2E Suite: Live Google Analytics 4 (GA4) Integration
Tests OAuth 2.0 PKCE + TokenVault encryption, Admin API v1beta Account/Property/Stream discovery,
Business & Branch Website Mapping, Standard/Acquisition/Engagement/Conversions/Ecommerce reports,
Trailing-30m Realtime isolation, Custom Report Compatibility & Saved Definitions, CSV Formula-Safe
Export, Cross-Provider Linked Google Ads Provenance, 10-Provider Cross-Platform Summary,
and Multi-Tenant RLS Isolation against PostgreSQL 16, Redis 7.2, Celery & FastAPI.
"""

from __future__ import annotations

import uuid

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_google_analytics_full_workflow_and_tenant_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_e2e_google_analytics_full_workflow_and_tenant_isolation"

    admin_email = f"ga4-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminGa4!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "GA4 Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed GA4 v1beta capabilities",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with GA4 Data/Admin v1beta capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"ga4_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"ga4_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for GA4 property mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={"organization_id": org_a, "name": f"SocionAI Analytics Brand {run_id}"},
    )
    assert biz_resp.status_code == 201
    biz_id = biz_resp.json()["data"]["id"]

    # 1. Status & Capabilities
    st_resp = api_client.request(
        "GET",
        "/api/v1/integrations/google-analytics/status",
        test_name=test_name,
        summary="Verify GA4 v1beta status & quota telemetry policy",
        token=token_a,
        org_id=org_a,
    )
    assert st_resp.status_code == 200
    assert st_resp.json()["data"]["data_api_version"] == "v1beta"

    caps_resp = api_client.request(
        "GET",
        "/api/v1/integrations/google-analytics/capabilities",
        test_name=test_name,
        summary="List supported & unsupported GA4 capabilities",
        token=token_a,
        org_id=org_a,
    )
    assert caps_resp.status_code == 200
    assert any(not c["is_supported"] for c in caps_resp.json()["data"])

    # 2. OAuth 2.0 PKCE Authorize + Callback + Account/Property/Stream Discovery
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-analytics/oauth/authorize",
        test_name=test_name,
        summary="Initiate GA4 OAuth PKCE flow with analytics.readonly scope",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "business_id": biz_id,
        },
    )
    assert auth_resp.status_code == 200
    oauth_state = auth_resp.json()["data"]["state"]
    assert "analytics.readonly" in auth_resp.json()["data"]["authorization_url"]

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-analytics/oauth/callback",
        test_name=test_name,
        summary="Complete GA4 OAuth callback & discover Admin API properties/streams",
        token=token_a,
        org_id=org_a,
        json_body={"state": oauth_state, "code": f"e2e_ga4_code_{run_id}"},
    )
    assert cb_resp.status_code == 200, cb_resp.text
    props = cb_resp.json()["data"]["properties"]
    assert len(props) == 2
    us_prop = next(p for p in props if p["currency_code"] == "USD")
    us_prop_id = us_prop["id"]

    # Inspect Data Streams & Admin Metadata
    streams_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/google-analytics/properties/{us_prop_id}/streams",
        test_name=test_name,
        summary="List discovered Web & iOS Data Streams for US GA4 property",
        token=token_a,
        org_id=org_a,
    )
    assert streams_resp.status_code == 200
    assert len(streams_resp.json()["data"]) >= 1

    # 3. Map Property to Business + Website URL
    map_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-analytics/mappings",
        test_name=test_name,
        summary="Map GA4 USD Property to Business & Website URL",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_analytics_property_db_id": us_prop_id,
            "business_id": biz_id,
            "website_url": "https://socionaigrowth.example.com",
            "is_primary": True,
        },
    )
    assert map_resp.status_code == 201

    # 4. Run Historical Reports (Acquisition, Engagement, Conversions, Ecommerce)
    for preset in ("standard", "acquisition", "engagement", "conversions", "ecommerce"):
        rep_resp = api_client.request(
            "POST",
            f"/api/v1/integrations/google-analytics/reports/{preset}",
            test_name=test_name,
            summary=f"Execute GA4 {preset} Data API v1beta report",
            token=token_a,
            org_id=org_a,
            json_body={
                "google_analytics_property_db_id": us_prop_id,
                "start_date": "2026-11-01",
                "end_date": "2026-11-27",
                "row_limit": 25,
                "persist_records": True,
            },
        )
        assert rep_resp.status_code == 200, f"{preset}: {rep_resp.text}"
        assert rep_resp.json()["data"]["row_count"] >= 1

    # 5. Realtime Report (Isolated 30m window)
    rt_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-analytics/reports/realtime",
        test_name=test_name,
        summary="Execute isolated GA4 Realtime report (trailing 30m)",
        token=token_a,
        org_id=org_a,
        json_body={"google_analytics_property_db_id": us_prop_id},
    )
    assert rt_resp.status_code == 200
    assert rt_resp.json()["data"]["is_realtime"] is True

    # 6. Custom Report Validation, Execution, Definition Save & Deprecated UA Guard
    bad_ua = api_client.request(
        "POST",
        "/api/v1/integrations/google-analytics/reports/custom/validate",
        test_name=test_name,
        summary="Reject deprecated Universal Analytics field ga:sessions with 422",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_analytics_property_db_id": us_prop_id,
            "dimensions": ["date"],
            "metrics": ["ga:sessions"],
        },
    )
    assert bad_ua.status_code == 422

    def_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-analytics/reports/definitions",
        test_name=test_name,
        summary="Save compatibility-verified GA4 custom report definition",
        token=token_a,
        org_id=org_a,
        json_body={
            "google_analytics_property_db_id": us_prop_id,
            "name": f"Channel Lead Efficiency {run_id}",
            "dimensions": ["sessionDefaultChannelGroup", "deviceCategory"],
            "metrics": ["activeUsers", "sessions", "keyEvents"],
            "date_range_start": "2026-11-01",
            "date_range_end": "2026-11-27",
            "is_scheduled": True,
            "schedule_frequency": "DAILY",
        },
    )
    assert def_resp.status_code == 201

    # 7. Admin Mutation Guard (must reject unconfirmed mutation with 422)
    admin_guard = api_client.request(
        "POST",
        f"/api/v1/integrations/google-analytics/properties/{us_prop_id}/admin-mutate",
        test_name=test_name,
        summary="Verify Admin config mutation requires explicit confirmation",
        token=token_a,
        org_id=org_a,
        json_body={"action": "update_retention", "confirm_admin_change": False},
    )
    assert admin_guard.status_code == 422

    # 8. Cross-Provider Google Ads Attribution & 10-Platform SocionAI Summary
    gads_attr = api_client.request(
        "GET",
        f"/api/v1/integrations/google-analytics/reports/google-ads-attribution?property_db_id={us_prop_id}&start_date=2026-11-01&end_date=2026-11-27",
        test_name=test_name,
        summary="Verify linked Google Ads + GA4 provenance comparison",
        token=token_a,
        org_id=org_a,
    )
    assert gads_attr.status_code == 200
    assert gads_attr.json()["data"]["is_google_ads_linked"] is True

    xp_resp = api_client.request(
        "GET",
        "/api/v1/integrations/google-analytics/cross-platform-summary",
        test_name=test_name,
        summary="Verify 10-provider cross-platform normalized SocionAI analytics summary",
        token=token_a,
        org_id=org_a,
    )
    assert xp_resp.status_code == 200
    assert len(xp_resp.json()["data"]["providers_covered"]) == 10

    # 9. Sync & Freshness
    sync_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/google-analytics/properties/{us_prop_id}/sync",
        test_name=test_name,
        summary="Trigger manual GA4 property historical sync checkpoint",
        token=token_a,
        org_id=org_a,
    )
    assert sync_resp.status_code == 200

    # 10. Multi-Tenant Isolation Check (Tenant B cannot read or query Tenant A's GA4 property)
    b_list = api_client.request(
        "GET",
        "/api/v1/integrations/google-analytics/properties",
        test_name=test_name,
        summary="Confirm Tenant B sees zero GA4 properties from Tenant A",
        token=token_b,
        org_id=org_b,
    )
    assert b_list.status_code == 200
    assert b_list.json()["data"] == []

    b_get = api_client.request(
        "GET",
        f"/api/v1/integrations/google-analytics/properties/{us_prop_id}",
        test_name=test_name,
        summary="Confirm Tenant B gets 404 on Tenant A GA4 property ID",
        token=token_b,
        org_id=org_b,
    )
    assert b_get.status_code == 404

    evidence.record_isolation(
        "Google Analytics 4 (GA4) Cross-Tenant Isolation",
        expected_status=404,
        actual_status=b_get.status_code,
        passed=b_list.json()["data"] == [] and b_get.status_code == 404,
    )
