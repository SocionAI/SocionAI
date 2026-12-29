"""
Test Suite: YouTube Data API v3 & Analytics API v2 HTTP Client, Adapter, OAuth 2.0 + PKCE,
Brand Account Selection, Separated Google OIDC Identity, 256 KB Resumable Uploads,
Validators, Quota Costing, Shorts Classification & WebSub XXE/HMAC Security.
Runs 100% deterministically against httpx.MockTransport and Sandbox mode (zero live API calls).
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.catalogue_data import (
    PROVIDER_KEY_ALIASES,
    PROVIDER_SEEDS_BY_KEY,
)
from app.modules.integrations.youtube.adapter import YouTubeAdapter
from app.modules.integrations.youtube.client import (
    YOUTUBE_QUOTA_COSTS,
    YouTubeHttpClient,
    parse_websub_atom_feed,
    verify_websub_hub_signature,
)
from app.modules.integrations.youtube.validators import (
    YOUTUBE_SCOPE_ANALYTICS_READONLY,
    YOUTUBE_SCOPE_FORCE_SSL,
    YOUTUBE_SCOPE_UPLOAD,
    classify_short_candidate,
    has_required_scopes,
    raise_unsupported_youtube_operation,
    validate_analytics_query,
    validate_external_media_url,
    validate_publish_schedule,
    validate_thumbnail_spec,
    validate_video_media_spec,
    validate_video_metadata,
)


def test_youtube_catalogue_specification_alias_and_quota_table() -> None:
    """Verifies canonical youtube seed, youtube_analytics alias, and current quota costs."""
    seed = PROVIDER_SEEDS_BY_KEY["youtube"]
    assert PROVIDER_KEY_ALIASES["youtube_analytics"] == "youtube"
    assert seed.extra_authorize_params.get("prompt") == "consent select_account"
    assert seed.extra_authorize_params.get("access_type") == "offline"
    assert seed.webhook_mode == "WEBSUB_ATOM"
    assert YOUTUBE_QUOTA_COSTS["videos.insert"] == 1
    assert YOUTUBE_QUOTA_COSTS["videos.update"] == 50
    assert YOUTUBE_QUOTA_COSTS["captions.insert"] == 400

    caps = {c.capability_key: c for c in seed.capabilities}
    assert caps["media.upload_video"].is_supported is True
    assert caps["analytics.read"].is_supported is True
    assert caps["streaming.live_management"].is_supported is False
    assert caps["channel.discover_brand_managers"].is_supported is False
    assert caps["shorts.dedicated_endpoint"].is_supported is False
    assert caps["analytics.targeted_impressions_ctr"].is_supported is False


def test_youtube_validators_upload_shorts_schedule_analytics_and_ssrf() -> None:
    """Checks 256 KB alignment, Shorts classification, publishAt rules, unavailable CTR & SSRF."""
    mime, size, chunk = validate_video_media_spec(
        mime_type="video/mp4", file_size_bytes=524288, chunk_size_bytes=262144
    )
    assert mime == "video/mp4"
    assert size == 524288
    assert chunk == 262144

    with pytest.raises(ValidationException):
        validate_video_media_spec(
            mime_type="video/mp4", file_size_bytes=500000, chunk_size_bytes=100000
        )

    assert classify_short_candidate(aspect_ratio="9:16", duration_seconds=60) is True
    assert classify_short_candidate(aspect_ratio="1:1", duration_seconds=180) is True
    assert classify_short_candidate(aspect_ratio="9:16", duration_seconds=181) is False
    assert classify_short_candidate(aspect_ratio="16:9", duration_seconds=45) is False

    future_dt = datetime.now(timezone.utc) + timedelta(hours=3)
    validate_publish_schedule(
        scheduled_at=future_dt, requested_privacy_status="public", use_native_publish_at=True
    )
    with pytest.raises(ValidationException):
        validate_publish_schedule(
            scheduled_at=future_dt, requested_privacy_status="unlisted", use_native_publish_at=True
        )

    validate_video_metadata(title="Valid Title", description="Clean description", tags=["a", "b"])
    with pytest.raises(ValidationException):
        validate_video_metadata(title="Bad <Title>", description="desc")

    _, warn = validate_thumbnail_spec(mime_type="image/jpeg", file_size_bytes=3 * 1024 * 1024)
    assert warn is not None

    q_metrics, q_dims, unavailable = validate_analytics_query(
        start_date=datetime(2026, 11, 1).date(),
        end_date=datetime(2026, 11, 15).date(),
        metrics=["views", "videoThumbnailImpressions", "videoThumbnailImpressionsClickRate"],
        dimensions=["day"],
    )
    assert q_metrics == ["views"]
    assert q_dims == ["day"]
    assert "videoThumbnailImpressions" in unavailable
    assert "videoThumbnailImpressionsClickRate" in unavailable

    with pytest.raises(BasePlatformException) as ssrf_exc:
        validate_external_media_url("http://169.254.169.254/latest/meta-data")
    assert ssrf_exc.value.status_code == 400

    assert has_required_scopes([YOUTUBE_SCOPE_FORCE_SSL], (YOUTUBE_SCOPE_UPLOAD,)) is True
    assert (
        has_required_scopes([YOUTUBE_SCOPE_FORCE_SSL], (YOUTUBE_SCOPE_ANALYTICS_READONLY,)) is False
    )


def test_youtube_unsupported_operations_return_422() -> None:
    """Explicitly rejects live streaming, Brand Account manager discovery & dedicated Shorts API."""
    for op in ("live_streaming", "brand_account_manager_discovery", "dedicated_shorts_endpoint"):
        with pytest.raises(BasePlatformException) as exc:
            raise_unsupported_youtube_operation(op)
        assert exc.value.code == "UNSUPPORTED_PROVIDER_OPERATION"
        assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_youtube_adapter_oauth_separate_identity_and_empty_channel() -> None:
    """Validates Brand Account OAuth URL, separated Google OIDC identity, and 0-channel accounts."""
    adapter = YouTubeAdapter(sandbox_mode=True)
    url = adapter.get_authorization_url(
        provider_key="youtube",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        client_id="cid_test",
        redirect_uri="http://localhost:3001/integrations/callback",
        state="state_abc",
        scopes=["openid", "https://www.googleapis.com/auth/youtube.readonly"],
        code_challenge="challenge_xyz",
    )
    assert "prompt=consent+select_account" in url
    assert "access_type=offline" in url
    assert "code_challenge_method=S256" in url

    google_id, channels = await adapter.discover_channels(
        access_token="tok_healthy", scopes=["https://www.googleapis.com/auth/youtube.readonly"]
    )
    assert google_id["email"] == "studio.owner@socionai.example.com"
    assert len(channels) == 2
    assert channels[0]["is_linked_brand_account"] is True

    empty_adapter = YouTubeAdapter(sandbox_mode=True, sandbox_scenario="no_channel")
    g_id, no_chans = await empty_adapter.discover_channels(access_token="tok_none", scopes=[])
    assert g_id["sub"]
    assert no_chans == []
    acct = await empty_adapter.get_connected_account(
        provider_key="youtube", access_token="tok_none", scopes=[]
    )
    assert acct.account_type == "GOOGLE_ACCOUNT_NO_CHANNEL"


@pytest.mark.asyncio
async def test_youtube_http_client_resumable_308_recovery_put_update_and_analytics() -> None:
    """Tests live HTTP paths using httpx.MockTransport including 308 Range offset resume."""
    requests_seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append((request.method, str(request.url)))
        url_str = str(request.url)
        if request.method == "POST" and "uploadType=resumable" in url_str:
            return httpx.Response(
                200,
                headers={
                    "Location": "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=live123"
                },
            )
        if request.method == "PUT" and "upload_id=live123" in url_str:
            content_range = request.headers.get("Content-Range", "")
            if content_range == "bytes */524288":
                return httpx.Response(308, headers={"Range": "bytes=0-262143"})
            if content_range.startswith("bytes 0-"):
                return httpx.Response(308, headers={"Range": "bytes=0-262143"})
            return httpx.Response(
                200,
                json={"id": "yt_live_999", "status": {"privacyStatus": "private"}},
            )
        if request.method == "PUT" and "/youtube/v3/videos" in url_str:
            body = json.loads(request.content.decode("utf-8"))
            assert body["snippet"]["title"] == "Updated Video"
            assert body["snippet"]["categoryId"] == "28"
            return httpx.Response(200, json=body)
        if request.method == "GET" and "youtubeanalytics.googleapis.com/v2/reports" in url_str:
            return httpx.Response(
                200,
                json={
                    "columnHeaders": [{"name": "day"}, {"name": "views"}],
                    "rows": [["2026-11-20", 320]],
                },
            )
        return httpx.Response(404, json={"error": {"message": "Not mocked"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as async_cli:
        yt_client = YouTubeHttpClient(http_client=async_cli)
        session_uri = await yt_client.initiate_resumable_upload(
            "tok_123",
            metadata_payload={"snippet": {"title": "Test"}, "status": {"privacyStatus": "private"}},
            content_length=524288,
        )
        assert "upload_id=live123" in session_uri

        chunk1 = await yt_client.upload_resumable_chunk(
            session_uri=session_uri,
            chunk_bytes=b"a" * 262144,
            start_byte=0,
            total_bytes=524288,
        )
        assert chunk1.completed is False
        assert chunk1.next_byte_offset == 262144

        resumed = await yt_client.query_resumable_upload_offset(
            session_uri=session_uri, total_bytes=524288
        )
        assert resumed.next_byte_offset == 262144

        chunk2 = await yt_client.upload_resumable_chunk(
            session_uri=session_uri,
            chunk_bytes=b"b" * 262144,
            start_byte=262144,
            total_bytes=524288,
        )
        assert chunk2.completed is True
        assert (chunk2.video_payload or {})["id"] == "yt_live_999"

        updated = await yt_client.update_video(
            "tok_123",
            video_id="yt_live_999",
            snippet={"title": "Updated Video", "categoryId": "28"},
            status_body={"privacyStatus": "public"},
        )
        assert updated["id"] == "yt_live_999"

        report = await yt_client.query_analytics_report(
            "tok_123",
            start_date="2026-11-20",
            end_date="2026-11-21",
            metrics=["views"],
            dimensions=["day"],
        )
        assert report["rows"][0][1] == 320


def test_websub_atom_xml_xxe_block_and_hmac_verification() -> None:
    """Ensures XXE declarations are blocked and X-Hub-Signature sha1 HMAC verifies correctly."""
    atom_xml = (
        b'<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
        b'xmlns="http://www.w3.org/2005/Atom">'
        b"<entry><yt:videoId>vid_abc</yt:videoId><yt:channelId>UC_xyz</yt:channelId>"
        b"<title>New Release</title><published>2026-11-26T10:00:00Z</published>"
        b"<updated>2026-11-26T10:05:00Z</updated>"
        b'<link rel="alternate" href="https://www.youtube.com/watch?v=vid_abc"/></entry></feed>'
    )
    events = parse_websub_atom_feed(atom_xml)
    assert len(events) == 1
    assert events[0]["channel_id"] == "UC_xyz"
    assert events[0]["video_id"] == "vid_abc"

    secret = "socionai_websub_secret"
    sig = "sha1=" + hmac.new(secret.encode(), atom_xml, hashlib.sha1).hexdigest()
    assert verify_websub_hub_signature(atom_xml, sig, secret) is True
    assert verify_websub_hub_signature(atom_xml, "sha1=deadbeef", secret) is False

    xxe_payload = (
        b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><feed/>'
    )
    with pytest.raises(ValueError):
        parse_websub_atom_feed(xxe_payload)
