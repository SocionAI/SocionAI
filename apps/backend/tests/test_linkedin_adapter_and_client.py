"""
Test Suite: LinkedIn HTTP Client, Channel Adapter, OAuth/OIDC, Partner Refresh Token Handling,
Multi-Step Asset Uploads, Eligibility & Media Validators, Rate Limits, and Webhook HMAC.
Runs 100% deterministically against httpx.MockTransport and Sandbox mode (zero live API calls).
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone

import httpx
import pytest

from app.core.exceptions import ValidationException
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.linkedin.adapter import LinkedInAdapter
from app.modules.integrations.linkedin.client import (
    LinkedInHttpClient,
    LinkedInProviderException,
    compute_linkedin_webhook_challenge_response,
    verify_linkedin_webhook_signature,
)
from app.modules.integrations.linkedin.validators import (
    build_rest_posts_payload,
    validate_linkedin_post_payload,
    validate_member_analytics_eligibility,
    validate_organization_publish_eligibility,
)


def test_linkedin_catalogue_specification_and_unsupported_capabilities() -> None:
    """Verifies LinkedIn catalogue uses active 202611 API version, 900s sync, and blocks unsupported APIs."""
    seed = PROVIDER_SEEDS_BY_KEY["linkedin"]
    assert seed.api_version == "202611"
    assert seed.default_sync_interval_seconds == 900
    assert seed.webhook_supported is True

    caps = {c.capability_key: c for c in seed.capabilities}
    assert caps["posts.schedule_native"].is_supported is False
    assert caps["messaging.private_inmail"].is_supported is False
    assert caps["locations.read"].is_supported is True
    assert caps["posts.create"].is_supported is True
    assert caps["media.upload_image"].is_supported is True
    assert caps["media.upload_video"].is_supported is True
    assert caps["media.upload_document"].is_supported is True
    assert caps["engagement.comments.moderate"].is_supported is True
    assert caps["analytics.read"].is_supported is True
    assert caps["analytics.member_posts"].api_availability == "REQUIRES_ENTERPRISE_TIER"


@pytest.mark.asyncio
async def test_linkedin_http_client_headers_discovery_media_upload_and_quota_error() -> None:
    """Verifies mandatory LinkedIn-Version & X-Restli-Protocol-Version headers and /rest/* protocol."""
    recorded_headers: list[dict[str, str]] = []
    recorded_paths: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        recorded_paths.append((request.method, request.url.path))
        recorded_headers.append({k.lower(): v for k, v in request.headers.items()})

        if request.url.path.endswith("/oauth/v2/accessToken"):
            return httpx.Response(
                200,
                json={
                    "access_token": "li_live_tok_abc",
                    "expires_in": 5184000,
                    "refresh_token": "li_live_ref_xyz",
                    "refresh_token_expires_in": 31536000,
                    "scope": "rw_organization_admin r_organization_social w_organization_social",
                },
            )
        if request.url.path.endswith("/v2/userinfo"):
            return httpx.Response(
                200,
                json={
                    "sub": "sub_12345",
                    "name": "Priya Sharma",
                    "email": "priya@socionai.example.com",
                },
            )
        if request.url.path.endswith("/rest/organizationAcls"):
            return httpx.Response(
                200,
                json={
                    "elements": [
                        {
                            "organization": "urn:li:organization:990011",
                            "role": "ADMINISTRATOR",
                            "state": "APPROVED",
                        }
                    ]
                },
            )
        if request.url.path.endswith("/rest/organizations/990011"):
            return httpx.Response(
                200,
                json={
                    "id": 990011,
                    "localizedName": "SocionAI Live Corp",
                    "vanityName": "socionai-live",
                },
            )
        if "/rest/networkSizes/" in request.url.path:
            return httpx.Response(200, json={"firstDegreeSize": 18500})
        if request.url.path.endswith("/rest/videos") and "finalizeUpload" in str(request.url):
            return httpx.Response(200, json={})
        if request.url.path.endswith("/rest/videos"):
            return httpx.Response(
                200,
                json={
                    "value": {
                        "video": "urn:li:video:v881",
                        "uploadToken": "tok_v881",
                        "uploadInstructions": [
                            {"uploadUrl": "https://upload.linkedin.example.com/p1"}
                        ],
                    }
                },
            )
        if request.url.host == "upload.linkedin.example.com":
            return httpx.Response(200, text="OK")
        if request.url.path.endswith("/rest/posts"):
            return httpx.Response(
                201,
                headers={"x-restli-id": "urn:li:share:778899"},
                json={},
            )
        if request.url.path.endswith("/rest/organizationalEntityShareStatistics"):
            return httpx.Response(
                429,
                headers={"Retry-After": "1200"},
                json={"message": "Application day rate limit reached", "serviceErrorCode": 100},
            )
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handler)
    client = LinkedInHttpClient(api_version="202611", transport=transport)
    adapter = LinkedInAdapter(sandbox_mode=False, http_client=client)

    bundle = await adapter.exchange_authorization_code(
        provider_key="linkedin",
        token_url="https://www.linkedin.com/oauth/v2/accessToken",
        code="auth_code_123",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid",
        client_secret="csec",
    )
    assert bundle.access_token == "li_live_tok_abc"
    assert bundle.refresh_token == "li_live_ref_xyz"
    assert bundle.expires_in_seconds == 5184000
    assert bundle.refresh_expires_in_seconds == 31536000

    members, orgs = await adapter.discover_linkedin_assets(
        access_token=bundle.access_token,
        scopes=["openid", "profile", "rw_organization_admin", "w_organization_social"],
    )
    assert len(members) == 1
    assert members[0]["person_urn"] == "urn:li:person:sub_12345"
    assert len(orgs) == 1
    assert orgs[0]["organization_urn"] == "urn:li:organization:990011"
    assert orgs[0]["followers_count"] == 18500

    pub = await adapter.publish_post(
        access_token=bundle.access_token,
        target_type="ORGANIZATION",
        author_urn="urn:li:organization:990011",
        content_format="VIDEO",
        commentary="Enterprise AI Product Launch Video",
        visibility="PUBLIC",
        media_items=[
            {
                "url": "https://cdn.example.com/launch.mp4",
                "media_kind": "VIDEO",
                "mime_type": "video/mp4",
                "file_size_bytes": 1_000_000,
                "binary_bytes": b"mp4-binary",
            }
        ],
        acl_roles=["ADMINISTRATOR"],
        can_publish_org=True,
    )
    assert pub["post_urn"] == "urn:li:share:778899"
    assert pub["uploaded_asset_urns"] == ["urn:li:video:v881"]

    # Confirm REST calls injected LinkedIn-Version & X-Restli-Protocol-Version headers
    rest_calls = [
        hdr
        for (_, path), hdr in zip(recorded_paths, recorded_headers, strict=False)
        if path.startswith("/rest/")
    ]
    assert rest_calls
    for hdr in rest_calls:
        assert hdr.get("linkedin-version") == "202611"
        assert hdr.get("x-restli-protocol-version") == "2.0.0"

    # Confirm 429 quota exhaustion is translated into LinkedInProviderException
    with pytest.raises(LinkedInProviderException) as exc_info:
        await adapter.fetch_organization_analytics(
            access_token=bundle.access_token,
            organization_urn="urn:li:organization:990011",
        )
    assert exc_info.value.status_code == 429
    assert exc_info.value.retry_after_seconds == 1200


@pytest.mark.asyncio
async def test_linkedin_adapter_self_serve_vs_partner_refresh_and_webhook_hmac() -> None:
    """Verifies self-serve tokens omit refresh_token cleanly & X-LI-Signature / challengeCode HMAC work."""
    adapter = LinkedInAdapter(sandbox_mode=True, sandbox_scenario="healthy")

    self_serve = await adapter.exchange_authorization_code(
        provider_key="linkedin",
        token_url="https://www.linkedin.com/oauth/v2/accessToken",
        code="oidc_only_code",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid",
        client_secret="csec",
        scopes=["openid", "profile", "email", "w_member_social"],
    )
    assert self_serve.refresh_token is None
    assert self_serve.refresh_expires_in_seconds is None

    # Webhook GET challengeCode HMAC verification
    challenge_code = "890e4665-4dfe-4ab1-b689-ed553bceeed0"
    secret = "li_webhook_secret_key"
    expected_resp = hmac.new(
        secret.encode("utf-8"), challenge_code.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    assert compute_linkedin_webhook_challenge_response(challenge_code, secret) == expected_resp

    # Webhook POST X-LI-Signature verification (literal 'hmacsha256=' prefix + raw bytes)
    raw_body = json.dumps(
        {
            "eventId": "evt_li_101",
            "organizationUrn": "urn:li:organization:990011",
            "lastModifiedAt": int(datetime.now(timezone.utc).timestamp() * 1000),
            "notifications": [
                {
                    "notificationId": "notif_1",
                    "organizationalEntity": "urn:li:organization:990011",
                    "action": "COMMENT_CREATED",
                }
            ],
        }
    ).encode("utf-8")
    valid_sig = hmac.new(
        secret.encode("utf-8"), b"hmacsha256=" + raw_body, hashlib.sha256
    ).hexdigest()

    assert verify_linkedin_webhook_signature(raw_body, valid_sig, secret) is True
    assert verify_linkedin_webhook_signature(raw_body, "bad_sig_hex", secret) is False

    ver_ok = adapter.verify_webhook(
        provider_key="linkedin",
        payload_bytes=raw_body,
        headers={"x-li-signature": valid_sig},
        signing_secret=secret,
    )
    assert ver_ok.is_valid is True
    assert ver_ok.route_key == "urn:li:organization:990011"
    assert ver_ok.event_type == "COMMENT_CREATED"

    ver_bad = adapter.verify_webhook(
        provider_key="linkedin",
        payload_bytes=raw_body,
        headers={"x-li-signature": "tampered"},
        signing_secret=secret,
    )
    assert ver_bad.is_valid is False


def test_linkedin_validators_enforce_ssrf_formats_roles_and_unsupported_actions() -> None:
    """Rejects SSRF URLs, native scheduling, invalid media/poll constraints, non-admin ACL, & unscoped analytics."""
    with pytest.raises(ValidationException, match="native scheduled_at"):
        validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="TEXT",
            commentary="Scheduled promo",
            visibility="PUBLIC",
            article_url=None,
            media_items=[],
            poll_options={},
            use_native_scheduling=True,
        )

    with pytest.raises(ValidationException, match="SSRF"):
        validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="ARTICLE",
            commentary="SSRF attempt",
            visibility="PUBLIC",
            article_url="http://169.254.169.254/latest/meta-data/",
            media_items=[],
            poll_options={},
        )

    with pytest.raises(ValidationException, match="between 2 and 20"):
        validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="MULTI_IMAGE",
            commentary="Single item carousel",
            visibility="PUBLIC",
            article_url=None,
            media_items=[
                {
                    "url": "https://cdn.example.com/a.jpg",
                    "media_kind": "IMAGE",
                    "mime_type": "image/jpeg",
                }
            ],
            poll_options={},
        )

    with pytest.raises(ValidationException, match="5 MB"):
        validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="IMAGE",
            commentary="Oversized image",
            visibility="PUBLIC",
            article_url=None,
            media_items=[
                {
                    "url": "https://cdn.example.com/big.jpg",
                    "media_kind": "IMAGE",
                    "mime_type": "image/jpeg",
                    "file_size_bytes": 9 * 1024 * 1024,
                }
            ],
            poll_options={},
        )

    with pytest.raises(ValidationException, match="300-page"):
        validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="DOCUMENT",
            commentary="Huge deck",
            visibility="PUBLIC",
            article_url=None,
            media_items=[
                {
                    "url": "https://cdn.example.com/deck.pdf",
                    "media_kind": "DOCUMENT",
                    "mime_type": "application/pdf",
                    "file_size_bytes": 1024 * 1024,
                    "page_count": 350,
                }
            ],
            poll_options={},
        )

    with pytest.raises(ValidationException, match="2 and 4 options"):
        validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="POLL",
            commentary="Vote",
            visibility="PUBLIC",
            article_url=None,
            media_items=[],
            poll_options={"question": "Favorite?", "options": ["Only One"]},
        )

    with pytest.raises(ValidationException, match="ADMINISTRATOR"):
        validate_organization_publish_eligibility(
            acl_roles=["ANALYST"],
            acl_state="APPROVED",
            can_publish_flag=False,
        )

    with pytest.raises(ValidationException, match="r_member_postAnalytics"):
        validate_member_analytics_eligibility(["openid", "profile", "w_member_social"])

    rest_doc = build_rest_posts_payload(
        author_urn="urn:li:organization:990011",
        commentary="Annual Report Carousel",
        visibility="PUBLIC",
        content_format="DOCUMENT",
        uploaded_asset_urns=["urn:li:document:d123"],
    )
    assert rest_doc["content"] == {"media": {"id": "urn:li:document:d123"}}
