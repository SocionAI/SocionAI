"""
Test Suite: Meta Graph HTTP Client, Channel Adapter, Token Exchange,
Eligibility Rejection, 3-Step IG Containers, Validators & Webhook HMAC.
Runs 100% deterministically against httpx.MockTransport and Sandbox mode.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone

import httpx
import pytest

from app.core.exceptions import ValidationException
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY, normalize_provider_key
from app.modules.integrations.meta.adapter import MetaChannelAdapter
from app.modules.integrations.meta.client import (
    DEPRECATED_META_METRICS,
    MetaGraphHttpClient,
    MetaProviderException,
    parse_meta_usage_headers,
    verify_x_hub_signature_256,
)
from app.modules.integrations.meta.models import MetaMediaType, MetaTargetPlatform
from app.modules.integrations.meta.schemas import (
    MetaMediaItemInputDTO,
    MetaPostDestinationInputDTO,
    MetaSocialPostCreateRequestDTO,
)
from app.modules.integrations.meta.validators import (
    validate_destination_constraints,
    validate_instagram_account_eligibility,
)


def test_registry_aliases_and_meta_capabilities_aligned() -> None:
    """Verifies meta_facebook/meta_instagram resolve cleanly & preserve unsupported flags."""
    assert normalize_provider_key("meta_facebook") == "facebook"
    assert normalize_provider_key("meta_instagram") == "instagram"

    fb_seed = PROVIDER_SEEDS_BY_KEY["meta_facebook"]
    ig_seed = PROVIDER_SEEDS_BY_KEY["meta_instagram"]
    assert fb_seed.api_version == "v27.0"
    assert ig_seed.api_version == "v27.0"

    fb_caps = {c.capability_key: c for c in fb_seed.capabilities}
    ig_caps = {c.capability_key: c for c in ig_seed.capabilities}
    assert fb_caps["posts.create_personal_profile"].is_supported is False
    assert fb_caps["messaging.whatsapp_via_social"].is_supported is False
    assert ig_caps["accounts.personal_unsupported"].is_supported is False
    assert ig_caps["posts.edit_caption"].is_supported is False
    assert ig_caps["stories.link_stickers"].is_supported is False
    assert ig_caps["analytics.read"].is_supported is True


@pytest.mark.asyncio
async def test_meta_http_client_long_lived_exchange_discovery_and_ig_containers() -> None:
    """Verifies Meta Graph v27 HTTP payloads across OAuth, discovery, 3-step IG containers, & quota error."""
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        calls.append((request.method, request.url.path))
        if "/oauth/access_token" in request.url.path and "fb_exchange_token" not in url:
            return httpx.Response(200, json={"access_token": "short_tok_123", "expires_in": 3600})
        if "/oauth/access_token" in request.url.path and "fb_exchange_token" in url:
            return httpx.Response(200, json={"access_token": "long_tok_60d", "expires_in": 5184000})
        if request.url.path.endswith("/me"):
            return httpx.Response(200, json={"id": "meta_user_77", "name": "SocionAI Admin"})
        if request.url.path.endswith("/me/accounts"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "page_991",
                            "name": "SocionAI Commerce Page",
                            "access_token": "page_secret_tok_991",
                            "category": "Retail",
                            "tasks": ["CREATE_CONTENT", "MANAGE", "MODERATE"],
                            "followers_count": 5100,
                            "instagram_business_account": {
                                "id": "ig_551",
                                "username": "socionai.commerce",
                                "name": "SocionAI IG",
                                "account_type": "BUSINESS",
                                "followers_count": 8200,
                            },
                        }
                    ]
                },
            )
        if request.url.path.endswith("/ig_551/content_publishing_limit"):
            return httpx.Response(
                200, json={"data": [{"config": {"quota_total": 50}, "quota_usage": 4}]}
            )
        if request.url.path.endswith("/ig_551/media"):
            return httpx.Response(200, json={"id": "cnt_881"})
        if request.url.path.endswith("/cnt_881"):
            return httpx.Response(200, json={"id": "cnt_881", "status_code": "FINISHED"})
        if request.url.path.endswith("/ig_551/media_publish"):
            return httpx.Response(
                200,
                json={"id": "ig_post_445"},
                headers={"x-app-usage": json.dumps({"call_count": 12, "total_cputime": 8})},
            )
        if request.url.path.endswith("/insights"):
            # Ensure deprecated metrics are never requested!
            q_metric = request.url.params.get("metric", "")
            for deprecated in DEPRECATED_META_METRICS:
                assert deprecated not in q_metric.split(",")
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "name": "views",
                            "period": "day",
                            "values": [{"value": 1234, "end_time": "2026-11-25T00:00:00+0000"}],
                        }
                    ]
                },
            )
        return httpx.Response(404, json={"error": {"message": f"Unhandled path {url}"}})

    transport = httpx.MockTransport(handler)
    client = MetaGraphHttpClient(api_version="v27.0", transport=transport)
    adapter = MetaChannelAdapter(sandbox_mode=False, http_client=client)

    bundle = await adapter.exchange_authorization_code(
        provider_key="meta_facebook",
        token_url="https://graph.facebook.com/v27.0/oauth/access_token",
        code="auth_code_1",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid",
        client_secret="csec",
    )
    assert bundle.access_token == "long_tok_60d"
    assert bundle.expires_in_seconds == 5184000

    # Verify external_accounts output strips plaintext Page Access Tokens!
    ext_accounts = await adapter.discover_accounts(
        provider_key="meta_facebook",
        access_token="long_tok_60d",
        scopes=["pages_show_list", "instagram_basic"],
    )
    assert len(ext_accounts) == 2
    for ext in ext_accounts:
        assert "access_token" not in ext.provider_metadata
        assert "page_access_token" not in ext.provider_metadata

    # Verify 3-step IG container workflow executes container -> status poll -> media_publish
    ig_pub = await adapter.publish_instagram_post(
        ig_user_id="ig_551",
        access_token="long_tok_60d",
        media_type="PHOTO",
        caption="Live test caption",
        media_items=[{"url": "https://cdn.example.com/photo.jpg", "media_kind": "IMAGE"}],
    )
    assert ig_pub["ig_container_id"] == "cnt_881"
    assert ig_pub["id"] == "ig_post_445"
    assert ig_pub["ig_container_status"] == "PUBLISHED"

    # Verify insights fetch avoids deprecated metrics
    snaps = await adapter.fetch_insights(
        subject_id="ig_551", access_token="long_tok_60d", is_instagram=True
    )
    assert snaps[0]["metric_name"] == "views"
    assert snaps[0]["metric_value"] == 1234.0


@pytest.mark.asyncio
async def test_meta_error_translation_quota_expiry_and_personal_ig_rejection() -> None:
    """Verifies code=9 subcode=2207042, code=190, x-app-usage parsing, & PERSONAL IG rejection."""

    def err_handler(request: httpx.Request) -> httpx.Response:
        req_body = request.content.decode("utf-8") if request.content else ""
        if "quota_fail" in str(request.url) or "quota_fail" in req_body:
            return httpx.Response(
                400,
                json={
                    "error": {
                        "message": "Application request limit reached",
                        "type": "OAuthException",
                        "code": 9,
                        "error_subcode": 2207042,
                        "fbtrace_id": "trace_q1",
                    }
                },
                headers={
                    "Retry-After": "1800",
                    "x-app-usage": '{"call_count": 99}',
                },
            )
        return httpx.Response(
            401,
            json={"error": {"message": "Session has expired", "code": 190, "error_subcode": 463}},
        )

    client = MetaGraphHttpClient(api_version="v27.0", transport=httpx.MockTransport(err_handler))
    with pytest.raises(MetaProviderException) as exc_quota:
        await client.publish_ig_container(
            ig_user_id="ig_1", creation_id="quota_fail", access_token="tok"
        )
    assert exc_quota.value.code == "IG_PUBLISHING_QUOTA_EXCEEDED"
    assert exc_quota.value.retry_after_seconds == 1800

    with pytest.raises(MetaProviderException) as exc_tok:
        await client.get_me(access_token="expired_tok")
    assert exc_tok.value.code == "META_TOKEN_EXPIRED"
    assert exc_tok.value.status_code == 401

    usage = parse_meta_usage_headers({"X-App-Usage": '{"call_count": 45}', "Retry-After": "120"})
    assert usage["retry_after_seconds"] == 120
    assert usage["x-app-usage"]["call_count"] == 45

    # Personal IG account rejected cleanly
    with pytest.raises(ValidationException):
        validate_instagram_account_eligibility("PERSONAL")

    adapter = MetaChannelAdapter(sandbox_mode=True, sandbox_scenario="ig_personal_rejected")
    with pytest.raises(ValidationException):
        await adapter.discover_meta_assets(
            provider_key="facebook", access_token="tok_personal", scopes=["pages_show_list"]
        )


def test_meta_publishing_destination_validators_and_webhook_hmac() -> None:
    """Tests unsupported FB personal/IG link stickers, >10 carousel, SSRF URLs & X-Hub-Signature-256."""
    import uuid

    biz_id = uuid.uuid4()
    page_id = uuid.uuid4()
    ig_id = uuid.uuid4()

    # 1. Personal FB profile rejected
    with pytest.raises(ValidationException):
        validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="Hello",
                personal_profile_requested=True,
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform=MetaTargetPlatform.FACEBOOK_PAGE.value,
                        facebook_page_db_id=page_id,
                        media_type=MetaMediaType.TEXT.value,
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform=MetaTargetPlatform.FACEBOOK_PAGE.value,
                facebook_page_db_id=page_id,
                media_type=MetaMediaType.TEXT.value,
            ),
        )

    # 2. Story interactive link stickers rejected
    with pytest.raises(ValidationException):
        validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="",
                story_link_sticker_requested=True,
                media_items=[
                    MetaMediaItemInputDTO(url="https://cdn.example.com/s.jpg", media_kind="IMAGE")
                ],
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform=MetaTargetPlatform.INSTAGRAM.value,
                        instagram_account_db_id=ig_id,
                        media_type=MetaMediaType.STORIES.value,
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform=MetaTargetPlatform.INSTAGRAM.value,
                instagram_account_db_id=ig_id,
                media_type=MetaMediaType.STORIES.value,
            ),
        )

    # 3. Carousel > 10 items rejected (API limit)
    eleven_items = [
        MetaMediaItemInputDTO(url=f"https://cdn.example.com/c{i}.jpg", media_kind="IMAGE")
        for i in range(11)
    ]
    with pytest.raises(ValidationException):
        validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="11 items fail",
                media_items=eleven_items,
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform=MetaTargetPlatform.INSTAGRAM.value,
                        instagram_account_db_id=ig_id,
                        media_type=MetaMediaType.CAROUSEL.value,
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform=MetaTargetPlatform.INSTAGRAM.value,
                instagram_account_db_id=ig_id,
                media_type=MetaMediaType.CAROUSEL.value,
            ),
        )

    # 4. SSRF private/loopback URL blocked
    with pytest.raises(ValidationException):
        validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="SSRF attempt",
                media_items=[
                    MetaMediaItemInputDTO(url="http://169.254.169.254/latest", media_kind="IMAGE")
                ],
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform=MetaTargetPlatform.INSTAGRAM.value,
                        instagram_account_db_id=ig_id,
                        media_type=MetaMediaType.PHOTO.value,
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform=MetaTargetPlatform.INSTAGRAM.value,
                instagram_account_db_id=ig_id,
                media_type=MetaMediaType.PHOTO.value,
            ),
        )

    # 5. X-Hub-Signature-256 verification & Meta webhook parsing
    secret = "meta_app_test_secret_256"
    payload_bytes = json.dumps(
        {
            "object": "instagram",
            "entry": [
                {
                    "id": "ig_551",
                    "time": int(datetime.now(timezone.utc).timestamp()),
                    "changes": [{"field": "comments", "value": {"comment_id": "c_1"}}],
                }
            ],
        }
    ).encode("utf-8")
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    assert verify_x_hub_signature_256(payload_bytes, signature_header=sig, app_secret=secret)

    adapter = MetaChannelAdapter(sandbox_mode=True)
    wh_res = adapter.verify_webhook(
        provider_key="instagram",
        payload_bytes=payload_bytes,
        headers={"x-hub-signature-256": sig},
        signing_secret=secret,
    )
    assert wh_res.is_valid is True
    assert wh_res.route_key == "ig_551"
    assert wh_res.event_type == "instagram.comments"
