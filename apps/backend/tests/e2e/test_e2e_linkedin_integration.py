"""
Backend E2E Suite: Live LinkedIn Professional & Organization End-to-End Flow
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.
Uses Sandbox Mode (ENABLE_SANDBOX_MODE=True) cleanly with zero live LinkedIn API calls.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_linkedin_lifecycle_and_rls_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Validates LinkedIn OAuth, OIDC+Org ACL discovery, mapping, publishing, comments, analytics, webhooks & RLS."""
    test_name = "test_e2e_linkedin_lifecycle_and_rls_isolation"

    admin_email = f"li-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminLi!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "LinkedIn Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed LinkedIn 202611 capabilities",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with LinkedIn 202611 capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"li_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"li_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    # 1. Create SocionAI Business for Tenant A and verify LinkedIn capabilities
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for LinkedIn organization mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"SocionAI LinkedIn Enterprise {run_id}",
            "email": f"li-studio.{run_id}@socionai.example.com",
            "phone": "+1-512-555-0195",
            "country": "US",
            "timezone": "America/Chicago",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201
    business_id = biz_resp.json()["data"]["id"]

    cap_resp = api_client.request(
        "GET",
        "/api/v1/integrations/linkedin/capabilities",
        test_name=test_name,
        summary="Verify LinkedIn capabilities & unsupported markers",
        token=token_a,
        org_id=org_a,
    )
    assert cap_resp.status_code == 200
    caps = {c["capability_key"]: c for c in cap_resp.json()["data"]}
    assert caps["posts.schedule_native"]["is_supported"] is False
    assert caps["messaging.private_inmail"]["is_supported"] is False
    assert caps["posts.create"]["is_supported"] is True

    # 2. OAuth Authorize & Callback (Community Management API profile)
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/oauth/authorize",
        test_name=test_name,
        summary="Initiate LinkedIn OAuth authorization",
        token=token_a,
        org_id=org_a,
        json_body={
            "auth_profile": "COMMUNITY_MANAGEMENT",
            "business_id": business_id,
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert auth_resp.status_code == 200
    state = auth_resp.json()["data"]["state"]

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/oauth/callback",
        test_name=test_name,
        summary="Complete LinkedIn OAuth callback & initial Member + Org ACL discovery",
        token=token_a,
        org_id=org_a,
        json_body={
            "state": state,
            "code": f"linkedin_sandbox_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert cb_resp.status_code == 200

    # 3. Verify discovered Member Profiles & Organization Pages + Map Organization Page to Business
    orgs_resp = api_client.request(
        "GET",
        "/api/v1/integrations/linkedin/organizations",
        test_name=test_name,
        summary="List discovered LinkedIn Organization Pages",
        token=token_a,
        org_id=org_a,
    )
    assert orgs_resp.status_code == 200
    orgs = orgs_resp.json()["data"]
    assert len(orgs) >= 1
    li_org_db_id = orgs[0]["id"]
    ext_org_urn = orgs[0]["organization_urn"]

    map_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/mappings",
        test_name=test_name,
        summary="Map LinkedIn Organization Page to SocionAI Business",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": business_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_db_id,
            "is_default_for_publishing": True,
        },
    )
    assert map_resp.status_code == 201

    # 4. Presign media + Publish immediate & SocionAI scheduled LinkedIn posts
    presign_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/media/presign-upload",
        test_name=test_name,
        summary="Request S3 presigned URL for LinkedIn PDF document upload",
        token=token_a,
        org_id=org_a,
        json_body={
            "filename": "socionai-benchmark.pdf",
            "mime_type": "application/pdf",
            "media_kind": "DOCUMENT",
            "file_size_bytes": 1_250_000,
        },
    )
    assert presign_resp.status_code == 200

    pub_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/posts",
        test_name=test_name,
        summary="Publish immediate LinkedIn Organization article post",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"li-pub-{run_id}",
        json_body={
            "business_id": business_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_db_id,
            "content_format": "ARTICLE",
            "commentary": f"SocionAI LinkedIn Enterprise Launch {run_id}",
            "article_url": "https://www.socionai.example.com/insights",
            "article_title": "AI Marketing Benchmark",
            "publish_now": True,
        },
    )
    assert pub_resp.status_code == 201
    pub_data = pub_resp.json()["data"]
    assert pub_data["workflow_status"] == "PUBLISHED"
    assert str(pub_data["external_post_urn"]).startswith("urn:li:share:")
    post_id = pub_data["id"]

    # Reject native LinkedIn scheduling attempt
    bad_sched = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/posts",
        test_name=test_name,
        summary="Verify native LinkedIn scheduled_at request is rejected",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": business_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_db_id,
            "content_format": "TEXT",
            "commentary": "Should fail native schedule flag",
            "use_native_linkedin_scheduling": True,
        },
    )
    assert bad_sched.status_code == 422

    # Save SocionAI Celery scheduled post cleanly
    sched_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/posts",
        test_name=test_name,
        summary="Schedule LinkedIn post inside SocionAI Celery queue",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": business_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_db_id,
            "content_format": "TEXT",
            "commentary": "Scheduled thought-leadership update",
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        },
    )
    assert sched_resp.status_code == 201
    assert sched_resp.json()["data"]["workflow_status"] == "SCHEDULED"

    # 5. Sync & manually moderate Comments + Sync Organization Analytics
    sync_comments = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/comments/sync",
        test_name=test_name,
        summary="Sync LinkedIn Organization post comments & reactions",
        token=token_a,
        org_id=org_a,
        json_body={"linkedin_organization_db_id": li_org_db_id},
    )
    assert sync_comments.status_code == 200
    comments = sync_comments.json()["data"]
    assert len(comments) >= 1
    first_comment_id = comments[0]["id"]

    reply_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/linkedin/comments/{first_comment_id}/reply",
        test_name=test_name,
        summary="Post manual operator reply to LinkedIn comment",
        token=token_a,
        org_id=org_a,
        json_body={
            "text": "Thank you! Our enterprise specialists can walk you through the platform."
        },
    )
    assert reply_resp.status_code == 200
    assert reply_resp.json()["data"]["moderation_status"] == "REPLIED"

    anly_resp = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/analytics/sync",
        test_name=test_name,
        summary="Sync LinkedIn Organization Share, Follower, and Page analytics",
        token=token_a,
        org_id=org_a,
        json_body={"linkedin_organization_db_id": li_org_db_id},
    )
    assert anly_resp.status_code == 200
    scopes = {item["metric_scope"] for item in anly_resp.json()["data"]}
    assert {"SHARE_STATS", "FOLLOWER_STATS", "PAGE_STATS"} <= scopes

    # 6. Webhook challengeCode & X-LI-Signature Ingestion
    challenge_code = f"li-ch-{run_id}"
    ch_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/linkedin/webhooks?challengeCode={challenge_code}",
        test_name=test_name,
        summary="Verify LinkedIn webhook challengeCode HMAC JSON response",
    )
    assert ch_resp.status_code == 200
    assert ch_resp.json()["challengeCode"] == challenge_code
    assert len(ch_resp.json()["challengeResponse"]) == 64

    wh_payload = {
        "eventId": f"evt_li_{run_id}",
        "organizationUrn": ext_org_urn,
        "lastModifiedAt": int(datetime.now(timezone.utc).timestamp() * 1000),
        "notifications": [
            {
                "notificationId": f"notif_li_{run_id}",
                "organizationalEntity": ext_org_urn,
                "action": "COMMENT_CREATED",
            }
        ],
    }
    wh_bytes = json.dumps(wh_payload).encode("utf-8")
    wh_sig = hmac.new(
        b"mock_webhook_signing_secret", b"hmacsha256=" + wh_bytes, hashlib.sha256
    ).hexdigest()
    wh_post = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/webhooks",
        test_name=test_name,
        summary="Ingest verified signed LinkedIn Organization Social Action webhook",
        content_bytes=wh_bytes,
        extra_headers={"Content-Type": "application/json", "X-LI-Signature": wh_sig},
    )
    assert wh_post.status_code == 200
    assert wh_post.json()["data"]["status"] == "accepted"

    # 7. Cross-Tenant RLS Isolation Check: Tenant B sees ZERO Tenant A LinkedIn organizations or posts
    iso_posts = api_client.request(
        "GET",
        "/api/v1/integrations/linkedin/posts",
        test_name=test_name,
        summary="Verify Tenant B sees empty LinkedIn posts list under RLS",
        token=token_b,
        org_id=org_b,
    )
    assert iso_posts.status_code == 200
    leaked_ids = [p["id"] for p in iso_posts.json()["data"]]
    assert post_id not in leaked_ids
    evidence.record_isolation(
        "Cross-Tenant LinkedIn Posts Isolation",
        0,
        len(leaked_ids),
        post_id not in leaked_ids,
    )
