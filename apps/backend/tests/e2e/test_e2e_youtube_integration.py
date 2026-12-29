"""
Backend E2E Suite: Live YouTube Data API v3, Analytics API v2 & Unified Calendar Flow
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.
Uses Sandbox Mode cleanly with zero live YouTube API calls.
"""

from __future__ import annotations

import os
import uuid

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_youtube_full_workflow_and_tenant_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Validates YouTube OAuth, discovery, upload lifecycle, comments, playlists, analytics & RLS."""
    test_name = "test_e2e_youtube_full_workflow_and_tenant_isolation"

    admin_email = f"yt-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminYt!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "YouTube Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed YouTube capabilities",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue with verified YouTube capabilities",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"yt_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"yt_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for YouTube Channel Mapping",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"SocionAI YouTube Studio {run_id}",
            "email": f"yt-studio.{run_id}@socionai.example.com",
            "phone": "+1-512-555-0144",
            "country": "US",
            "timezone": "America/Chicago",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201, biz_resp.text
    biz_a_id = biz_resp.json()["data"]["id"]

    # 1. Google OAuth Authorize (PKCE + select_account) & Callback
    auth_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/oauth/authorize",
        test_name=test_name,
        summary="Initiate YouTube Google OAuth with PKCE & select_account",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "include_analytics": True,
        },
    )
    assert auth_resp.status_code == 200, auth_resp.text
    state = auth_resp.json()["data"]["state"]
    assert "prompt=consent+select_account" in auth_resp.json()["data"]["authorization_url"]

    cb_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/oauth/callback",
        test_name=test_name,
        summary="Exchange Google OAuth code and discover YouTube channels",
        token=token_a,
        org_id=org_a,
        json_body={
            "state": state,
            "code": f"e2e_yt_code_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert cb_resp.status_code == 200, cb_resp.text

    # 2. List Discovered Channels & Map to Business
    channels_resp = api_client.request(
        "GET",
        "/api/v1/integrations/youtube/channels",
        test_name=test_name,
        summary="List connected YouTube channels & Google identity",
        token=token_a,
        org_id=org_a,
    )
    assert channels_resp.status_code == 200
    channels = channels_resp.json()["data"]
    assert len(channels) >= 1
    ch_id = channels[0]["id"]
    ext_channel_id = channels[0]["channel_id"]
    assert channels[0]["google_email"] == "studio.owner@socionai.example.com"

    map_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/mappings",
        test_name=test_name,
        summary="Map YouTube channel to SocionAI Business",
        token=token_a,
        org_id=org_a,
        json_body={
            "channel_db_id": ch_id,
            "business_id": biz_a_id,
            "is_default_for_publishing": True,
        },
    )
    assert map_resp.status_code == 201, map_resp.text

    # 3. Media Pre-sign + Complete + Short Upload & Processing Verification
    pre_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/media/presign",
        test_name=test_name,
        summary="Pre-sign 256 KB-aligned S3 upload session",
        token=token_a,
        org_id=org_a,
        json_body={
            "channel_db_id": ch_id,
            "original_filename": "e2e-short.mp4",
            "mime_type": "video/mp4",
            "file_size_bytes": 524288,
            "chunk_size_bytes": 262144,
        },
    )
    assert pre_resp.status_code == 201, pre_resp.text
    pre_data = pre_resp.json()["data"]
    assert "s3_key" not in pre_data

    comp_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/youtube/media/{pre_data['upload_session_id']}/complete",
        test_name=test_name,
        summary="Complete S3 media upload registration",
        token=token_a,
        org_id=org_a,
    )
    assert comp_resp.status_code == 200

    vid_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/videos",
        test_name=test_name,
        summary="Create & publish vertical Short with processing verification",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"e2e-yt-{run_id}",
        json_body={
            "channel_db_id": ch_id,
            "business_id": biz_a_id,
            "upload_session_id": pre_data["upload_session_id"],
            "title": "SocionAI E2E Product Short",
            "description": "End-to-end verified launch",
            "privacy_status": "public",
            "aspect_ratio": "9:16",
            "duration_seconds": 35,
            "publish_immediately": True,
        },
    )
    assert vid_resp.status_code == 201, vid_resp.text
    video_data = vid_resp.json()["data"]
    assert video_data["is_short_candidate"] is True
    assert video_data["lifecycle_status"] == "PUBLISHED"
    assert video_data["youtube_video_id"] is not None

    # 4. Comments Sync, Playlists, Analytics & WebSub Atom XML Ingestion
    comments_sync = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/comments/sync",
        test_name=test_name,
        summary="Sync channel comments & replies",
        token=token_a,
        org_id=org_a,
        json_body={"channel_db_id": ch_id, "video_db_id": video_data["id"]},
    )
    assert comments_sync.status_code == 200
    assert len(comments_sync.json()["data"]) >= 1

    playlist_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/playlists",
        test_name=test_name,
        summary="Create YouTube playlist",
        token=token_a,
        org_id=org_a,
        json_body={
            "channel_db_id": ch_id,
            "title": f"E2E Launch Series {run_id}",
            "privacy_status": "public",
        },
    )
    assert playlist_resp.status_code == 201
    playlist_id = playlist_resp.json()["data"]["id"]

    item_resp = api_client.request(
        "POST",
        f"/api/v1/integrations/youtube/playlists/{playlist_id}/items",
        test_name=test_name,
        summary="Add uploaded video to playlist",
        token=token_a,
        org_id=org_a,
        json_body={"youtube_video_id": video_data["youtube_video_id"]},
    )
    assert item_resp.status_code == 201

    analytics_resp = api_client.request(
        "POST",
        "/api/v1/integrations/youtube/analytics/query",
        test_name=test_name,
        summary="Query YouTube Analytics API v2 daily report",
        token=token_a,
        org_id=org_a,
        json_body={
            "channel_db_id": ch_id,
            "start_date": "2026-11-01",
            "end_date": "2026-11-10",
            "dimensions": ["day"],
        },
    )
    assert analytics_resp.status_code == 200
    assert len(analytics_resp.json()["data"]) >= 1

    # WebSub Atom XML push notification ingestion
    atom_payload = (
        f'<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
        f'xmlns="http://www.w3.org/2005/Atom">'
        f"<entry><yt:videoId>{video_data['youtube_video_id']}</yt:videoId>"
        f"<yt:channelId>{ext_channel_id}</yt:channelId>"
        f"<title>Updated Launch</title><updated>2026-11-26T12:00:00Z</updated>"
        f"</entry></feed>"
    ).encode("utf-8")
    import hashlib
    import hmac

    wb_secret = os.environ.get("YOUTUBE_WEBHOOK_SECRET", "")
    wb_headers = {"Content-Type": "application/atom+xml"}
    if wb_secret:
        wb_headers["X-Hub-Signature"] = (
            "sha1=" + hmac.new(wb_secret.encode("utf-8"), atom_payload, hashlib.sha1).hexdigest()
        )
    websub_post = api_client.request(
        "POST",
        "/api/v1/integrations/webhooks/youtube",
        test_name=test_name,
        summary="Ingest YouTube WebSub Atom XML push notification",
        content_bytes=atom_payload,
        extra_headers=wb_headers,
    )
    assert websub_post.status_code == 200, websub_post.text

    # 5. Unified Calendar & Cross-Tenant Isolation Check
    cal_a = api_client.request(
        "GET",
        "/api/v1/integrations/calendar",
        test_name=test_name,
        summary="Fetch unified cross-platform content calendar for Tenant A",
        token=token_a,
        org_id=org_a,
    )
    assert cal_a.status_code == 200
    assert any(item["provider_key"] == "youtube" for item in cal_a.json()["data"])

    channels_b = api_client.request(
        "GET",
        "/api/v1/integrations/youtube/channels",
        test_name=test_name,
        summary="Verify Tenant B cannot see Tenant A YouTube channels",
        token=token_b,
        org_id=org_b,
    )
    assert channels_b.status_code == 200
    assert channels_b.json()["data"] == []

    cross_vid = api_client.request(
        "GET",
        f"/api/v1/integrations/youtube/videos/{video_data['id']}",
        test_name=test_name,
        summary="Verify cross-tenant GET on Tenant A YouTube video returns 404",
        token=token_b,
        org_id=org_b,
    )
    assert cross_vid.status_code == 404
    evidence.record_isolation(
        scenario="Cross-tenant GET /api/v1/integrations/youtube/videos/{id}",
        expected_status=404,
        actual_status=cross_vid.status_code,
        passed=True,
    )
