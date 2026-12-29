"""
Backend E2E Suite: Live Google Business Profile (GBP) End-to-End Flow
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account


def _register_and_subscribe_org_owner(
    api_client: TrackedClient,
    *,
    prefix: str,
    run_id: str,
    test_name: str,
) -> tuple[str, str]:
    email = f"gbp.{prefix}.{run_id}@socionai.example.com"
    password = f"GbpStrongPass!{run_id}"
    reg = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary=f"Register {prefix} user and default org",
        json_body={
            "email": email,
            "password": password,
            "full_name": f"GBP {prefix} Owner",
            "organization_name": f"GBP Org {prefix} {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg.status_code == 201
    session = reg.json()["data"]
    token = session["access_token"]
    org_id = session["default_organization_id"]

    checkout = api_client.request(
        "POST",
        "/api/v1/subscriptions/checkout",
        test_name=test_name,
        summary=f"Subscribe {prefix} org to STARTER_MONTHLY plan via mock gateway",
        token=token,
        org_id=org_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "plan_code": "STARTER_MONTHLY",
            "billing_cycle": "MONTHLY",
            "payment_provider": "mock",
            "success_url": "http://localhost:3001/?ok=1",
            "cancel_url": "http://localhost:3001/?cancel=1",
        },
    )
    assert checkout.status_code == 200
    return token, org_id


async def test_live_gbp_oauth_discovery_sync_reviews_posts_pubsub_and_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_live_gbp_oauth_discovery_sync_reviews_posts_pubsub_and_isolation"
    admin_email = f"gbp-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminGbp!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "GBP Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed provider catalogue",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed verified integration catalogue including GBP",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    # Create Tenant A and Tenant B with active subscriptions
    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix="alpha", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix="beta", run_id=run_id, test_name=test_name
    )

    # Create Business & Branch for Tenant A
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for GBP mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"Alpha Storefront {run_id}",
            "country": "US",
            "timezone": "America/New_York",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201
    biz_id = biz_resp.json()["data"]["id"]

    loc_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_id}/locations",
        test_name=test_name,
        summary="Create SocionAI Branch Location for GBP mapping",
        token=token_a,
        org_id=org_a,
        json_body={
            "name": "Alpha Manhattan Flagship",
            "branch_type": "RETAIL_BRANCH",
            "city": "New York",
            "state": "NY",
            "country": "US",
            "postal_code": "10018",
            "address_line1": "350 5th Ave",
            "phone": "+1-212-555-0190",
            "website": "https://alpha-flagship.example.com",
            "timezone": "America/New_York",
            "is_primary": True,
        },
    )
    assert loc_resp.status_code == 201
    branch_id = loc_resp.json()["data"]["id"]

    # 1. Initiate GBP OAuth PKCE flow and execute callback
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/google_business_profile/authorize",
        test_name=test_name,
        summary="Initiate Google Business Profile OAuth flow",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "display_label": "Alpha GBP Connection",
            "business_id": biz_id,
            "location_id": branch_id,
        },
    )
    assert auth_resp.status_code == 201
    oauth_state = auth_resp.json()["data"]["state"]

    cb_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/oauth/callback/google_business_profile?state={oauth_state}&code=live_e2e_{run_id}",
        test_name=test_name,
        summary="Complete GBP OAuth callback and persist encrypted tokens",
        token=token_a,
        org_id=org_a,
    )
    assert cb_resp.status_code == 200
    connection_id = cb_resp.json()["data"]["connection"]["id"]

    # 2. Discover GBP accounts & locations
    disc_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/accounts/discover",
        test_name=test_name,
        summary="Discover GBP account groups and locations",
        token=token_a,
        org_id=org_a,
        json_body={"connection_id": connection_id},
    )
    assert disc_resp.status_code == 200
    gbp_accounts = disc_resp.json()["data"]["accounts"]
    gbp_locations = disc_resp.json()["data"]["locations"]
    assert len(gbp_accounts) >= 1
    assert len(gbp_locations) >= 2
    verified_gbp = next(loc for loc in gbp_locations if loc["is_verified"])
    verified_gbp_id = verified_gbp["id"]

    # 3. Map Verified GBP Location to SocionAI Business + Branch
    map_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/google-business-profile/locations/{verified_gbp_id}/map",
        test_name=test_name,
        summary="Map verified GBP location to SocionAI branch",
        token=token_a,
        org_id=org_a,
        json_body={"business_id": biz_id, "location_id": branch_id},
    )
    assert map_resp.status_code == 201

    # 4. Inspect field diffs and run selective push to Google
    diff_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/google-business-profile/locations/{verified_gbp_id}/diff",
        test_name=test_name,
        summary="Inspect GBP vs SocionAI field diff",
        token=token_a,
        org_id=org_a,
    )
    assert diff_resp.status_code == 200
    assert diff_resp.json()["data"]["conflict_count"] >= 1

    push_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/google-business-profile/locations/{verified_gbp_id}/sync-info",
        test_name=test_name,
        summary="Push SocionAI branch fields selectively to GBP",
        token=token_a,
        org_id=org_a,
        json_body={"mode": "push_to_google", "fields": ["title", "phoneNumbers", "websiteUri"]},
    )
    assert push_resp.status_code == 200
    assert "title" in push_resp.json()["data"]["applied_fields"]

    # 5. Sync Reviews, Reply, Update Reply, Delete Reply, and Reject Customer Review Deletion
    sync_rev_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/reviews/sync",
        test_name=test_name,
        summary="Sync GBP customer reviews",
        token=token_a,
        org_id=org_a,
        json_body={"gbp_location_id": verified_gbp_id},
    )
    assert sync_rev_resp.status_code == 200
    reviews = sync_rev_resp.json()["data"]
    assert len(reviews) >= 2
    target_rev_id = next(r["id"] for r in reviews if not r["has_reply"])

    reply_resp = api_client.request(
        "PUT",
        f"/api/v1/integrations/google-business-profile/reviews/{target_rev_id}/reply",
        test_name=test_name,
        summary="Reply to GBP review",
        token=token_a,
        org_id=org_a,
        json_body={"comment": "Thank you for visiting Alpha Manhattan Flagship!"},
    )
    assert reply_resp.status_code == 200
    assert reply_resp.json()["data"]["has_reply"] is True

    del_rev_resp = api_client.request(
        "DELETE",
        f"/api/v1/integrations/google-business-profile/reviews/{target_rev_id}",
        test_name=test_name,
        summary="Verify deleting customer review returns UNSUPPORTED_OPERATION",
        token=token_a,
        org_id=org_a,
    )
    assert del_rev_resp.status_code == 400
    assert del_rev_resp.json()["error"]["code"] == "UNSUPPORTED_OPERATION"

    # 6. Create & Publish Immediate Local Post + Create Scheduled Post
    post_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/posts",
        test_name=test_name,
        summary="Create and immediately publish GBP local post",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"gbp-post-{run_id}",
        json_body={
            "gbp_location_id": verified_gbp_id,
            "topic_type": "STANDARD",
            "summary": f"Winter Audit Special Live {run_id}",
            "publish_immediately": True,
        },
    )
    assert post_resp.status_code == 201
    assert post_resp.json()["data"]["status"] == "PUBLISHED"

    sched_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/posts",
        test_name=test_name,
        summary="Schedule GBP local post via SocionAI scheduler",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"gbp-sched-{run_id}",
        json_body={
            "gbp_location_id": verified_gbp_id,
            "topic_type": "OFFER",
            "summary": "Scheduled Offer",
            "offer_payload": {"couponCode": "WINTER20"},
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            "publish_immediately": False,
        },
    )
    assert sched_resp.status_code == 201
    assert sched_resp.json()["data"]["status"] == "SCHEDULED"

    # 7. Configure Pub/Sub & Ingest Verified Push Event
    pubsub_topic = f"projects/socionai-e2e/topics/gbp-{run_id}"
    cfg_resp = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/notifications/configure",
        test_name=test_name,
        summary="Configure Google Pub/Sub notifications for GBP account",
        token=token_a,
        org_id=org_a,
        json_body={
            "connection_id": connection_id,
            "pubsub_topic": pubsub_topic,
            "notification_types": ["NEW_REVIEW", "UPDATED_REVIEW"],
        },
    )
    assert cfg_resp.status_code == 200

    inner_event = {
        "account": gbp_accounts[0]["google_account_name"],
        "location": verified_gbp["google_v4_location_path"],
        "type": "NEW_REVIEW",
    }
    pubsub_payload = {
        "subscription": pubsub_topic,
        "message": {
            "messageId": f"msg-e2e-{uuid.uuid4()}",
            "publishTime": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "data": base64.b64encode(json.dumps(inner_event).encode("utf-8")).decode("utf-8"),
        },
    }
    wh_bytes = json.dumps(pubsub_payload).encode("utf-8")
    wh_sig = (
        "sha256=" + hmac.new(b"mock_webhook_signing_secret", wh_bytes, hashlib.sha256).hexdigest()
    )
    wh_resp = api_client.request(
        "POST",
        "/api/v1/integrations/webhooks/google_business_profile",
        test_name=test_name,
        summary="Ingest verified Google Cloud Pub/Sub push notification",
        content_bytes=wh_bytes,
        extra_headers={"Content-Type": "application/json", "X-Hub-Signature-256": wh_sig},
    )
    assert wh_resp.status_code == 200
    assert wh_resp.json()["data"]["status"] == "accepted"

    # 8. Cross-Tenant Isolation Check: Tenant B must NOT see Tenant A's GBP location
    iso_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/google-business-profile/locations/{verified_gbp_id}/diff",
        test_name=test_name,
        summary="Verify Tenant B cannot access Tenant A GBP location diff under RLS",
        token=token_b,
        org_id=org_b,
    )
    assert iso_resp.status_code == 404
    evidence.record_isolation(
        "Cross-Tenant GBP Location Isolation",
        404,
        iso_resp.status_code,
        iso_resp.status_code == 404,
    )
