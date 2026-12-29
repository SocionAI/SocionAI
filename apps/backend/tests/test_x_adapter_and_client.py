"""
Test Suite: X (Twitter) API v2 HTTP Client, Channel Adapter, OAuth 2.0 PKCE + BYOK,
Native v2 Chunked Media Upload (/2/media/upload/*), Validators, Rate Limits & Webhooks.
Runs 100% deterministically against httpx.MockTransport and Sandbox mode (zero live API calls).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.x.adapter import XAdapter
from app.modules.integrations.x.client import (
    XHttpClient,
    XProviderException,
    compute_x_crc_response_token,
    verify_x_webhook_signature,
)
from app.modules.integrations.x.validators import (
    compute_weighted_x_text_length,
    reject_unsupported_x_operation,
    validate_post_media_combination,
    validate_recent_search_window,
    validate_safe_external_url,
    validate_sync_interval_policy,
    validate_x_media_descriptor,
    validate_x_post_payload,
)


def test_x_catalogue_specification_and_unsupported_capabilities() -> None:
    """Verifies X catalogue uses api.x.com/2 endpoints, media.write scope, 1800s sync & unsupported flags."""
    seed = PROVIDER_SEEDS_BY_KEY["x"]
    assert seed.authorize_url == "https://x.com/i/oauth2/authorize"
    assert seed.token_url == "https://api.x.com/2/oauth2/token"
    assert seed.revoke_url == "https://api.x.com/2/oauth2/revoke"
    assert seed.discovery_endpoint == "https://api.x.com/2/users/me"
    assert seed.default_sync_interval_seconds == 1800
    assert "media.write" in seed.required_scopes
    assert "offline.access" in seed.required_scopes

    caps = {c.capability_key: c for c in seed.capabilities}
    assert caps["account.read"].is_supported is True
    assert caps["posts.create"].is_supported is True
    assert caps["media.upload"].is_supported is True
    assert caps["search.recent_7d"].is_supported is True
    assert caps["account.update_profile"].is_supported is False
    assert caps["search.historical_unrestricted"].is_supported is False


def test_x_validators_chars_media_ssrf_search_window_and_sync_floor() -> None:
    """Validates weighted t.co length, media byte caps, SSRF blocks, 7d search, and 1800s floor."""
    # Standard 280 chars vs 23-char URL weight
    text_with_long_url = "Check out " + "https://example.com/" + ("a" * 120)
    assert compute_weighted_x_text_length(text_with_long_url) == len("Check out ") + 23

    validate_x_post_payload(
        post_type="SINGLE",
        text=text_with_long_url,
        media_categories=[],
        in_reply_to_tweet_id=None,
        quote_tweet_id=None,
        thread_segments=None,
        reply_settings="everyone",
        is_premium=False,
    )

    with pytest.raises(ValidationException):
        validate_x_post_payload(
            post_type="SINGLE",
            text="x" * 281,
            media_categories=[],
            in_reply_to_tweet_id=None,
            quote_tweet_id=None,
            thread_segments=None,
            reply_settings=None,
            is_premium=False,
        )

    # Premium allows up to 25,000 chars
    validate_x_post_payload(
        post_type="SINGLE",
        text="p" * 1500,
        media_categories=[],
        in_reply_to_tweet_id=None,
        quote_tweet_id=None,
        thread_segments=None,
        reply_settings=None,
        is_premium=True,
    )

    # Media rules: <= 4 images <= 5MB; 1 GIF <= 15MB; no mixing video+image
    validate_x_media_descriptor(
        media_category="tweet_image", mime_type="image/png", size_bytes=1024
    )
    validate_x_media_descriptor(
        media_category="tweet_gif", mime_type="image/gif", size_bytes=10_000_000
    )
    with pytest.raises(ValidationException):
        validate_x_media_descriptor(
            media_category="tweet_image", mime_type="image/png", size_bytes=6 * 1024 * 1024
        )
    with pytest.raises(ValidationException):
        validate_post_media_combination(["tweet_video", "tweet_image"])

    # SSRF defense
    assert validate_safe_external_url("https://cdn.example.com/banner.png")
    with pytest.raises(ValidationException):
        validate_safe_external_url("http://169.254.169.254/latest/meta-data/")

    # Sync interval quota floor (1800s default; 300s only Pro/Enterprise or BYOK)
    with pytest.raises(ValidationException):
        validate_sync_interval_policy(
            requested_seconds=300, api_tier="PAY_PER_USE", uses_byok=False
        )
    assert (
        validate_sync_interval_policy(requested_seconds=300, api_tier="PAY_PER_USE", uses_byok=True)
        == 300
    )

    # 7-day search window check vs unsupported historical archive
    with pytest.raises(BasePlatformException) as exc:
        validate_recent_search_window(
            query_string="socionai",
            start_time=datetime.now(timezone.utc) - timedelta(days=14),
            api_tier="PAY_PER_USE",
        )
    assert exc.value.code == "UNSUPPORTED_PROVIDER_OPERATION"

    with pytest.raises(BasePlatformException) as exc2:
        reject_unsupported_x_operation("account.update_profile", "Deprecated v1.1")
    assert exc2.value.status_code == 422


@pytest.mark.asyncio
async def test_x_http_client_v2_endpoints_media_upload_and_error_translation() -> None:
    """Verifies X API v2 endpoints (never v1.1 upload.twitter.com) with httpx.MockTransport."""
    called_urls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called_urls.append((request.method, request.url.path))
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(
                200,
                json={
                    "token_type": "Bearer",
                    "expires_in": 7200,
                    "access_token": "x_live_access_123",
                    "refresh_token": "x_live_refresh_456",
                    "scope": "tweet.read tweet.write users.read offline.access media.write",
                },
            )
        if request.url.path.endswith("/users/me"):
            return httpx.Response(
                200,
                json={
                    "data": {
                        "id": "99887766",
                        "name": "SocionAI Official",
                        "username": "socionai_hq",
                        "verified": True,
                        "verified_type": "business",
                        "public_metrics": {
                            "followers_count": 5000,
                            "following_count": 120,
                            "tweet_count": 400,
                            "listed_count": 30,
                        },
                    }
                },
            )
        if request.url.path.endswith("/media/upload/initialize"):
            return httpx.Response(
                201, json={"data": {"id": "media_v2_9001", "media_key": "3_9001"}}
            )
        if "/media/upload/media_v2_9001/append" in request.url.path:
            return httpx.Response(204)
        if request.url.path.endswith("/media/upload/media_v2_9001/finalize"):
            return httpx.Response(
                200,
                json={
                    "data": {
                        "id": "media_v2_9001",
                        "processing_info": {"state": "pending", "check_after_secs": 1},
                    }
                },
            )
        if request.url.path.endswith("/media/upload"):
            return httpx.Response(
                200,
                json={"data": {"id": "media_v2_9001", "processing_info": {"state": "succeeded"}}},
            )
        if request.url.path.endswith("/tweets"):
            return httpx.Response(201, json={"data": {"id": "tw_101", "text": "Hello X v2"}})
        if request.url.path.endswith("/tweets/limited"):
            return httpx.Response(
                429,
                headers={"retry-after": "120", "x-rate-limit-remaining": "0"},
                json={"title": "Too Many Requests", "detail": "Rate limit hit"},
            )
        return httpx.Response(404, json={"detail": "Not Found"})

    transport = httpx.MockTransport(handler)
    client = XHttpClient(base_url="https://api.x.com/2", transport=transport)
    adapter = XAdapter(sandbox_mode=False, http_client=client)

    bundle = await adapter.exchange_authorization_code(
        provider_key="x",
        token_url="https://api.x.com/2/oauth2/token",
        code="auth_code_1",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="byok_cid",
        client_secret="byok_csec",
        code_verifier="pkce_verifier",
    )
    assert bundle.access_token == "x_live_access_123"
    assert bundle.expires_in_seconds == 7200
    assert "media.write" in bundle.granted_scopes

    acct = await adapter.get_connected_account(
        provider_key="x", access_token=bundle.access_token, scopes=bundle.granted_scopes
    )
    assert acct.provider_account_id == "99887766"
    assert acct.account_name == "socionai_hq"

    media_res = await adapter.upload_media_v2(
        access_token=bundle.access_token,
        media_category="tweet_video",
        mime_type="video/mp4",
        size_bytes=2048,
        payload_bytes=b"\x00" * 2048,
    )
    assert media_res["data"]["processing_info"]["state"] == "succeeded"

    tweet_res = await adapter.publish_tweet(
        access_token=bundle.access_token,
        text="Hello X v2",
        media_ids=["media_v2_9001"],
    )
    assert tweet_res["data"]["id"] == "tw_101"

    # Confirm strictly v2 media upload endpoints were called (zero upload.twitter.com/1.1)
    paths = [p for _, p in called_urls]
    assert "/2/media/upload/initialize" in paths
    assert "/2/media/upload/media_v2_9001/append" in paths
    assert "/2/media/upload/media_v2_9001/finalize" in paths
    assert all("1.1" not in p for p in paths)

    with pytest.raises(XProviderException) as rl_exc:
        await client.delete_tweet(access_token=bundle.access_token, tweet_id="limited")
    assert rl_exc.value.status_code == 429
    assert rl_exc.value.retry_after_seconds == 120


def test_x_webhook_crc_and_hmac_verification() -> None:
    """Verifies CRC GET sha256=<base64> response and X-Twitter-Webhooks-Signature POST verification."""
    secret = "x_byok_webhook_secret"
    crc_token = "crc_nonce_xyz"
    expected_digest = base64.b64encode(
        hmac.new(secret.encode("utf-8"), crc_token.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")
    assert compute_x_crc_response_token(crc_token, secret) == f"sha256={expected_digest}"

    payload = json.dumps(
        {
            "for_user_id": "99887766",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tweet_create_events": [{"id_str": "1888111"}],
        }
    ).encode("utf-8")
    good_sig = "sha256=" + base64.b64encode(
        hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()
    ).decode("utf-8")
    assert verify_x_webhook_signature(payload, good_sig, secret) is True
    assert verify_x_webhook_signature(payload, "sha256=invalid", secret) is False

    adapter = XAdapter(sandbox_mode=False)
    verified = adapter.verify_webhook(
        provider_key="x",
        payload_bytes=payload,
        headers={"X-Twitter-Webhooks-Signature": good_sig},
        signing_secret=secret,
    )
    assert verified.is_valid is True
    assert verified.route_key == "99887766"
    assert verified.event_id == "1888111"
