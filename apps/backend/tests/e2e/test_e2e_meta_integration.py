"""
Backend E2E Suite: Live Meta (Facebook Pages & Instagram Professional) End-to-End Flow
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.
Uses Sandbox Mode (ENABLE_SANDBOX_MODE=True) cleanly with zero live Meta API calls.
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


async def test_e2e_meta_social_lifecycle_and_rls_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Validates Meta OAuth, Page/IG discovery, Business mapping, cross-platform publishing, moderation & RLS."""
    test_name = "test_e2e_meta_social_lifecycle_and_rls_isolation"

    admin_email = f"meta-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminMeta!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Meta Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed v27.0 Meta capabilities",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with Meta v27.0 capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"meta_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"meta_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    # 1. Seed business for Tenant A & verify Meta capabilities via alias meta_facebook
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for Meta social mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"SocionAI Meta Studio {run_id}",
            "email": f"studio.{run_id}@socionai.example.com",
            "phone": "+1-512-555-0190",
            "country": "US",
            "timezone": "America/Chicago",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201
    business_id = biz_resp.json()["data"]["id"]

    cap_resp = api_client.request(
        "GET",
        "/api/v1/integrations/meta/capabilities?platform=all",
        test_name=test_name,
        summary="Verify Meta Facebook & Instagram capabilities & unsupported markers",
        token=token_a,
        org_id=org_a,
    )
    assert cap_resp.status_code == 200
    caps = {c["capability_key"]: c for c in cap_resp.json()["data"]}
    assert caps["posts.create_personal_profile"]["is_supported"] is False
    assert caps["stories.link_stickers"]["is_supported"] is False

    # 2. Authorize & Callback via Meta OAuth proxy (reusing Prompt 17 Vault + Discovery)
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/meta/oauth/authorize",
        test_name=test_name,
        summary="Initiate Meta OAuth authorization with meta_facebook",
        token=token_a,
        org_id=org_a,
        json_body={
            "provider_key": "meta_facebook",
            "business_id": business_id,
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "auth_flow": "FACEBOOK_LOGIN",
        },
    )
    assert auth_resp.status_code == 200
    state = auth_resp.json()["data"]["state"]

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/meta/oauth/callback",
        test_name=test_name,
        summary="Complete Meta OAuth callback & discover FB Pages + IG Professional accounts",
        token=token_a,
        org_id=org_a,
        json_body={
            "provider_key": "meta_facebook",
            "state": state,
            "code": f"meta_sandbox_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert cb_resp.status_code == 200

    # 3. Verify discovered Pages & IG accounts (never exposing Page tokens)
    pages_resp = api_client.request(
        "GET",
        "/api/v1/integrations/meta/facebook/pages",
        test_name=test_name,
        summary="List discovered Facebook Pages without plaintext Page tokens",
        token=token_a,
        org_id=org_a,
    )
    assert pages_resp.status_code == 200
    pages = pages_resp.json()["data"]
    assert len(pages) >= 1
    assert "page_access_token_encrypted" not in pages[0]
    page_db_id = pages[0]["id"]
    ext_page_id = pages[0]["page_id"]

    ig_resp = api_client.request(
        "GET",
        "/api/v1/integrations/meta/instagram/accounts",
        test_name=test_name,
        summary="List discovered Instagram Business/Creator accounts",
        token=token_a,
        org_id=org_a,
    )
    assert ig_resp.status_code == 200
    igs = ig_resp.json()["data"]
    assert len(igs) >= 1
    assert igs[0]["account_type"] in ("BUSINESS", "MEDIA_CREATOR")
    ig_db_id = igs[0]["id"]

    # 4. Map Page & IG Account to SocionAI Business
    map_fb = api_client.request(
        "POST",
        "/api/v1/integrations/meta/mappings",
        test_name=test_name,
        summary="Map Facebook Page to SocionAI Business",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": business_id,
            "platform": "FACEBOOK_PAGE",
            "facebook_page_db_id": page_db_id,
        },
    )
    assert map_fb.status_code == 201

    map_ig = api_client.request(
        "POST",
        "/api/v1/integrations/meta/mappings",
        test_name=test_name,
        summary="Map Instagram Professional account to SocionAI Business",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": business_id,
            "platform": "INSTAGRAM",
            "instagram_account_db_id": ig_db_id,
        },
    )
    assert map_ig.status_code == 201

    # 5. Cross-Platform Social Publish + Reject post-publish IG caption edit + Schedule post
    pub_resp = api_client.request(
        "POST",
        "/api/v1/integrations/meta/posts",
        test_name=test_name,
        summary="Publish cross-platform campaign to FB Page and IG Professional",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"meta-pub-{run_id}",
        json_body={
            "business_id": business_id,
            "caption": f"Autumn Growth Release {run_id}",
            "media_items": [
                {
                    "url": "https://cdn.example.com/autumn-banner.jpg",
                    "media_kind": "IMAGE",
                    "aspect_ratio": 1.0,
                }
            ],
            "destinations": [
                {
                    "platform": "FACEBOOK_PAGE",
                    "facebook_page_db_id": page_db_id,
                    "media_type": "PHOTO",
                },
                {
                    "platform": "INSTAGRAM",
                    "instagram_account_db_id": ig_db_id,
                    "media_type": "PHOTO",
                },
            ],
            "publish_now": True,
        },
    )
    assert pub_resp.status_code == 201
    pub_data = pub_resp.json()["data"]
    assert pub_data["workflow_status"] == "PUBLISHED"
    assert len(pub_data["targets"]) == 2
    post_id = pub_data["id"]

    # IG caption edit after publish MUST be rejected (422)
    edit_ig = api_client.request(
        "PATCH",
        f"/api/v1/integrations/meta/posts/{post_id}",
        test_name=test_name,
        summary="Verify published Instagram caption editing is rejected per Meta API rules",
        token=token_a,
        org_id=org_a,
        json_body={"caption": "Forbidden post-publish caption edit"},
    )
    assert edit_ig.status_code == 422

    # Scheduled future post
    sched_resp = api_client.request(
        "POST",
        "/api/v1/integrations/meta/posts",
        test_name=test_name,
        summary="Create scheduled Facebook Page link post",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"meta-sched-{run_id}",
        json_body={
            "business_id": business_id,
            "caption": f"Scheduled Launch {run_id}",
            "link_url": "https://socionaigrowth.example.com/launch",
            "destinations": [
                {
                    "platform": "FACEBOOK_PAGE",
                    "facebook_page_db_id": page_db_id,
                    "media_type": "LINK",
                }
            ],
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            "publish_now": False,
        },
    )
    assert sched_resp.status_code == 201
    assert sched_resp.json()["data"]["workflow_status"] == "SCHEDULED"

    # 6. Sync Comments + Manual Reply + Hide + Verified Insights ('views')
    sync_comments = api_client.request(
        "POST",
        "/api/v1/integrations/meta/comments/sync",
        test_name=test_name,
        summary="Synchronize Facebook & Instagram comments",
        token=token_a,
        org_id=org_a,
        json_body={},
    )
    assert sync_comments.status_code == 200
    comments = sync_comments.json()["data"]
    assert len(comments) >= 1
    first_comment_id = comments[0]["id"]

    reply_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/meta/comments/{first_comment_id}/reply",
        test_name=test_name,
        summary="Submit manual operator reply to Meta comment",
        token=token_a,
        org_id=org_a,
        json_body={"message": "Thanks for visiting our Austin studio!"},
    )
    assert reply_resp.status_code == 200
    assert reply_resp.json()["data"]["reply_status"] == "REPLIED"

    hide_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/meta/comments/{first_comment_id}/hide",
        test_name=test_name,
        summary="Hide comment via manual moderation action",
        token=token_a,
        org_id=org_a,
    )
    assert hide_resp.status_code == 200
    assert hide_resp.json()["data"]["is_hidden"] is True

    ins_resp = api_client.request(
        "POST",
        "/api/v1/integrations/meta/insights/sync",
        test_name=test_name,
        summary="Sync verified Meta Insights (views, reach, page_follows)",
        token=token_a,
        org_id=org_a,
        json_body={"period": "day"},
    )
    assert ins_resp.status_code == 200
    ins_metrics = {item["metric_name"] for item in ins_resp.json()["data"]}
    assert "views" in ins_metrics
    assert "page_follows" in ins_metrics

    # 7. Meta Webhook Challenge & Signed Event Ingestion (X-Hub-Signature-256)
    ch_resp = api_client.request(
        "GET",
        (
            "/api/v1/integrations/meta/webhooks"
            f"?hub.mode=subscribe&hub.verify_token=mock_meta_verify_token&hub.challenge=meta_ch_{run_id}"
        ),
        test_name=test_name,
        summary="Verify Meta webhook hub.challenge handshake",
    )
    assert ch_resp.status_code == 200
    assert ch_resp.text == f"meta_ch_{run_id}"

    wh_payload = {
        "object": "page",
        "entry": [
            {
                "id": ext_page_id,
                "time": int(datetime.now(timezone.utc).timestamp()),
                "changes": [
                    {
                        "field": "feed",
                        "value": {
                            "item": "comment",
                            "comment_id": f"wh_cmt_{uuid.uuid4()}",
                            "post_id": f"{ext_page_id}_1",
                            "message": "Inbound verified Meta webhook comment",
                        },
                    }
                ],
            }
        ],
    }
    wh_bytes = json.dumps(wh_payload).encode("utf-8")
    wh_sig = (
        "sha256=" + hmac.new(b"mock_webhook_signing_secret", wh_bytes, hashlib.sha256).hexdigest()
    )
    wh_post = api_client.request(
        "POST",
        "/api/v1/integrations/meta/webhooks",
        test_name=test_name,
        summary="Ingest verified signed Meta Page webhook",
        content_bytes=wh_bytes,
        extra_headers={"Content-Type": "application/json", "X-Hub-Signature-256": wh_sig},
    )
    assert wh_post.status_code == 200
    assert wh_post.json()["data"]["status"] == "accepted"

    # 8. Cross-Tenant Isolation Check: Tenant B must NOT see Tenant A's Meta post under RLS
    iso_resp = api_client.request(
        "GET",
        f"/api/v1/integrations/meta/posts/{post_id}",
        test_name=test_name,
        summary="Verify Tenant B cannot read Tenant A Meta social post under RLS",
        token=token_b,
        org_id=org_b,
    )
    assert iso_resp.status_code == 404
    evidence.record_isolation(
        "Cross-Tenant Meta Social Post Isolation",
        404,
        iso_resp.status_code,
        iso_resp.status_code == 404,
    )
