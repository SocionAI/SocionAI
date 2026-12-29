"""
Backend E2E Suite: Live Pinterest API v5 OAuth, Discovery, Boards, S3 Media Staging,
Pins Lifecycle, Derived Board Analytics, Polling Sync & Unified Calendar Flow
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.
Uses Sandbox Mode cleanly with zero live Pinterest API calls.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_pinterest_full_workflow_and_tenant_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Validates Pinterest OAuth, discovery, boards, media staging, pins, analytics, calendar & RLS."""
    test_name = "test_e2e_pinterest_full_workflow_and_tenant_isolation"

    admin_email = f"pin-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminPin!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Pinterest Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed Pinterest capabilities",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with verified Pinterest capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"pin_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"pin_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for Pinterest Mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"SocionAI Pinterest Studio {run_id}",
            "email": f"pin-studio.{run_id}@socionai.example.com",
            "phone": "+1-512-555-0155",
            "country": "US",
            "timezone": "America/Chicago",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201, biz_resp.text
    biz_a_id = biz_resp.json()["data"]["id"]

    # 1. Pinterest OAuth Authorize (PKCE + comma-separated scopes) & Callback
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/oauth/authorize",
        test_name=test_name,
        summary="Initiate Pinterest OAuth 2.0 PKCE authorization",
        token=token_a,
        org_id=org_a,
        json_body={"redirect_uri": "http://localhost:3001/integrations/callback"},
    )
    assert auth_resp.status_code == 200, auth_resp.text
    state = auth_resp.json()["data"]["state"]
    assert "user_accounts:read,boards:read" in unquote(
        auth_resp.json()["data"]["authorization_url"]
    )

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/oauth/callback",
        test_name=test_name,
        summary="Exchange Pinterest OAuth code and discover Pinterest account",
        token=token_a,
        org_id=org_a,
        json_body={
            "state": state,
            "code": f"e2e_pin_code_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert cb_resp.status_code == 200, cb_resp.text

    # 2. List Connected Account & Map to Business
    accts_resp = api_client.request(
        "GET",
        "/api/v1/integrations/pinterest/accounts",
        test_name=test_name,
        summary="List discovered Pinterest accounts",
        token=token_a,
        org_id=org_a,
    )
    assert accts_resp.status_code == 200
    accounts = accts_resp.json()["data"]
    assert len(accounts) >= 1
    acct_id = accounts[0]["id"]

    map_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/mappings",
        test_name=test_name,
        summary="Map Pinterest account to SocionAI Business",
        token=token_a,
        org_id=org_a,
        json_body={
            "pinterest_account_db_id": acct_id,
            "business_id": biz_a_id,
            "is_default_for_publishing": True,
        },
    )
    assert map_resp.status_code == 201, map_resp.text

    # 3. Create & Sync Boards
    board_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/boards",
        test_name=test_name,
        summary="Create Pinterest Board",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"e2e-pin-brd-{run_id}",
        json_body={
            "pinterest_account_db_id": acct_id,
            "name": f"E2E Lookbook {run_id}",
            "description": "End-to-end campaign board",
            "privacy": "PUBLIC",
            "business_id": biz_a_id,
        },
    )
    assert board_resp.status_code == 201, board_resp.text
    board_id = board_resp.json()["data"]["id"]

    # 4. Pre-sign & Complete Media Upload (s3_key must remain redacted)
    pre_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/media/presign",
        test_name=test_name,
        summary="Pre-sign Pinterest media upload",
        token=token_a,
        org_id=org_a,
        json_body={
            "pinterest_account_db_id": acct_id,
            "media_kind": "VIDEO",
            "filename": "e2e-reel.mp4",
            "mime_type": "video/mp4",
            "file_size_bytes": 524288,
        },
    )
    assert pre_resp.status_code == 201, pre_resp.text
    pre_data = pre_resp.json()["data"]
    assert "s3_key" not in pre_data

    comp_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/pinterest/media/{pre_data['media_upload_id']}/complete",
        test_name=test_name,
        summary="Complete Pinterest video upload & /v5/media registration",
        token=token_a,
        org_id=org_a,
        json_body={"register_with_pinterest": True},
    )
    assert comp_resp.status_code == 200, comp_resp.text

    # 5. Create & Publish Pin + Analytics Query
    pin_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/pins",
        test_name=test_name,
        summary="Create & publish Pinterest Video Pin",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"e2e-pin-{run_id}",
        json_body={
            "pinterest_account_db_id": acct_id,
            "board_db_id": board_id,
            "business_id": biz_a_id,
            "title": "SocionAI E2E Pinterest Video Pin",
            "description": "End-to-end verified Pin publication",
            "media_source_type": "video_id",
            "media_ref_token": pre_data["media_ref_token"],
            "publish_immediately": True,
        },
    )
    assert pin_resp.status_code == 201, pin_resp.text
    pin_data = pin_resp.json()["data"]
    assert pin_data["lifecycle_status"] == "PUBLISHED"
    assert pin_data["pinterest_pin_id"] is not None

    end_d = datetime.now(timezone.utc).date()
    start_d = end_d - timedelta(days=5)
    analytics_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/analytics",
        test_name=test_name,
        summary="Query Pinterest Derived Board Rollup Analytics",
        token=token_a,
        org_id=org_a,
        json_body={
            "pinterest_account_db_id": acct_id,
            "board_db_id": board_id,
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
        },
    )
    assert analytics_resp.status_code == 200, analytics_resp.text
    assert analytics_resp.json()["data"]["derived_rollup"] is True

    # 6. Unified Calendar & Unsupported Operation Guard & Cross-Tenant Isolation Check
    cal_a = api_client.request(
        "GET",
        "/api/v1/integrations/calendar?platform=pinterest",
        test_name=test_name,
        summary="Fetch unified content calendar filtered for Pinterest",
        token=token_a,
        org_id=org_a,
    )
    assert cal_a.status_code == 200
    assert any(item["provider_key"] == "pinterest" for item in cal_a.json()["data"])

    unsupported_resp = api_client.request(
        "POST",
        "/api/v1/integrations/pinterest/unsupported/comments",
        test_name=test_name,
        summary="Verify explicit 422 guard for unsupported Pinterest comments endpoint",
        token=token_a,
        org_id=org_a,
    )
    assert unsupported_resp.status_code == 422

    cross_pin = api_client.request(
        "GET",
        f"/api/v1/integrations/pinterest/pins/{pin_data['id']}",
        test_name=test_name,
        summary="Verify cross-tenant GET on Tenant A Pinterest Pin returns 404",
        token=token_b,
        org_id=org_b,
    )
    assert cross_pin.status_code == 404
    evidence.record_isolation(
        scenario="Cross-tenant GET /api/v1/integrations/pinterest/pins/{id}",
        expected_status=404,
        actual_status=cross_pin.status_code,
        passed=True,
    )
