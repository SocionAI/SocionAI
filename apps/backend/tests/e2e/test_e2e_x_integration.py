"""
Backend E2E Suite: Live X (Twitter) API v2 End-to-End Integration Flow
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.
Uses Sandbox Mode (ENABLE_SANDBOX_MODE=True) cleanly with zero live X API calls.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_x_lifecycle_and_rls_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Validates X PKCE+BYOK OAuth, discovery, v2 media upload, threads, mentions, search, analytics & RLS."""
    test_name = "test_e2e_x_lifecycle_and_rls_isolation"

    admin_email = f"x-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminX!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "X Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed X v2 catalogue",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with X API v2 capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"x_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"x_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    # 1. Create SocionAI Business & verify X capabilities
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for X mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"SocionAI X Brand {run_id}",
            "email": f"x-brand.{run_id}@socionai.example.com",
            "phone": "+1-512-555-0180",
            "country": "US",
            "timezone": "America/Chicago",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201
    business_id = biz_resp.json()["data"]["id"]

    cap_resp = api_client.request(
        "GET",
        "/api/v1/integrations/x/capabilities",
        test_name=test_name,
        summary="Verify X v2 supported & unsupported capabilities",
        token=token_a,
        org_id=org_a,
    )
    assert cap_resp.status_code == 200
    caps = {c["capability_key"]: c for c in cap_resp.json()["data"]}
    assert caps["account.update_profile"]["is_supported"] is False
    assert caps["search.historical_unrestricted"]["is_supported"] is False
    assert caps["media.upload"]["is_supported"] is True

    # 2. OAuth 2.0 PKCE + BYOK Authorize & Callback
    byok_cid = f"x_byok_cid_{run_id}"
    byok_sec = f"x_byok_sec_{run_id}"
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/oauth/authorize",
        test_name=test_name,
        summary="Initiate X OAuth 2.0 PKCE with tenant BYOK credentials",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "byok_client_id": byok_cid,
            "byok_client_secret": byok_sec,
        },
    )
    assert auth_resp.status_code == 200
    state = auth_resp.json()["data"]["state"]
    assert auth_resp.json()["data"]["pkce_enabled"] is True
    assert byok_cid in auth_resp.json()["data"]["authorization_url"]

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/oauth/callback",
        test_name=test_name,
        summary="Complete X OAuth PKCE callback & discover X account",
        token=token_a,
        org_id=org_a,
        json_body={
            "state": state,
            "code": f"e2e_x_code_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert cb_resp.status_code == 200
    assert byok_sec not in cb_resp.text

    # 3. Verify XAccount & create Business mapping
    accts_resp = api_client.request(
        "GET",
        "/api/v1/integrations/x/accounts",
        test_name=test_name,
        summary="List discovered X accounts",
        token=token_a,
        org_id=org_a,
    )
    assert accts_resp.status_code == 200
    accounts = accts_resp.json()["data"]
    assert len(accounts) >= 1
    x_acct_id = accounts[0]["id"]
    x_user_id = accounts[0]["x_user_id"]
    assert accounts[0]["uses_byok"] is True
    assert accounts[0]["sync_interval_seconds"] == 1800

    map_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/mappings",
        test_name=test_name,
        summary="Map X account to SocionAI business",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": business_id,
            "x_account_db_id": x_acct_id,
            "is_default_for_publishing": True,
        },
    )
    assert map_resp.status_code == 201

    # 4. Enforce 1800s default floor on non-Enterprise? (Account uses_byok=True allows 300s; confirm PATCH works)
    policy_resp = api_client.request(
        "PATCH",
        f"/api/v1/integrations/x/accounts/{x_acct_id}/sync-policy",
        test_name=test_name,
        summary="Configure BYOK adaptive sync interval",
        token=token_a,
        org_id=org_a,
        json_body={"sync_interval_seconds": 600, "api_tier": "PAY_PER_USE"},
    )
    assert policy_resp.status_code == 200

    # 5. Media Upload v2 + Sequential Thread Publish + Edit Rejection + Delete
    media_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/media/register",
        test_name=test_name,
        summary="Register & upload X v2 image asset",
        token=token_a,
        org_id=org_a,
        json_body={
            "x_account_db_id": x_acct_id,
            "media_category": "tweet_image",
            "mime_type": "image/png",
            "size_bytes": 128000,
            "source_url": "https://cdn.example.com/socionai-launch.png",
            "upload_immediately": True,
        },
    )
    assert media_resp.status_code == 201
    media_asset_id = media_resp.json()["data"]["id"]
    assert media_resp.json()["data"]["processing_state"] == "SUCCEEDED"

    thread_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/posts",
        test_name=test_name,
        summary="Publish 2-tweet sequential X thread with v2 media",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "business_id": business_id,
            "x_account_db_id": x_acct_id,
            "post_type": "THREAD",
            "thread_segments": [
                {
                    "text": "1/2 Launching unified X integration!",
                    "media_asset_ids": [media_asset_id],
                },
                {"text": "2/2 Chained sequentially via reply_to!"},
            ],
            "publish_now": True,
        },
    )
    assert thread_resp.status_code == 201
    post_data = thread_resp.json()["data"]
    assert post_data["status"] == "PUBLISHED"
    assert len(post_data["thread_segments"]) == 2
    assert (
        post_data["thread_segments"][1]["in_reply_to_tweet_id"]
        == post_data["thread_segments"][0]["external_tweet_id"]
    )

    # Confirm post edit after publish returns 422 UNSUPPORTED_PROVIDER_OPERATION
    edit_resp = api_client.request(
        "PATCH",
        f"/api/v1/integrations/x/posts/{post_data['id']}",
        test_name=test_name,
        summary="Verify post edit after publish blocked (422)",
        token=token_a,
        org_id=org_a,
        json_body={"text": "Attempted post edit"},
    )
    assert edit_resp.status_code == 422

    # 6. Mentions Sync, Manual Reply, Manual Like/Repost, 7-Day Search & Analytics
    sync_mentions = api_client.request(
        "POST",
        "/api/v1/integrations/x/mentions/sync",
        test_name=test_name,
        summary="Sync X mentions",
        token=token_a,
        org_id=org_a,
        json_body={"x_account_db_id": x_acct_id, "max_results": 10},
    )
    assert sync_mentions.status_code == 200
    mentions = sync_mentions.json()["data"]
    assert len(mentions) >= 1
    mention_id = mentions[0]["id"]
    mention_tweet_id = mentions[0]["external_tweet_id"]

    reply_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/x/mentions/{mention_id}/reply",
        test_name=test_name,
        summary="Send manual operator reply to mention",
        token=token_a,
        org_id=org_a,
        json_body={"reply_text": "Thanks for connecting with SocionAI!"},
    )
    assert reply_resp.status_code == 200
    assert reply_resp.json()["data"]["moderation_status"] == "REPLIED"

    like_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/x/tweets/{mention_tweet_id}/like",
        test_name=test_name,
        summary="Manually like mention tweet",
        token=token_a,
        org_id=org_a,
        json_body={"x_account_db_id": x_acct_id},
    )
    assert like_resp.status_code == 200

    search_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/search/recent",
        test_name=test_name,
        summary="Execute 7-day scoped X recent search",
        token=token_a,
        org_id=org_a,
        json_body={"x_account_db_id": x_acct_id, "query_string": "SocionAI", "max_results": 10},
    )
    assert search_resp.status_code == 200

    analytics_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/analytics/sync",
        test_name=test_name,
        summary="Sync X account & 30-day author post metrics",
        token=token_a,
        org_id=org_a,
        json_body={"x_account_db_id": x_acct_id, "max_results": 10},
    )
    assert analytics_resp.status_code == 200
    assert len(analytics_resp.json()["data"]) >= 2

    # 7. Webhook CRC & Signed Activity Ingestion
    crc_resp = api_client.request(
        "GET",
        "/api/v1/integrations/x/webhooks?crc_token=e2e_crc_abc",
        test_name=test_name,
        summary="Verify X CRC webhook challenge response",
    )
    assert crc_resp.status_code == 200
    assert crc_resp.json()["response_token"].startswith("sha256=")

    wh_body = json.dumps(
        {
            "for_user_id": x_user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tweet_create_events": [{"id_str": f"wh_evt_{run_id}"}],
        }
    ).encode("utf-8")
    wh_sig = "sha256=" + base64.b64encode(
        hmac.new(byok_sec.encode("utf-8"), wh_body, hashlib.sha256).digest()
    ).decode("utf-8")
    wh_resp = api_client.request(
        "POST",
        "/api/v1/integrations/x/webhooks",
        test_name=test_name,
        summary="Ingest HMAC-SHA256 signed X webhook event",
        content_bytes=wh_body,
        extra_headers={
            "Content-Type": "application/json",
            "X-Twitter-Webhooks-Signature": wh_sig,
        },
    )
    assert wh_resp.status_code == 202

    # 8. Cross-Tenant Isolation Check (Tenant B sees 0 accounts/posts from Tenant A)
    b_accts = api_client.request(
        "GET",
        "/api/v1/integrations/x/accounts",
        test_name=test_name,
        summary="Confirm Tenant B sees zero X accounts from Tenant A",
        token=token_b,
        org_id=org_b,
    )
    assert b_accts.status_code == 200
    assert b_accts.json()["data"] == []

    b_delete = api_client.request(
        "DELETE",
        f"/api/v1/integrations/x/posts/{post_data['id']}",
        test_name=test_name,
        summary="Confirm Tenant B cannot delete Tenant A X post",
        token=token_b,
        org_id=org_b,
    )
    assert b_delete.status_code == 404

    evidence.record_isolation(
        "Cross-Tenant X RLS Account & Post Isolation",
        404,
        b_delete.status_code,
        b_accts.json()["data"] == [] and b_delete.status_code == 404,
    )
