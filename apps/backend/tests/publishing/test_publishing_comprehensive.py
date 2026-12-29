"""
Comprehensive Tests for Content Calendar & Omnichannel Publishing Scheduler (Prompt 28):
State Machine, DST-Safe Timezone Engine, Media/URL Validators, Channel Adapter Helpers,
Deduplicated Notifications (with Email Hook), and FastAPI Router Auth/Contracts.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.exceptions import BasePlatformException, ValidationException
from app.main import app
from app.modules.integrations.resilience import ProviderErrorCategory
from app.modules.publishing import router as pub_router
from app.modules.publishing.channel_adapters import (
    _combine_post_copy,
    _is_connection_active,
    _normalize_exception,
    _resolve_external_media_url,
)
from app.modules.publishing.models import PublishingNotification
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.publishing.ports import PublishingDispatchRequest
from app.modules.publishing.state_machine import (
    CANCELLED,
    DRAFT,
    FAILED,
    PARTIALLY_PUBLISHED,
    PAUSED,
    PUBLISHED,
    PUBLISHING,
    REQUIRES_ATTENTION,
    SCHEDULED,
    compute_aggregate_schedule_status,
    validate_target_transition,
)
from app.modules.publishing.timezone_utils import (
    format_utc_in_timezone,
    resolve_schedule_datetime,
    validate_timezone_name,
)
from app.modules.publishing.validators import (
    validate_presign_media_descriptor,
    validate_safe_link_url,
    validate_target_content_and_media,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_publishing_state_machine_and_aggregate_rollup() -> None:
    assert validate_target_transition(DRAFT, SCHEDULED) == SCHEDULED
    assert validate_target_transition(SCHEDULED, PAUSED) == PAUSED
    with pytest.raises(ValidationException, match="Invalid publishing target state transition"):
        validate_target_transition(PUBLISHED, SCHEDULED)

    assert compute_aggregate_schedule_status([]) == DRAFT
    assert compute_aggregate_schedule_status([PUBLISHED, PUBLISHED]) == PUBLISHED
    assert compute_aggregate_schedule_status([PUBLISHED, FAILED]) == PARTIALLY_PUBLISHED
    assert compute_aggregate_schedule_status([FAILED, FAILED]) == FAILED
    assert compute_aggregate_schedule_status([CANCELLED, CANCELLED]) == CANCELLED
    assert compute_aggregate_schedule_status([REQUIRES_ATTENTION, SCHEDULED]) == REQUIRES_ATTENTION
    assert compute_aggregate_schedule_status([PUBLISHING, SCHEDULED]) == PUBLISHING


def test_publishing_timezone_utils_dst_gaps_folds_and_past_guards() -> None:
    assert validate_timezone_name("America/New_York") == "America/New_York"
    with pytest.raises(ValidationException):
        validate_timezone_name("Mars/Olympus_Mons")

    # Spring-forward nonexistent local time in New York (2026-03-08 02:30)
    with pytest.raises(ValidationException, match="spring-forward"):
        resolve_schedule_datetime(
            datetime(2026, 3, 8, 2, 30),
            timezone_name="America/New_York",
            allow_past_for_immediate=True,
        )

    # Fall-back ambiguous local time in New York (2026-11-01 01:30)
    fold0 = resolve_schedule_datetime(
        datetime(2026, 11, 1, 1, 30),
        timezone_name="America/New_York",
        dst_fold=0,
        allow_past_for_immediate=True,
    )
    fold1 = resolve_schedule_datetime(
        datetime(2026, 11, 1, 1, 30),
        timezone_name="America/New_York",
        dst_fold=1,
        allow_past_for_immediate=True,
    )
    assert fold0.is_dst_ambiguous is True
    assert fold0.scheduled_at_utc != fold1.scheduled_at_utc
    assert len(fold0.warnings) == 1

    # Past schedule blocked unless allow_past_for_immediate
    with pytest.raises(ValidationException, match="in the future"):
        resolve_schedule_datetime(
            datetime.now(timezone.utc) - timedelta(minutes=10),
            timezone_name="UTC",
            allow_past_for_immediate=False,
        )

    formatted = format_utc_in_timezone(
        datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc), "Asia/Kolkata"
    )
    assert formatted is not None and "+05:30" in formatted


def test_publishing_validators_and_channel_adapter_helpers() -> None:
    assert validate_safe_link_url(None) is None
    with pytest.raises(ValidationException, match="SSRF"):
        validate_safe_link_url("http://127.0.0.1:8000/internal")
    with pytest.raises(ValidationException, match="SSRF"):
        validate_safe_link_url("http://insecure.example.com")
    assert (
        validate_safe_link_url("https://socionai.example.com/offer")
        == "https://socionai.example.com/offer"
    )

    assert validate_presign_media_descriptor(
        media_kind="image", mime_type="image/png", byte_length=2048
    ) == ("IMAGE", "image/png")
    with pytest.raises(ValidationException, match="20 MB"):
        validate_presign_media_descriptor(
            media_kind="IMAGE", mime_type="image/jpeg", byte_length=30 * 1024 * 1024
        )
    with pytest.raises(ValidationException, match="Unsupported media_kind"):
        validate_presign_media_descriptor(
            media_kind="AUDIO", mime_type="audio/mpeg", byte_length=1024
        )

    unsupported = validate_target_content_and_media(
        provider_key="snapchat",
        base_title="Title",
        base_body="Body",
        link_url=None,
        hashtags=[],
        content_type="SOCIAL_POST",
        variant_payload={},
        media_assets=[],
    )
    assert unsupported.is_valid is False

    # Channel adapter helper checks
    assert _is_connection_active("CONNECTED") is True
    assert _is_connection_active("REVOKED") is False

    req = PublishingDispatchRequest(
        organization_id=uuid.uuid4(),
        schedule_id=uuid.uuid4(),
        target_id=uuid.uuid4(),
        business_id=uuid.uuid4(),
        location_id=None,
        provider_key="linkedin",
        external_account_ref_id="urn:li:organization:1",
        integration_connection_id=None,
        title="Launch",
        body_text="Shipped Enterprise Release",
        link_url=None,
        hashtags=["SaaS", "#Enterprise"],
        content_type="SOCIAL_POST",
        variant_payload={},
        media_assets=[],
        idempotency_key="idem-1",
    )
    combined = _combine_post_copy(req)
    assert "#SaaS #Enterprise" in combined

    # External HTTPS media URL vs MinIO sandbox translation
    assert (
        _resolve_external_media_url({"source_url": "https://cdn.example.com/a.jpg"})
        == "https://cdn.example.com/a.jpg"
    )
    assert _resolve_external_media_url(
        {"s3_key": "org/1/hero.png", "media_ref_token": "tok123", "filename": "hero.png"}
    ).startswith("https://media-sandbox.socionai-cdn.example/staged/tok123/")

    auth_err = _normalize_exception(
        BasePlatformException("OAuth token revoked", code="REVOKED", status_code=401),
        "meta_facebook",
    )
    assert auth_err.status == REQUIRES_ATTENTION
    assert auth_err.requires_reauth is True
    assert auth_err.is_retryable is False

    timeout_err = _normalize_exception(
        BasePlatformException("Gateway timeout waiting upstream", code="TIMEOUT", status_code=504),
        "x",
    )
    assert timeout_err.ambiguous_provider_state is True
    assert timeout_err.is_retryable is True

    val_err = _normalize_exception(ValidationException("Too long"), "x")
    assert val_err.error_category == ProviderErrorCategory.PERMANENT_BAD_REQUEST.value
    assert val_err.is_retryable is False


@pytest.mark.asyncio
async def test_publishing_notifications_dedup_and_email_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    existing = PublishingNotification(
        id=uuid.uuid4(),
        organization_id=org_id,
        notification_type="PUBLISH_FAILED",
        severity="ERROR",
        title="Already Sent",
        message="Dup",
        dedup_key="dedup:target:1",
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalar=existing))
    returned = await emit_publishing_notification(
        db,
        organization_id=org_id,
        notification_type="PUBLISH_FAILED",
        title="Should Deduplicate",
        message="Dup",
        dedup_key="dedup:target:1",
    )
    assert returned.id == existing.id
    db.add.assert_not_called()

    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    email_send = AsyncMock(return_value=type("R", (), {"status": "SENT"})())
    monkeypatch.setattr("app.common.email.EmailService.send_email", email_send)
    created = await emit_publishing_notification(
        db,
        organization_id=org_id,
        notification_type="PUBLISH_FAILED",
        title="Target Failed",
        message="Post publish failed",
        dedup_key="dedup:target:2",
        metadata={"otp_code": "123456", "safe": "ok"},
        request_email_hook=True,
        recipient_email="owner@socionai.com",
    )
    assert created.email_delivery_status == "SENT"
    email_send.assert_awaited_once()
    sent_req = email_send.call_args.args[1]
    assert "otp_code" not in sent_req.metadata
    assert sent_req.metadata["safe"] == "ok"


@pytest.mark.asyncio
async def test_publishing_router_auth_and_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        for ep in [
            "/api/v1/publishing/destinations",
            "/api/v1/publishing/calendar",
            "/api/v1/publishing/queue",
            "/api/v1/publishing/history",
            "/api/v1/publishing/notifications",
        ]:
            assert (await anon.get(ep)).status_code == 401

    user = create_mock_user(email="pub.owner@socionai.com")
    user.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()

    monkeypatch.setattr(
        pub_router.service, "list_publishable_destinations", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(
        pub_router.service,
        "get_calendar_view",
        AsyncMock(
            return_value={
                "view_mode": "month",
                "anchor_date": date.today(),
                "timezone": "UTC",
                "range_start_utc": datetime.now(timezone.utc),
                "range_end_utc": datetime.now(timezone.utc) + timedelta(days=30),
                "total": 0,
                "items": [],
                "schedules": [],
            }
        ),
    )
    monkeypatch.setattr(
        pub_router.service,
        "list_publishing_queue",
        AsyncMock(return_value={"total": 0, "counts_by_status": {}, "targets": []}),
    )
    monkeypatch.setattr(
        pub_router.service,
        "preflight_validate_targets",
        AsyncMock(return_value={"is_valid": True, "results": []}),
    )

    with fastapi_dependency_overrides(app, user=user, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            assert (await client.get("/api/v1/publishing/destinations")).status_code == 200
            cal = await client.get("/api/v1/publishing/calendar")
            assert cal.status_code == 200
            assert cal.json()["data"]["view_mode"] == "month"
            q = await client.get("/api/v1/publishing/queue")
            assert q.status_code == 200
            val = await client.post(
                "/api/v1/publishing/validate",
                json={
                    "business_id": str(uuid.uuid4()),
                    "title": "Check",
                    "base_body": "Body",
                    "targets": [{"provider_key": "linkedin", "external_account_ref_id": "urn:1"}],
                },
            )
            assert val.status_code == 200
            assert val.json()["data"]["is_valid"] is True
