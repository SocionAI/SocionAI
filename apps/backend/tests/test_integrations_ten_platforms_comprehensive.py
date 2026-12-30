"""
Comprehensive Cross-Platform Domain Validator, Security Guard & FastAPI Router HTTP Tests
Across the Integration Hub and All 10 External Platforms (Prompts 17-26):
GBP, Meta (Facebook & Instagram), LinkedIn, X (Twitter), YouTube, Pinterest,
WhatsApp Business, Google Ads, and Google Analytics 4 (GA4).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.authorization import PermissionDeniedException
from app.core.exceptions import BasePlatformException, ValidationException
from app.main import app
from app.modules.integrations import router as hub_router
from app.modules.integrations.gbp import router as gbp_router
from app.modules.integrations.google_ads import router as gads_router
from app.modules.integrations.google_analytics import router as ga4_router
from app.modules.integrations.google_analytics import validators as ga4_v
from app.modules.integrations.linkedin import router as li_router
from app.modules.integrations.linkedin import validators as li_v
from app.modules.integrations.meta import router as meta_router
from app.modules.integrations.meta import validators as meta_v
from app.modules.integrations.meta.models import MetaInstagramAccountType, MetaTargetPlatform
from app.modules.integrations.meta.schemas import (
    MetaMediaItemInputDTO,
    MetaPostDestinationInputDTO,
    MetaSocialPostCreateRequestDTO,
)
from app.modules.integrations.pinterest import router as pin_router
from app.modules.integrations.pinterest import validators as pin_v
from app.modules.integrations.whatsapp import router as wa_router
from app.modules.integrations.whatsapp import validators as wa_v
from app.modules.integrations.x import router as x_router
from app.modules.integrations.x import validators as x_v
from app.modules.integrations.x.models import XApiTier, XMediaCategory, XPostType
from app.modules.integrations.youtube import router as yt_router
from app.modules.integrations.youtube import validators as yt_v
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)

# ── Meta (Facebook Pages & Instagram Professional) Validator Tests ────────────


def test_meta_validators_enforce_eligibility_media_ssrf_and_messaging() -> None:
    meta_v.validate_instagram_account_eligibility(MetaInstagramAccountType.BUSINESS.value)
    meta_v.validate_instagram_account_eligibility(MetaInstagramAccountType.MEDIA_CREATOR.value)
    with pytest.raises(ValidationException, match="Personal Instagram"):
        meta_v.validate_instagram_account_eligibility(MetaInstagramAccountType.PERSONAL.value)

    fb_id = uuid.uuid4()
    ig_id = uuid.uuid4()
    biz_id = uuid.uuid4()

    # Personal FB profile & IG Story link stickers are blocked
    with pytest.raises(ValidationException, match="personal Facebook"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="Hello",
                personal_profile_requested=True,
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="FACEBOOK_PAGE", facebook_page_db_id=fb_id, media_type="TEXT"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="FACEBOOK_PAGE", facebook_page_db_id=fb_id, media_type="TEXT"
            ),
        )
    with pytest.raises(ValidationException, match="link stickers"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="Story",
                story_link_sticker_requested=True,
                media_items=[
                    MetaMediaItemInputDTO(url="https://cdn.example.com/s.jpg", media_kind="IMAGE")
                ],
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="STORIES"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="STORIES"
            ),
        )

    # SSRF link rejection & CAROUSEL vs MULTI_PHOTO rules
    with pytest.raises(ValidationException, match="SSRF"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="Bad SSRF",
                link_url="http://169.254.169.254/latest/meta-data",
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="FACEBOOK_PAGE", facebook_page_db_id=fb_id, media_type="LINK"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="FACEBOOK_PAGE", facebook_page_db_id=fb_id, media_type="LINK"
            ),
        )
    with pytest.raises(ValidationException, match="MULTI_PHOTO"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="FB carousel invalid",
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="FACEBOOK_PAGE", facebook_page_db_id=fb_id, media_type="CAROUSEL"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="FACEBOOK_PAGE", facebook_page_db_id=fb_id, media_type="CAROUSEL"
            ),
        )

    # Instagram constraints: TEXT blocked, >2200 chars blocked, aspect ratio & reels duration
    with pytest.raises(ValidationException, match="does not support 'TEXT'"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="IG text",
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="TEXT"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="TEXT"
            ),
        )
    with pytest.raises(ValidationException, match="2,200"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="x" * 2201,
                media_items=[
                    MetaMediaItemInputDTO(
                        url="https://cdn.example.com/a.jpg",
                        media_kind="IMAGE",
                        mime_type="image/jpeg",
                    )
                ],
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="PHOTO"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="PHOTO"
            ),
        )
    with pytest.raises(ValidationException, match="aspect ratio"):
        meta_v.validate_destination_constraints(
            dto=MetaSocialPostCreateRequestDTO(
                business_id=biz_id,
                caption="Bad aspect",
                media_items=[
                    MetaMediaItemInputDTO(
                        url="https://cdn.example.com/a.jpg", media_kind="IMAGE", aspect_ratio=3.5
                    )
                ],
                destinations=[
                    MetaPostDestinationInputDTO(
                        platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="PHOTO"
                    )
                ],
            ),
            destination=MetaPostDestinationInputDTO(
                platform="INSTAGRAM", instagram_account_db_id=ig_id, media_type="PHOTO"
            ),
        )

    assert meta_v.map_ig_container_status("finished") == "FINISHED"
    assert meta_v.map_ig_container_status("unknown_state") == "IN_PROGRESS"

    with pytest.raises(ValidationException, match="editing captions"):
        meta_v.ensure_ig_caption_edit_allowed(
            [
                SimpleNamespace(
                    target_platform=MetaTargetPlatform.INSTAGRAM.value, workflow_status="PUBLISHED"
                )
            ],
            "New caption",
        )

    # Messaging scope, 24h window & SSRF attachment checks
    with pytest.raises(PermissionDeniedException):
        meta_v.validate_meta_messaging_preconditions(
            platform="FACEBOOK_PAGE",
            granted_scopes={"pages_manage_posts"},
            window_expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
    with pytest.raises(ValidationException, match="24-hour"):
        meta_v.validate_meta_messaging_preconditions(
            platform="INSTAGRAM",
            granted_scopes={"instagram_manage_messages"},
            window_expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
    meta_v.validate_meta_messaging_preconditions(
        platform="FACEBOOK_PAGE",
        granted_scopes={"pages_messaging"},
        window_expires_at=datetime.now(timezone.utc) + timedelta(hours=6),
        attachment_url="https://cdn.example.com/receipt.pdf",
    )


# ── LinkedIn /rest/posts Validator Tests ─────────────────────────────────────


def test_linkedin_validators_and_rest_payload_builder() -> None:
    li_v.validate_organization_publish_eligibility(
        acl_roles=["ADMINISTRATOR"], acl_state="APPROVED", can_publish_flag=True
    )
    with pytest.raises(ValidationException, match="APPROVED"):
        li_v.validate_organization_publish_eligibility(
            acl_roles=["VIEWER"], acl_state="REQUESTED", can_publish_flag=False
        )
    with pytest.raises(ValidationException, match="r_member_postAnalytics"):
        li_v.validate_member_analytics_eligibility(["w_member_social"])

    with pytest.raises(ValidationException, match="native scheduled_at"):
        li_v.validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="TEXT",
            commentary="Launch",
            visibility="PUBLIC",
            article_url=None,
            media_items=[],
            poll_options={},
            use_native_scheduling=True,
        )
    with pytest.raises(ValidationException, match="visibility='PUBLIC'"):
        li_v.validate_linkedin_post_payload(
            target_type="ORGANIZATION",
            content_format="TEXT",
            commentary="Launch",
            visibility="CONNECTIONS",
            article_url=None,
            media_items=[],
            poll_options={},
        )
    with pytest.raises(ValidationException, match="100 MB"):
        li_v.validate_media_item_specs(
            {
                "url": "https://cdn.example.com/deck.pdf",
                "mime_type": "application/pdf",
                "file_size_bytes": 200 * 1024 * 1024,
            },
            expected_kind="DOCUMENT",
        )
    li_v.validate_linkedin_post_payload(
        target_type="ORGANIZATION",
        content_format="POLL",
        commentary="Pick Q1 priority",
        visibility="PUBLIC",
        article_url=None,
        media_items=[],
        poll_options={
            "question": "Priority?",
            "options": ["AI", "Analytics"],
            "duration": "ONE_WEEK",
        },
    )
    built = li_v.build_rest_posts_payload(
        author_urn="urn:li:organization:12345",
        commentary="Read our Q4 report",
        visibility="PUBLIC",
        content_format="ARTICLE",
        article_url="https://socionai.example.com/report",
        article_title="Q4 Report",
        uploaded_asset_urns=["urn:li:image:thumb1"],
    )
    assert built["lifecycleState"] == "PUBLISHED"
    assert built["content"]["article"]["source"] == "https://socionai.example.com/report"


# ── X (Twitter) API v2 Validator & BYOK Policy Tests ─────────────────────────


def test_x_validators_weighted_length_media_threads_and_search_window() -> None:
    long_url = "https://example.com/very/long/campaign/landing/page?utm_source=x&utm_medium=social"
    weighted = x_v.compute_weighted_x_text_length(f"Check {long_url}")
    assert weighted == len("Check ") + 23

    assert x_v.validate_x_post_text("Short tweet") == 11
    with pytest.raises(ValidationException, match="standard X"):
        x_v.validate_x_post_text("a" * 285, is_premium=False)
    assert x_v.validate_x_post_text("a" * 350, is_premium=True) == 350

    assert x_v.validate_reply_settings("everyone") is None
    assert x_v.validate_reply_settings("mentionedUsers") == "mentionedUsers"
    with pytest.raises(ValidationException, match="reply_settings"):
        x_v.validate_reply_settings("nobody_here")

    x_v.validate_x_media_descriptor(
        media_category=XMediaCategory.TWEET_IMAGE.value, mime_type="image/png", size_bytes=1024
    )
    with pytest.raises(ValidationException, match="prohibits mixing them with images"):
        x_v.validate_post_media_combination(
            [XMediaCategory.TWEET_GIF.value, XMediaCategory.TWEET_IMAGE.value]
        )

    with pytest.raises(ValidationException, match="in_reply_to_tweet_id"):
        x_v.validate_x_post_payload(
            post_type=XPostType.REPLY.value,
            text="Replying",
            media_categories=[],
            in_reply_to_tweet_id=None,
            quote_tweet_id=None,
            thread_segments=None,
            reply_settings=None,
        )
    with pytest.raises(ValidationException, match="at least 2 ordered segments"):
        x_v.validate_x_post_payload(
            post_type=XPostType.THREAD.value,
            text=None,
            media_categories=[],
            in_reply_to_tweet_id=None,
            quote_tweet_id=None,
            thread_segments=[{"text": "Only 1"}],
            reply_settings=None,
        )

    assert (
        x_v.validate_sync_interval_policy(
            requested_seconds=1800, api_tier=XApiTier.PAY_PER_USE.value, uses_byok=False
        )
        == 1800
    )
    with pytest.raises(ValidationException, match="quota protection policy"):
        x_v.validate_sync_interval_policy(
            requested_seconds=300, api_tier=XApiTier.PAY_PER_USE.value, uses_byok=False
        )
    assert (
        x_v.validate_sync_interval_policy(
            requested_seconds=300, api_tier=XApiTier.PAY_PER_USE.value, uses_byok=True
        )
        == 300
    )

    with pytest.raises(BasePlatformException) as hist_exc:
        x_v.validate_recent_search_window(
            query_string="socionai",
            start_time=datetime.now(timezone.utc) - timedelta(days=14),
            api_tier=XApiTier.BASIC.value,
        )
    assert hist_exc.value.status_code == 422


# ── YouTube Data & Analytics v2 Validator Tests ──────────────────────────────


def test_youtube_validators_shorts_thumbnails_moderation_and_analytics() -> None:
    mime, size, chunk = yt_v.validate_video_media_spec(
        mime_type="video/mp4", file_size_bytes=10 * 1024 * 1024, chunk_size_bytes=512 * 1024
    )
    assert mime == "video/mp4"
    assert size == 10 * 1024 * 1024
    assert chunk % (256 * 1024) == 0

    with pytest.raises(ValidationException, match="256 KB"):
        yt_v.validate_video_media_spec(
            mime_type="video/mp4", file_size_bytes=1024, chunk_size_bytes=1000
        )

    with pytest.raises(ValidationException, match="'<' or '>'"):
        yt_v.validate_video_metadata(title="Bad <script> Title")

    meta_ok = yt_v.validate_video_metadata(
        title="Product Walkthrough",
        description="Official demo",
        tags=["saas", "marketing"],
        default_language="en-US",
        privacy_status="private",
    )
    assert meta_ok["default_language"] == "en-US"

    with pytest.raises(ValidationException, match="future UTC"):
        yt_v.validate_publish_schedule(
            scheduled_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            requested_privacy_status="public",
            use_native_publish_at=True,
        )
    with pytest.raises(ValidationException, match="unlisted"):
        yt_v.validate_publish_schedule(
            scheduled_at=datetime.now(timezone.utc) + timedelta(hours=2),
            requested_privacy_status="unlisted",
            use_native_publish_at=True,
        )

    assert yt_v.classify_short_candidate(aspect_ratio="9:16", duration_seconds=45) is True
    assert yt_v.classify_short_candidate(aspect_ratio="16:9", duration_seconds=45) is False
    assert yt_v.classify_short_candidate(aspect_ratio="9:16", duration_seconds=240) is False

    thumb_mime, thumb_warn = yt_v.validate_thumbnail_spec(
        mime_type="image/jpeg", file_size_bytes=3 * 1024 * 1024
    )
    assert thumb_mime == "image/jpeg"
    assert thumb_warn is not None

    yt_v.validate_caption_spec(
        language="en-US", name="English CC", mime_type="text/vtt", file_size_bytes=2048
    )
    yt_v.validate_playlist_payload(title="2026 Releases", privacy_status="unlisted")
    assert yt_v.validate_comment_reply(text="  Thanks for watching!  ") == "Thanks for watching!"

    with pytest.raises(ValidationException, match="ban_author=True"):
        yt_v.validate_comment_moderation(moderation_status="heldForReview", ban_author=True)

    queryable, dims, unavail = yt_v.validate_analytics_query(
        start_date=date.today() - timedelta(days=30),
        end_date=date.today(),
        metrics=["views", "impressions"],
        dimensions=["day"],
    )
    assert "views" in queryable
    assert dims == ["day"]
    assert isinstance(unavail, dict)

    with pytest.raises(BasePlatformException) as yt_unsup:
        yt_v.raise_unsupported_youtube_operation("comments.setModeration.ban_only")
    assert yt_unsup.value.status_code == 422


# ── Pinterest v5 & WhatsApp Cloud API v25.0 & GA4 Validators ─────────────────


def test_pinterest_and_whatsapp_and_ga4_validators() -> None:
    # Pinterest v5
    scopes = pin_v.validate_requested_scopes(None)
    assert len(scopes) >= 1
    with pytest.raises(ValidationException, match="SECRET Pinterest boards"):
        pin_v.validate_board_payload(
            name="VIP Drafts",
            privacy="SECRET",
            granted_scopes=["boards:read", "boards:write"],
        )
    kind, fname, cmime = pin_v.validate_pinterest_media_presign(
        media_kind="image", filename="hero.jpg", mime_type="image/jpg", file_size_bytes=1024 * 500
    )
    assert (kind, fname, cmime) == ("IMAGE", "hero.jpg", "image/jpeg")

    with pytest.raises(ValidationException, match="Business Account"):
        pin_v.validate_analytics_query(
            account_type="PINNER",
            start_date=date.today() - timedelta(days=7),
            end_date=date.today(),
        )
    q_metrics, app_type, _unavail = pin_v.validate_analytics_query(
        account_type="BUSINESS",
        start_date=date.today() - timedelta(days=14),
        end_date=date.today(),
    )
    assert len(q_metrics) >= 1
    assert app_type == "ALL"

    # WhatsApp Cloud API v25.0
    assert wa_v.normalize_e164_phone("+1 (555) 019-9001") == "+15550199001"
    with pytest.raises(ValidationException, match="E.164"):
        wa_v.normalize_e164_phone("abc-invalid")
    assert wa_v.validate_two_step_pin("123456") == "123456"
    assert "******" in wa_v.mask_sensitive_pin('{"pin":"123456"}', pin="123456")

    with pytest.raises(ValidationException, match="exceeds limit"):
        wa_v.validate_whatsapp_media_constraints(
            media_kind="STICKER",
            mime_type="image/webp",
            byte_length=250 * 1024,
            is_animated_sticker=False,
        )
    wa_v.validate_whatsapp_media_constraints(
        media_kind="STICKER",
        mime_type="image/webp",
        byte_length=250 * 1024,
        is_animated_sticker=True,
    )

    now = datetime.now(timezone.utc)
    csw, fep = wa_v.compute_window_deadlines(now, has_referral_fep=True)
    assert wa_v.is_customer_service_window_open(csw, now=now) is True
    assert wa_v.is_free_entry_point_active(fep, now=now) is True
    assert wa_v.estimate_message_cost_usd("SERVICE", within_csw=True) == Decimal("0.000000")
    assert wa_v.estimate_message_cost_usd("MARKETING") > Decimal("0")

    with pytest.raises(ValidationException, match="1 to 3 buttons"):
        wa_v.validate_interactive_payload(
            {
                "type": "button",
                "action": {
                    "buttons": [{"reply": {"id": f"b{i}", "title": f"Btn {i}"}} for i in range(4)]
                },
            }
        )
    tpl = wa_v.validate_template_definition(
        name="spring_launch_2026",
        language="en_US",
        category="MARKETING",
        body_text="Hi {{1}}, enjoy {{2}} off!",
        footer_text="Reply STOP to opt out",
    )
    assert tpl["variable_names"] == ["1", "2"]
    assert wa_v.detect_inbound_consent_keyword("STOP!") == "OPTED_OUT"
    assert wa_v.detect_inbound_consent_keyword("Yes") == "OPTED_IN"

    # GA4 Data API v1beta
    assert ga4_v.normalize_property_id("properties/987654321") == "987654321"
    assert ga4_v.normalize_account_id("accounts/12345") == "12345"
    with pytest.raises(BasePlatformException) as lookback_exc:
        ga4_v.parse_ga4_date_range(
            (date.today() - timedelta(days=400)).isoformat(),
            date.today().isoformat(),
            max_lookback_days=90,
        )
    assert lookback_exc.value.status_code == 403

    with pytest.raises(BasePlatformException) as ua_exc:
        ga4_v.validate_custom_report_fields(dimensions=["date"], metrics=["ga:users"])
    assert ua_exc.value.status_code == 422

    with pytest.raises(BasePlatformException) as pii_exc:
        ga4_v.validate_custom_report_fields(dimensions=["email"], metrics=["activeUsers"])
    assert pii_exc.value.status_code == 422

    rt_notes = ga4_v.validate_custom_report_fields(
        dimensions=["minutesAgo", "country"], metrics=["activeUsers"], is_realtime=True
    )
    assert "30 minutes" in rt_notes[0]

    with pytest.raises(BasePlatformException, match="item-scoped"):
        ga4_v.validate_custom_report_fields(dimensions=["itemName"], metrics=["sessions"])

    warnings = ga4_v.validate_custom_report_fields(
        dimensions=["firstUserSource", "sessionGoogleAdsCampaignName"],
        metrics=["purchaseRevenue"],
    )
    assert len(warnings) == 2

    fp1 = ga4_v.compute_dimension_fingerprint({"country": "US", "date": "20261129"})
    fp2 = ga4_v.compute_dimension_fingerprint({"date": "20261129", "country": "US"})
    assert fp1 == fp2
    assert ga4_v.parse_metric_decimal("42.125") == Decimal("42.125000")

    with pytest.raises(BasePlatformException) as admin_scope_exc:
        ga4_v.validate_admin_mutation_guard(
            granted_scopes=[ga4_v.GA4_SCOPE_READONLY], confirm_admin_change=True
        )
    assert admin_scope_exc.value.status_code == 403


# ── FastAPI Router HTTP Contracts, Auth Fail-Closed, RBAC & 422 Guards ───────


@pytest.mark.asyncio
async def test_all_ten_integration_routers_auth_fail_closed_and_status_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    status_routes = [
        "/api/v1/integrations/overview",
        "/api/v1/integrations/google-business-profile/status",
        "/api/v1/integrations/meta/status",
        "/api/v1/integrations/linkedin/status",
        "/api/v1/integrations/x/status",
        "/api/v1/integrations/youtube/status",
        "/api/v1/integrations/pinterest/status",
        "/api/v1/integrations/whatsapp/status",
        "/api/v1/integrations/google-ads/status",
        "/api/v1/integrations/google-analytics/status",
    ]
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon_client:
        for route in status_routes:
            resp = await anon_client.get(route)
            assert resp.status_code == 401, f"Expected 401 on {route}, got {resp.status_code}"

    # Prepare authenticated customer user & org
    user = create_mock_user(email="customer.ops@socionai.com", full_name="Ops User")
    user.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()

    monkeypatch.setattr(
        hub_router.services,
        "list_providers",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        hub_router.services,
        "get_connections_overview",
        AsyncMock(return_value={"summary": {"total_providers": 10}, "providers": []}),
    )
    monkeypatch.setattr(
        hub_router.services,
        "get_admin_integrations_summary",
        AsyncMock(return_value={"total_providers": 10, "total_connections": 4}),
    )
    monkeypatch.setattr(
        gbp_router.service,
        "get_gbp_status",
        AsyncMock(
            return_value={
                "provider_key": "google_business_profile",
                "sandbox_mode_active": True,
                "approved_qpm_limit": 300,
                "connected_accounts_count": 1,
                "discovered_locations_count": 2,
                "verified_locations_count": 1,
                "mapped_locations_count": 1,
                "unreplied_reviews_count": 0,
                "scheduled_posts_count": 0,
                "connections": [],
                "api_limitations": [],
            }
        ),
    )
    monkeypatch.setattr(
        meta_router.service,
        "get_meta_status",
        AsyncMock(
            return_value={
                "connected": True,
                "connections_count": 1,
                "facebook_pages_count": 1,
                "instagram_accounts_count": 1,
                "active_mappings_count": 1,
                "posts_count": 0,
                "comments_count": 0,
                "insight_snapshots_count": 0,
                "sandbox_mode": True,
                "graph_api_version": "v22.0",
                "app_review_notice": "Sandbox active",
            }
        ),
    )
    monkeypatch.setattr(
        li_router.service,
        "get_linkedin_status",
        AsyncMock(
            return_value={
                "connected": True,
                "connections_count": 1,
                "member_profiles_count": 0,
                "organizations_count": 1,
                "active_mappings_count": 1,
                "posts_count": 0,
                "comments_count": 0,
                "analytics_snapshots_count": 0,
                "sandbox_mode": True,
                "api_version": "202604",
                "default_sync_interval_seconds": 1800,
                "app_review_notice": "Sandbox active",
            }
        ),
    )
    monkeypatch.setattr(
        x_router.service,
        "get_x_status",
        AsyncMock(
            return_value={
                "connected": True,
                "connections_count": 1,
                "accounts_count": 1,
                "byok_connections_count": 1,
                "active_mappings_count": 1,
                "posts_count": 0,
                "mentions_count": 0,
                "search_monitors_count": 0,
                "analytics_snapshots_count": 0,
                "sandbox_mode": True,
                "api_base_url": "https://api.x.com/2",
                "default_sync_interval_seconds": 1800,
                "webhooks_enabled": True,
                "tier_policy_notice": "BYOK enforced",
            }
        ),
    )
    monkeypatch.setattr(
        yt_router.service,
        "get_youtube_status",
        AsyncMock(
            return_value={
                "connected": True,
                "connections_count": 1,
                "channels_count": 1,
                "active_mappings_count": 1,
                "videos_count": 0,
                "published_videos_count": 0,
                "scheduled_videos_count": 0,
                "comments_count": 0,
                "playlists_count": 0,
                "analytics_records_count": 0,
                "quota_units_used_today": 100,
                "quota_daily_limit": 10000,
                "upload_calls_used_today": 0,
                "upload_daily_limit": 6,
                "app_verified": False,
                "sandbox_mode": True,
            }
        ),
    )
    monkeypatch.setattr(
        pin_router.service,
        "get_pinterest_status",
        AsyncMock(
            return_value={
                "connected": True,
                "connections_count": 1,
                "accounts_count": 1,
                "active_mappings_count": 1,
                "boards_count": 1,
                "pins_count": 0,
                "published_pins_count": 0,
                "scheduled_pins_count": 0,
                "failed_pins_count": 0,
                "analytics_records_count": 0,
                "access_tier": "TRIAL",
                "continuous_refresh": True,
                "sandbox_mode": True,
            }
        ),
    )
    monkeypatch.setattr(
        wa_router.service,
        "get_whatsapp_status",
        AsyncMock(
            return_value={
                "provider_key": "whatsapp_business",
                "api_version": "v25.0",
                "sandbox_mode": True,
                "connected_wabas_count": 1,
                "registered_phones_count": 1,
                "mappings_count": 1,
                "approved_templates_count": 2,
                "open_conversations_count": 0,
                "active_windows_count": 0,
                "unread_notifications_count": 0,
                "wallet_available_usd": Decimal("50.00"),
                "latest_connection_status": "CONNECTED",
            }
        ),
    )
    monkeypatch.setattr(
        gads_router.service,
        "get_google_ads_status",
        AsyncMock(
            return_value={
                "provider_key": "google_ads",
                "api_version": "v26",
                "sandbox_mode": True,
                "sandbox_scenario": "STANDARD",
                "project_access_level": "BASIC_ACCESS",
                "developer_token_configured": False,
                "developer_token_sunset_note": "Test account",
                "spend_disclaimer": "Sandbox spend only",
                "connected_accounts_count": 1,
                "manager_accounts_count": 0,
                "campaigns_count": 1,
                "active_campaigns_count": 1,
                "pending_approval_campaigns_count": 0,
                "conversion_actions_count": 0,
                "latest_connection_id": None,
                "latest_connection_status": "CONNECTED",
            }
        ),
    )
    monkeypatch.setattr(
        ga4_router.service,
        "get_ga4_status",
        AsyncMock(
            return_value={
                "provider_key": "google_analytics",
                "data_api_version": "v1beta",
                "admin_api_version": "v1beta",
                "sandbox_mode": True,
                "sandbox_scenario": "STANDARD",
                "required_scope": ga4_v.GA4_SCOPE_READONLY,
                "freshness_notice": "24-48h latency",
                "quota_policy": {"core_tokens_per_day": 200000},
                "connected_accounts_count": 1,
                "connected_properties_count": 1,
                "mapped_properties_count": 1,
                "saved_report_definitions_count": 0,
                "insufficient_permission_properties_count": 0,
                "last_synced_at": None,
            }
        ),
    )

    with fastapi_dependency_overrides(app, user=user, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            for route in status_routes + [
                "/api/v1/integrations/providers",
                "/api/v1/integrations/google-analytics/capabilities",
            ]:
                ok = await client.get(route)
                assert ok.status_code == 200, f"Expected 200 on {route}, got {ok.text}"
                assert ok.json()["success"] is True

            # Non-admin denied on /integrations/admin/overview
            denied = await client.get("/api/v1/integrations/admin/overview")
            assert denied.status_code == 403

            # Explicit unsupported action HTTP endpoints across GBP (400), Pinterest (422), WhatsApp (422), Google Ads (422)
            gbp_unsupported = await client.delete(
                f"/api/v1/integrations/google-business-profile/reviews/{uuid.uuid4()}"
            )
            assert gbp_unsupported.status_code == 400
            assert gbp_unsupported.json()["error"]["code"] == "UNSUPPORTED_OPERATION"

            pin_422 = await client.post("/api/v1/integrations/pinterest/unsupported/follow_users")
            assert pin_422.status_code == 422

            wa_422 = await client.post(
                "/api/v1/integrations/whatsapp/unsupported-actions",
                json={"operation_key": "messaging.personal_group_broadcast"},
            )
            assert wa_422.status_code == 422

            gads_422 = await client.post(
                "/api/v1/integrations/google-ads/unsupported-actions",
                json={"operation": "billing.modify_payment_method"},
            )
            assert gads_422.status_code == 422

    # Platform admin succeeds on /api/v1/integrations/admin/overview
    admin_user = create_mock_user(email="superadmin@socionai.com", full_name="Admin")
    admin_user.is_platform_admin = True
    admin_user.platform_role = "SUPER_ADMIN"
    with fastapi_dependency_overrides(app, user=admin_user, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as admin_client:
            admin_ok = await admin_client.get("/api/v1/integrations/admin/overview")
            assert admin_ok.status_code == 200
            assert admin_ok.json()["data"]["total_providers"] == 10
