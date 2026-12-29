"""
Comprehensive Tests for Unified Social Inbox & Engagement Management (Prompt 30):
Signal Inference, Unsupported Platform Guards (422), Business-Hours SLA Deadline Engine,
SLA Inbound/Reply/Resolution Updates, and FastAPI Router Auth & Endpoints.
"""

from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta, timezone
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.exceptions import BasePlatformException
from app.main import app
from app.modules.business.models import (
    BusinessLocation,
    BusinessOperatingHours,
)
from app.modules.inbox import router as inbox_router
from app.modules.inbox.capability_guard import reject_unsupported_inbox_operation
from app.modules.inbox.models import (
    InboxConversation,
    InboxIntent,
    InboxInteractionType,
    InboxPlatform,
    InboxPriority,
    InboxSentiment,
    InboxSlaStatus,
)
from app.modules.inbox.normalizer import infer_initial_signals
from app.modules.inbox.sla import (
    compute_business_hours_deadline,
    update_sla_on_outbound_reply,
    update_sla_on_resolution,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_inbox_signal_inference_and_unsupported_operation_guards() -> None:
    prio, sent, intent, is_lead = infer_initial_signals(
        text_body="Terrible service at checkout",
        interaction_type=InboxInteractionType.REVIEW.value,
        star_rating=1,
    )
    assert (prio, sent, intent, is_lead) == (
        InboxPriority.HIGH.value,
        InboxSentiment.NEGATIVE.value,
        InboxIntent.COMPLAINT.value,
        False,
    )

    prio5, sent5, intent5, _ = infer_initial_signals(
        text_body="Love the espresso!",
        interaction_type=InboxInteractionType.REVIEW.value,
        star_rating=5,
    )
    assert (prio5, sent5, intent5) == (
        InboxPriority.NORMAL.value,
        InboxSentiment.POSITIVE.value,
        InboxIntent.REVIEW.value,
    )

    prio_dm, sent_dm, intent_dm, _ = infer_initial_signals(
        text_body="What are your weekend hours?",
        interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
    )
    assert (prio_dm, sent_dm, intent_dm) == (
        InboxPriority.NORMAL.value,
        InboxSentiment.NEUTRAL.value,
        InboxIntent.ENQUIRY.value,
    )

    with pytest.raises(BasePlatformException) as pin_exc:
        reject_unsupported_inbox_operation(
            platform=InboxPlatform.PINTEREST.value,
            operation="comments",
            reason="Unsupported",
        )
    assert pin_exc.value.status_code == 422

    with pytest.raises(BasePlatformException) as gen_exc:
        reject_unsupported_inbox_operation(
            platform=InboxPlatform.GOOGLE_BUSINESS_PROFILE.value,
            operation="delete_customer_review",
            reason="Google forbids deleting customer reviews.",
        )
    assert gen_exc.value.status_code == 422


@pytest.mark.asyncio
async def test_inbox_sla_business_hours_deadline_and_status_updates() -> None:
    db = create_mock_db_session()
    start = datetime(2026, 11, 2, 16, 30, tzinfo=timezone.utc)  # Monday 16:30 UTC

    # Without business-hours respect -> flat delta
    flat = await compute_business_hours_deadline(
        db,
        start_utc=start,
        target_minutes=60,
        location_id=uuid.uuid4(),
        respect_business_hours=False,
    )
    assert flat == start + timedelta(minutes=60)

    # Respecting 09:00-17:00 Mon-Tue business hours wraps remainder to Tuesday 09:30
    loc = BusinessLocation(
        id=uuid.uuid4(),
        business_id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        name="HQ",
        country="US",
        city="UTC Town",
        address_line1="1 Main",
        timezone="UTC",
    )
    op_mon = BusinessOperatingHours(
        id=uuid.uuid4(),
        location_id=loc.id,
        day_of_week=0,  # Monday
        period_index=0,
        open_time=time(9, 0),
        close_time=time(17, 0),
        is_closed=False,
        is_24_hours=False,
    )
    op_tue = BusinessOperatingHours(
        id=uuid.uuid4(),
        location_id=loc.id,
        day_of_week=1,  # Tuesday
        period_index=0,
        open_time=time(9, 0),
        close_time=time(17, 0),
        is_closed=False,
        is_24_hours=False,
    )
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=loc),
            create_mock_result(scalars=[op_mon, op_tue]),
            create_mock_result(scalars=[]),
        ]
    )
    deadline = await compute_business_hours_deadline(
        db,
        start_utc=start,
        target_minutes=90,
        location_id=loc.id,
        respect_business_hours=True,
    )
    assert deadline == datetime(2026, 11, 3, 10, 0, tzinfo=timezone.utc)

    # Conversation SLA reply & resolution tracking
    conv = InboxConversation(
        id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        sla_policy_id=uuid.uuid4(),
        platform=InboxPlatform.LINKEDIN.value,
        interaction_type=InboxInteractionType.COMMENT.value,
        external_conversation_id="ext_conv_1",
        sla_status=InboxSlaStatus.ON_TRACK.value,
        sla_first_response_due_at=start + timedelta(minutes=60),
        sla_resolution_due_at=start + timedelta(minutes=120),
    )
    replied_at = start + timedelta(minutes=20)
    update_sla_on_outbound_reply(conv, replied_at=replied_at)
    assert conv.first_response_at == replied_at
    assert conv.sla_status == InboxSlaStatus.ON_TRACK.value

    resolved_at = start + timedelta(minutes=45)
    update_sla_on_resolution(conv, resolved_at=resolved_at)
    assert conv.resolved_at == resolved_at
    assert conv.sla_status == InboxSlaStatus.MET.value


@pytest.mark.asyncio
async def test_inbox_router_auth_and_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    app.dependency_overrides.clear()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        for path in [
            "/api/v1/inbox/capabilities",
            "/api/v1/inbox/conversations",
            "/api/v1/inbox/labels",
            "/api/v1/inbox/contacts",
            "/api/v1/inbox/saved-views",
            "/api/v1/inbox/saved-replies",
            "/api/v1/inbox/sla-policies",
            "/api/v1/inbox/audit-logs",
        ]:
            assert (await anon.get(path)).status_code == 401

    user = create_mock_user(email="inbox.agent@socionai.com", full_name="Agent")
    user.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()

    monkeypatch.setattr(inbox_router.service, "list_inbox_capabilities", AsyncMock(return_value=[]))
    monkeypatch.setattr(inbox_router.service, "list_labels", AsyncMock(return_value=[]))
    monkeypatch.setattr(inbox_router.service, "list_saved_views", AsyncMock(return_value=[]))
    monkeypatch.setattr(inbox_router.service, "list_saved_replies", AsyncMock(return_value=[]))
    monkeypatch.setattr(inbox_router.service, "list_sla_policies", AsyncMock(return_value=[]))
    monkeypatch.setattr(inbox_router.service, "list_inbox_audit_logs", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        inbox_router.service,
        "export_inbox_audit_csv",
        AsyncMock(return_value="id,event\n1,REPLIED\n"),
    )

    with fastapi_dependency_overrides(app, user=user, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            for path in [
                "/api/v1/inbox/capabilities",
                "/api/v1/inbox/labels",
                "/api/v1/inbox/saved-views",
                "/api/v1/inbox/saved-replies",
                "/api/v1/inbox/sla-policies",
                "/api/v1/inbox/audit-logs",
            ]:
                resp = await client.get(path)
                assert resp.status_code == 200, f"{path}: {resp.text}"

            csv_resp = await client.get("/api/v1/inbox/audit-logs/export")
            assert csv_resp.status_code == 200
            assert "REPLIED" in csv_resp.text
