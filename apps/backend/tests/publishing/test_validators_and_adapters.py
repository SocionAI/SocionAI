"""
Unit Tests: Pre-Flight Channel Validators, Media Caps, SSRF Guards & Error Normalization.
"""

from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import ValidationException
from app.modules.integrations.pinterest.client import PinterestApiError
from app.modules.integrations.youtube.client import YouTubeApiError
from app.modules.publishing.channel_adapters import PublishingAdapterRegistry, _normalize_exception
from app.modules.publishing.validators import (
    validate_presign_media_descriptor,
    validate_safe_link_url,
    validate_target_content_and_media,
)


def test_ssrf_guard_blocks_internal_urls() -> None:
    assert (
        validate_safe_link_url("https://socionai.example/launch")
        == "https://socionai.example/launch"
    )
    with pytest.raises(ValidationException):
        validate_safe_link_url("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(ValidationException):
        validate_safe_link_url("https://localhost:8000/internal")


def test_presign_media_descriptor_caps() -> None:
    kind, mime = validate_presign_media_descriptor(
        media_kind="image", mime_type="IMAGE/PNG", byte_length=1024
    )
    assert kind == "IMAGE"
    assert mime == "image/png"

    with pytest.raises(ValidationException):
        validate_presign_media_descriptor(
            media_kind="IMAGE", mime_type="image/jpeg", byte_length=25 * 1024 * 1024
        )
    with pytest.raises(ValidationException):
        validate_presign_media_descriptor(
            media_kind="IMAGE", mime_type="application/x-msdownload", byte_length=512
        )


def test_gbp_validation_rules() -> None:
    bad_video = validate_target_content_and_media(
        provider_key="google_business_profile",
        base_title="Update",
        base_body="Visit our new branch",
        link_url=None,
        hashtags=[],
        content_type="SOCIAL_POST",
        variant_payload={"topic_type": "EVENT"},
        media_assets=[{"media_kind": "VIDEO", "filename": "clip.mp4", "byte_length": 1000}],
    )
    assert not bad_video.is_valid
    assert any("event_payload" in e for e in bad_video.errors)
    assert any("photo attachments only" in e for e in bad_video.errors)


def test_meta_facebook_and_instagram_honest_restrictions() -> None:
    fb_personal = validate_target_content_and_media(
        provider_key="facebook",
        base_title="Post",
        base_body="Hello",
        link_url=None,
        hashtags=[],
        content_type="SOCIAL_POST",
        variant_payload={"personal_profile_requested": True},
        media_assets=[],
    )
    assert not fb_personal.is_valid
    assert any("Personal Facebook profile" in e for e in fb_personal.errors)

    ig_personal = validate_target_content_and_media(
        provider_key="instagram",
        base_title="Post",
        base_body="Hello IG",
        link_url=None,
        hashtags=[],
        content_type="SOCIAL_POST",
        variant_payload={"story_link_sticker_requested": True},
        media_assets=[],
        account_metadata={"account_type": "PERSONAL"},
    )
    assert not ig_personal.is_valid
    assert any("BUSINESS or MEDIA_CREATOR" in e for e in ig_personal.errors)
    assert any("interactive link stickers" in e for e in ig_personal.errors)
    assert any("at least one image or video" in e for e in ig_personal.errors)


def test_linkedin_x_youtube_pinterest_whatsapp_validators() -> None:
    li_native = validate_target_content_and_media(
        provider_key="linkedin",
        base_title="B2B",
        base_body="Industry trends",
        link_url=None,
        hashtags=[],
        content_type="ARTICLE",
        variant_payload={"use_native_linkedin_scheduling": True},
        media_assets=[],
    )
    assert not li_native.is_valid

    # X standard 280 vs Premium 25000 & URL weighting
    long_text = "word " * 70  # > 280 chars
    x_std = validate_target_content_and_media(
        provider_key="x",
        base_title="Tweet",
        base_body=long_text,
        link_url=None,
        hashtags=[],
        content_type="SOCIAL_POST",
        variant_payload={},
        media_assets=[],
        account_metadata={"is_premium": False},
    )
    assert not x_std.is_valid

    x_prem = validate_target_content_and_media(
        provider_key="x",
        base_title="Tweet",
        base_body=long_text,
        link_url=None,
        hashtags=[],
        content_type="SOCIAL_POST",
        variant_payload={},
        media_assets=[],
        account_metadata={"is_premium": True},
    )
    assert x_prem.is_valid

    yt_no_video = validate_target_content_and_media(
        provider_key="youtube",
        base_title="Demo",
        base_body="Desc",
        link_url=None,
        hashtags=[],
        content_type="VIDEO",
        variant_payload={"privacy_status": "public"},
        media_assets=[{"media_kind": "IMAGE", "filename": "thumb.png", "byte_length": 1000}],
    )
    assert not yt_no_video.is_valid

    pin_no_board = validate_target_content_and_media(
        provider_key="pinterest",
        base_title="Pin",
        base_body="Pin copy",
        link_url=None,
        hashtags=[],
        content_type="PIN",
        variant_payload={},
        media_assets=[{"media_kind": "IMAGE", "filename": "pin.jpg", "byte_length": 1000}],
    )
    assert not pin_no_board.is_valid

    wa_missing_tpl = validate_target_content_and_media(
        provider_key="whatsapp_business",
        base_title="Reminder",
        base_body="Appointment tomorrow",
        link_url=None,
        hashtags=[],
        content_type="WHATSAPP_TEMPLATE",
        variant_payload={"whatsapp_phone_db_id": str(uuid.uuid4())},
        media_assets=[],
    )
    assert not wa_missing_tpl.is_valid
    assert any("APPROVED WhatsApp Template" in e for e in wa_missing_tpl.errors)


def test_adapter_registry_and_error_classification() -> None:
    assert set(PublishingAdapterRegistry.supported_providers()) == {
        "google_business_profile",
        "facebook",
        "instagram",
        "linkedin",
        "x",
        "youtube",
        "pinterest",
        "tiktok",
        "whatsapp_business",
    }
    auth_err = _normalize_exception(
        YouTubeApiError(
            status_code=401,
            message="OAuth token_revoked",
            reason="invalid_grant",
        ),
        "youtube",
    )
    assert auth_err.status == "REQUIRES_ATTENTION"
    assert auth_err.requires_reauth is True
    assert auth_err.is_retryable is False

    timeout_err = _normalize_exception(
        PinterestApiError(
            status_code=504,
            message="Upstream 504 gateway timeout",
            code="GATEWAY_TIMEOUT",
        ),
        "pinterest",
    )
    assert timeout_err.status == "FAILED"
    assert timeout_err.is_retryable is True
    assert timeout_err.ambiguous_provider_state is True
