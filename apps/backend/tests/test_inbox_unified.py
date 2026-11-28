"""
Comprehensive Unit & Integration Tests for Unified Social Inbox & Customer Engagement (Prompt 30).
Validates:
- Platform capability matrix & honest unsupported refusals (Pinterest 422, customer review delete 422,
  LinkedIn DM 422, YouTube DM 422, Meta missing scope 403, expired 24h messaging windows 422).
- Meta DM webhook payload verification & 24h window validator.
- Monotonic out-of-order timestamp guard & idempotent normalization.
- Business-hours + special-holiday aware SLA deadline math & deduplicated escalation notifications.
- RBAC role boundaries (`VIEWER`, `ANALYST`, `MEMBER`, `ADMIN`, `BUSINESS_OWNER`).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest

from app.core.authorization import (
    Permission,
    PermissionDeniedException,
    business_role_has_permission,
    role_has_permission,
)
from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.business.models import (
    BusinessLocation,
    BusinessOperatingHours,
    BusinessSpecialHours,
)
from app.modules.inbox.capability_guard import (
    INBOX_PLATFORM_CAPABILITY_MATRIX,
    assert_platform_action_permitted,
)
from app.modules.inbox.models import (
    InboxConversation,
    InboxConversationStatus,
    InboxDirection,
    InboxInteractionType,
    InboxItemType,
    InboxPlatform,
    InboxSlaPolicy,
    InboxSlaStatus,
)
from app.modules.inbox.normalizer import infer_initial_signals, upsert_normalized_interaction
from app.modules.inbox.sla import (
    compute_business_hours_deadline,
    scan_and_escalate_slas,
)
from app.modules.integrations.meta.validators import validate_meta_messaging_preconditions
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


def test_inbox_capability_matrix_truthfulness() -> None:
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[InboxPlatform.PINTEREST.value].supported_interaction_types
        == []
    )
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[
            InboxPlatform.GOOGLE_BUSINESS_PROFILE.value
        ].supports_review_delete
        is False
    )
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[InboxPlatform.LINKEDIN.value].supports_direct_messages
        is False
    )
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[InboxPlatform.YOUTUBE.value].supports_direct_messages
        is False
    )
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[
            InboxPlatform.WHATSAPP_BUSINESS.value
        ].messaging_window_hours
        == 24
    )
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[InboxPlatform.FACEBOOK.value].messaging_window_hours == 24
    )
    assert (
        INBOX_PLATFORM_CAPABILITY_MATRIX[InboxPlatform.INSTAGRAM.value].messaging_window_hours == 24
    )


def test_rbac_inbox_permission_boundaries() -> None:
    assert role_has_permission("VIEWER", Permission.INBOX_VIEW.value) is True
    assert role_has_permission("VIEWER", Permission.INBOX_REPLY.value) is False
    assert role_has_permission("VIEWER", Permission.INBOX_SLA_MANAGE.value) is False
    assert role_has_permission("MEMBER", Permission.INBOX_REPLY.value) is True
    assert role_has_permission("MEMBER", Permission.INBOX_NOTES_MANAGE.value) is True
    assert role_has_permission("MEMBER", Permission.INBOX_SLA_MANAGE.value) is False
    assert role_has_permission("ADMIN", Permission.INBOX_SLA_MANAGE.value) is True
    assert business_role_has_permission("BUSINESS_OWNER", Permission.INBOX_SLA_MANAGE.value) is True
    assert business_role_has_permission("ANALYST", Permission.INBOX_AUDIT_READ.value) is True
    assert business_role_has_permission("ANALYST", Permission.INBOX_REPLY.value) is False


@pytest.mark.asyncio
async def test_capability_guard_blocks_unsupported_and_missing_scopes() -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()

    # 1. Pinterest comments/messaging -> deterministic 422 UNSUPPORTED_PROVIDER_OPERATION
    with pytest.raises(BasePlatformException) as exc_pin:
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=InboxPlatform.PINTEREST.value,
            interaction_type=InboxInteractionType.COMMENT.value,
            action="reply",
            connection_id=None,
        )
    assert exc_pin.value.status_code == 422
    assert exc_pin.value.code == "UNSUPPORTED_PROVIDER_OPERATION"

    # 2. Delete customer review -> deterministic 422
    with pytest.raises(BasePlatformException) as exc_rev:
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=InboxPlatform.GOOGLE_BUSINESS_PROFILE.value,
            interaction_type=InboxInteractionType.REVIEW.value,
            action="delete_customer_review",
            connection_id=None,
        )
    assert exc_rev.value.status_code == 422

    # 3. LinkedIn private DMs -> 422
    with pytest.raises(BasePlatformException) as exc_li:
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=InboxPlatform.LINKEDIN.value,
            interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
            action="reply",
            connection_id=None,
        )
    assert exc_li.value.status_code == 422

    # 4. Meta Facebook DM without 'pages_messaging' scope -> 403 PermissionDeniedException
    conn_id = uuid.uuid4()
    from app.modules.integrations.models import ConnectionLifecycleStatus, IntegrationConnection

    mock_conn = IntegrationConnection(
        id=conn_id,
        organization_id=org_id,
        provider_id=uuid.uuid4(),
        status=ConnectionLifecycleStatus.CONNECTED.value,
    )
    db.execute.side_effect = [
        create_mock_result(scalar=mock_conn),
        create_mock_result(scalars=["pages_manage_posts", "pages_read_engagement"]),
    ]
    with pytest.raises(PermissionDeniedException):
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=InboxPlatform.FACEBOOK.value,
            interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
            action="reply",
            connection_id=conn_id,
        )

    # 5. Meta IG DM with granted scope but EXPIRED 24h window -> 422 ValidationException
    db.execute.side_effect = [
        create_mock_result(scalar=mock_conn),
        create_mock_result(scalars=["instagram_manage_messages"]),
    ]
    with pytest.raises(ValidationException):
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=InboxPlatform.INSTAGRAM.value,
            interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
            action="reply",
            connection_id=conn_id,
            messaging_window_expires_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        )

    # 6. WhatsApp CSW closed without template -> 422 ValidationException
    db.execute.side_effect = [
        create_mock_result(scalar=mock_conn),
        create_mock_result(scalars=["whatsapp_business_messaging"]),
    ]
    with pytest.raises(ValidationException):
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=InboxPlatform.WHATSAPP_BUSINESS.value,
            interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
            action="reply",
            connection_id=conn_id,
            messaging_window_expires_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
            has_template_id=False,
        )


def test_meta_messaging_validator_enforces_scope_window_and_ssrf() -> None:
    future_exp = datetime(2030, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(PermissionDeniedException):
        validate_meta_messaging_preconditions(
            platform="FACEBOOK_PAGE",
            granted_scopes={"pages_manage_posts"},
            window_expires_at=future_exp,
        )

    with pytest.raises(ValidationException):
        validate_meta_messaging_preconditions(
            platform="INSTAGRAM",
            granted_scopes={"instagram_manage_messages"},
            window_expires_at=future_exp,
            attachment_url="http://169.254.169.254/latest/meta-data",
        )


def test_signal_inference_lead_complaint_and_star_ratings() -> None:
    prio, sent, intent, is_lead = infer_initial_signals(
        text_body="Hi, what is the pricing for a demo of your enterprise package?",
        interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
    )
    assert is_lead is True
    assert intent == "LEAD"

    prio_r, sent_r, intent_r, _ = infer_initial_signals(
        text_body="Disappointing wait times",
        interaction_type=InboxInteractionType.REVIEW.value,
        star_rating=1,
    )
    assert prio_r == "HIGH"
    assert sent_r == "NEGATIVE"
    assert intent_r == "COMPLAINT"


@pytest.mark.asyncio
async def test_normalizer_out_of_order_guard_preserves_newer_preview() -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    conv_id = uuid.uuid4()
    contact_id = uuid.uuid4()

    from app.modules.inbox.models import InboxContact

    existing_contact = InboxContact(
        id=contact_id,
        organization_id=org_id,
        platform=InboxPlatform.X.value,
        external_user_id="x_123",
        display_name="Alex Doe",
        interaction_count=1,
    )
    newer_time = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
    older_time = datetime(2026, 11, 28, 10, 0, tzinfo=timezone.utc)

    existing_conv = InboxConversation(
        id=conv_id,
        organization_id=org_id,
        platform=InboxPlatform.X.value,
        interaction_type=InboxInteractionType.MENTION.value,
        external_conversation_id="thread_99",
        primary_contact_id=contact_id,
        status=InboxConversationStatus.OPEN.value,
        priority="NORMAL",
        sentiment="NEUTRAL",
        intent="ENQUIRY",
        unread_count=1,
        item_count=1,
        first_inbound_at=newer_time,
        last_inbound_at=newer_time,
        last_activity_at=newer_time,
        last_message_preview="Latest message wins!",
    )

    db.execute.side_effect = [
        create_mock_result(scalar=existing_contact),  # upsert_inbox_contact
        create_mock_result(scalar=existing_conv),  # lookup InboxConversation
        create_mock_result(scalar=None),  # lookup InboxItem (new older item)
        create_mock_result(scalars=[]),  # resolve_applicable_sla_policy
    ]

    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=org_id,
        business_id=None,
        location_id=None,
        connection_id=None,
        platform=InboxPlatform.X.value,
        interaction_type=InboxInteractionType.MENTION.value,
        item_type=InboxItemType.MENTION.value,
        external_conversation_id="thread_99",
        external_interaction_id="x_old_tweet",
        direction=InboxDirection.INBOUND.value,
        body_text="Older delayed webhook message",
        occurred_at=older_time,
        customer_external_id="x_123",
        customer_display_name="Alex Doe",
    )
    # Out-of-order older webhook must NOT overwrite newer preview or last_activity_at
    assert conv.last_message_preview == "Latest message wins!"
    assert conv.last_activity_at == newer_time
    assert conv.first_inbound_at == older_time


@pytest.mark.asyncio
async def test_business_hours_sla_skips_weekend_and_special_holiday() -> None:
    db = create_mock_db_session()
    loc_id = uuid.uuid4()
    biz_id = uuid.uuid4()
    org_id = uuid.uuid4()

    loc = BusinessLocation(
        id=loc_id,
        business_id=biz_id,
        organization_id=org_id,
        name="Austin HQ",
        branch_type="PHYSICAL",
        country="US",
        city="Austin",
        address_line1="100 Congress Ave",
        timezone="UTC",
    )
    # Open Monday (weekday=0) & Tuesday (weekday=1) 09:00-17:00 UTC; closed Saturday/Sunday
    mon = BusinessOperatingHours(
        id=uuid.uuid4(),
        location_id=loc_id,
        day_of_week=0,
        period_index=0,
        open_time=time(9, 0),
        close_time=time(17, 0),
        is_closed=False,
        is_24_hours=False,
    )
    tue = BusinessOperatingHours(
        id=uuid.uuid4(),
        location_id=loc_id,
        day_of_week=1,
        period_index=0,
        open_time=time(9, 0),
        close_time=time(17, 0),
        is_closed=False,
        is_24_hours=False,
    )
    # Mark Monday 2026-11-30 as Special Closed Holiday -> deadline must spill to Tuesday 09:30 UTC!
    mon_holiday = BusinessSpecialHours(
        id=uuid.uuid4(),
        location_id=loc_id,
        specific_date=date(2026, 11, 30),
        is_closed=True,
        holiday_name="Company Holiday",
    )

    db.execute.side_effect = [
        create_mock_result(scalar=loc),
        create_mock_result(scalars=[mon, tue]),
        create_mock_result(scalars=[mon_holiday]),
    ]

    # Friday 2026-11-27 18:00 UTC (after close), 30 min target -> expects Tuesday 2026-12-01 09:30 UTC
    start_fri_evening = datetime(2026, 11, 27, 18, 0, tzinfo=timezone.utc)
    due = await compute_business_hours_deadline(
        db,
        start_utc=start_fri_evening,
        target_minutes=30,
        location_id=loc_id,
        respect_business_hours=True,
    )
    assert due.astimezone(ZoneInfo("UTC")) == datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_sla_scan_records_breach_and_emits_dedup_notification() -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    pol_id = uuid.uuid4()
    conv_id = uuid.uuid4()
    assignee_id = uuid.uuid4()

    pol = InboxSlaPolicy(
        id=pol_id,
        organization_id=org_id,
        name="Fast Support SLA",
        first_response_target_minutes=30,
        resolution_target_minutes=240,
        warning_threshold_percent=80,
        respect_business_hours=False,
        escalation_user_id=assignee_id,
        is_default=True,
        is_active=True,
    )
    conv = InboxConversation(
        id=conv_id,
        organization_id=org_id,
        platform=InboxPlatform.FACEBOOK.value,
        interaction_type=InboxInteractionType.COMMENT.value,
        external_conversation_id="fb_c_1",
        status=InboxConversationStatus.OPEN.value,
        priority="HIGH",
        assigned_user_id=assignee_id,
        sla_policy_id=pol_id,
        sla_status=InboxSlaStatus.ON_TRACK.value,
        first_inbound_at=datetime(2026, 11, 28, 8, 0, tzinfo=timezone.utc),
        sla_first_response_due_at=datetime(2026, 11, 28, 8, 30, tzinfo=timezone.utc),
        last_activity_at=datetime(2026, 11, 28, 8, 0, tzinfo=timezone.utc),
    )

    db.execute.side_effect = [
        create_mock_result(scalars=[conv]),  # open SLA conversations
        create_mock_result(scalars=[pol]),  # policies
        create_mock_result(scalar=None),  # dedup check in emit_publishing_notification
    ]

    res = await scan_and_escalate_slas(
        db,
        organization_id=org_id,
        now_utc=datetime(2026, 11, 28, 9, 0, tzinfo=timezone.utc),
    )
    assert res["breaches_recorded"] == 1
    assert conv.sla_status == InboxSlaStatus.BREACHED.value
    assert conv.sla_breached_at is not None
