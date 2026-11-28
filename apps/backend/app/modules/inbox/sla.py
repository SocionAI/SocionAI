"""
Business-Hours & Special-Holiday Aware SLA Deadline Engine + Escalation Scanner.
Reuses Prompt 16 `BusinessOperatingHours` & `BusinessSpecialHours` schedules accurately
without duplicating location calendars, and emits deduplicated `PublishingNotification` alerts.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.business.models import (
    BusinessLocation,
    BusinessOperatingHours,
    BusinessSpecialHours,
)
from app.modules.inbox.models import (
    InboxAuditLog,
    InboxConversation,
    InboxConversationStatus,
    InboxSlaPolicy,
    InboxSlaStatus,
)
from app.modules.publishing.models import PublishingNotificationType
from app.modules.publishing.notifications import emit_publishing_notification

TERMINAL_OR_RESOLVED_STATUSES = {
    InboxConversationStatus.RESOLVED.value,
    InboxConversationStatus.CLOSED.value,
    InboxConversationStatus.ARCHIVED.value,
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def resolve_applicable_sla_policy(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    platform: str,
    priority: str,
) -> InboxSlaPolicy | None:
    """Selects most specific active SLA policy (location > business > org; platform+priority match)."""
    rows = list(
        (
            await db.execute(
                select(InboxSlaPolicy).where(
                    InboxSlaPolicy.organization_id == organization_id,
                    InboxSlaPolicy.is_active.is_(True),
                    InboxSlaPolicy.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        return None

    def _score(p: InboxSlaPolicy) -> tuple[int, int, int, int, int]:
        if p.location_id is not None and p.location_id != location_id:
            return (-1, -1, -1, -1, -1)
        if p.business_id is not None and p.business_id != business_id:
            return (-1, -1, -1, -1, -1)
        if p.platform and p.platform != platform:
            return (-1, -1, -1, -1, -1)
        if p.priority and p.priority.upper() != priority.upper():
            return (-1, -1, -1, -1, -1)
        return (
            1 if p.location_id is not None else 0,
            1 if p.business_id is not None else 0,
            1 if p.platform else 0,
            1 if p.priority else 0,
            1 if p.is_default else 0,
        )

    candidates = [(_score(p), p) for p in rows if _score(p)[0] >= 0]
    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


async def compute_business_hours_deadline(
    db: AsyncSession,
    *,
    start_utc: datetime,
    target_minutes: int,
    location_id: uuid.UUID | None,
    respect_business_hours: bool,
) -> datetime:
    """
    Computes exact SLA deadline in UTC respecting `BusinessOperatingHours` & `BusinessSpecialHours`
    for `location_id` when configured; bounded at +90 days against all-closed configurations.
    """
    start = _ensure_utc(start_utc)
    mins_needed = max(1, int(target_minutes))
    if not respect_business_hours or location_id is None:
        return start + timedelta(minutes=mins_needed)

    location = (
        await db.execute(
            select(BusinessLocation).where(
                BusinessLocation.id == location_id,
                BusinessLocation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if location is None:
        return start + timedelta(minutes=mins_needed)

    weekly_rows = list(
        (
            await db.execute(
                select(BusinessOperatingHours).where(
                    BusinessOperatingHours.location_id == location.id
                )
            )
        )
        .scalars()
        .all()
    )
    if not weekly_rows:
        return start + timedelta(minutes=mins_needed)

    special_rows = list(
        (
            await db.execute(
                select(BusinessSpecialHours).where(BusinessSpecialHours.location_id == location.id)
            )
        )
        .scalars()
        .all()
    )
    special_by_date = {row.specific_date: row for row in special_rows}
    weekly_by_day: dict[int, list[BusinessOperatingHours]] = {}
    for wr in weekly_rows:
        weekly_by_day.setdefault(wr.day_of_week, []).append(wr)

    tz = ZoneInfo(location.timezone or "UTC")
    cursor_utc = start
    remaining = mins_needed

    # Iterate day by day up to 90 days max (prevents infinite loops if location closed indefinitely)
    for _ in range(90):
        local_dt = cursor_utc.astimezone(tz)
        day_date = local_dt.date()
        weekday = local_dt.weekday()
        day_start_local = datetime.combine(day_date, datetime.min.time(), tzinfo=tz)
        next_day_local = day_start_local + timedelta(days=1)

        intervals: list[tuple[datetime, datetime]] = []
        special = special_by_date.get(day_date)
        if special is not None:
            if not special.is_closed and special.open_time and special.close_time:
                s_dt = datetime.combine(day_date, special.open_time, tzinfo=tz)
                e_dt = datetime.combine(day_date, special.close_time, tzinfo=tz)
                if e_dt > s_dt:
                    intervals.append((s_dt, e_dt))
        else:
            day_periods = sorted(weekly_by_day.get(weekday, []), key=lambda p: p.period_index)
            if any(p.is_24_hours for p in day_periods):
                intervals.append((day_start_local, next_day_local))
            else:
                for p in day_periods:
                    if p.is_closed or not p.open_time or not p.close_time:
                        continue
                    s_dt = datetime.combine(day_date, p.open_time, tzinfo=tz)
                    e_dt = datetime.combine(day_date, p.close_time, tzinfo=tz)
                    if e_dt > s_dt:
                        intervals.append((s_dt, e_dt))

        for iv_start_local, iv_end_local in intervals:
            iv_start = iv_start_local.astimezone(timezone.utc)
            iv_end = iv_end_local.astimezone(timezone.utc)
            effective_start = max(cursor_utc, iv_start)
            if iv_end <= effective_start:
                continue
            avail_mins = int((iv_end - effective_start).total_seconds() // 60)
            if remaining <= avail_mins:
                return effective_start + timedelta(minutes=remaining)
            remaining -= avail_mins

        cursor_utc = next_day_local.astimezone(timezone.utc)

    return start + timedelta(minutes=mins_needed)


async def apply_sla_on_inbound(
    db: AsyncSession,
    *,
    conversation: InboxConversation,
    inbound_at: datetime,
) -> None:
    """Initializes or refreshes SLA deadlines on an active conversation upon inbound interaction."""
    if conversation.status in TERMINAL_OR_RESOLVED_STATUSES:
        return
    policy = await resolve_applicable_sla_policy(
        db,
        organization_id=conversation.organization_id,
        business_id=conversation.business_id,
        location_id=conversation.location_id,
        platform=conversation.platform,
        priority=conversation.priority,
    )
    if policy is None:
        return
    conversation.sla_policy_id = policy.id
    if conversation.first_response_at is None and conversation.sla_first_response_due_at is None:
        conversation.sla_first_response_due_at = await compute_business_hours_deadline(
            db,
            start_utc=inbound_at,
            target_minutes=policy.first_response_target_minutes,
            location_id=conversation.location_id,
            respect_business_hours=policy.respect_business_hours,
        )
    if conversation.sla_resolution_due_at is None:
        conversation.sla_resolution_due_at = await compute_business_hours_deadline(
            db,
            start_utc=inbound_at,
            target_minutes=policy.resolution_target_minutes,
            location_id=conversation.location_id,
            respect_business_hours=policy.respect_business_hours,
        )
    if conversation.sla_status in {InboxSlaStatus.NONE.value, InboxSlaStatus.MET.value}:
        conversation.sla_status = InboxSlaStatus.ON_TRACK.value


def update_sla_on_outbound_reply(conversation: InboxConversation, *, replied_at: datetime) -> None:
    """Marks first response SLA satisfied when an outbound human reply goes out in time."""
    if conversation.first_response_at is None:
        conversation.first_response_at = replied_at
    if conversation.sla_first_response_due_at is not None and conversation.sla_status in {
        InboxSlaStatus.ON_TRACK.value,
        InboxSlaStatus.AT_RISK.value,
    }:
        due = _ensure_utc(conversation.sla_first_response_due_at)
        if _ensure_utc(replied_at) <= due:
            conversation.sla_status = InboxSlaStatus.ON_TRACK.value


def update_sla_on_resolution(conversation: InboxConversation, *, resolved_at: datetime) -> None:
    """Evaluates whether conversation resolution met its active SLA."""
    conversation.resolved_at = resolved_at
    if conversation.sla_policy_id is None:
        return
    if conversation.sla_breached_at is not None:
        return
    due_res = conversation.sla_resolution_due_at
    if due_res is not None and _ensure_utc(resolved_at) > _ensure_utc(due_res):
        conversation.sla_status = InboxSlaStatus.BREACHED.value
        conversation.sla_breached_at = resolved_at
    else:
        conversation.sla_status = InboxSlaStatus.MET.value


async def scan_and_escalate_slas(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    now_utc: datetime | None = None,
) -> dict[str, int]:
    """Scans open conversations inside an organization for at-risk warnings & SLA breaches."""
    now = _ensure_utc(now_utc or datetime.now(timezone.utc))
    convs = list(
        (
            await db.execute(
                select(InboxConversation)
                .where(
                    InboxConversation.organization_id == organization_id,
                    InboxConversation.is_deleted.is_(False),
                    InboxConversation.sla_policy_id.is_not(None),
                    InboxConversation.status.notin_(list(TERMINAL_OR_RESOLVED_STATUSES)),
                    InboxConversation.sla_status.in_(
                        [InboxSlaStatus.ON_TRACK.value, InboxSlaStatus.AT_RISK.value]
                    ),
                )
                .order_by(desc(InboxConversation.last_activity_at))
                .limit(200)
            )
        )
        .scalars()
        .all()
    )
    policies = {
        p.id: p
        for p in (
            await db.execute(
                select(InboxSlaPolicy).where(InboxSlaPolicy.organization_id == organization_id)
            )
        )
        .scalars()
        .all()
    }

    warnings = 0
    breaches = 0
    for conv in convs:
        pol = policies.get(conv.sla_policy_id) if conv.sla_policy_id else None
        due_dt = (
            conv.sla_first_response_due_at
            if conv.first_response_at is None and conv.sla_first_response_due_at is not None
            else conv.sla_resolution_due_at
        )
        start_ref = conv.first_inbound_at or conv.created_at
        if due_dt is None or start_ref is None:
            continue
        due = _ensure_utc(due_dt)
        start = _ensure_utc(start_ref)

        recipient = conv.assigned_user_id or (pol.escalation_user_id if pol else None)

        if now >= due:
            conv.sla_status = InboxSlaStatus.BREACHED.value
            if conv.sla_breached_at is None:
                conv.sla_breached_at = now
                breaches += 1
                await emit_publishing_notification(
                    db,
                    organization_id=organization_id,
                    business_id=conv.business_id,
                    recipient_user_id=recipient,
                    notification_type=PublishingNotificationType.INBOX_SLA_BREACHED.value,
                    severity="ERROR",
                    title=f"SLA Breached: {conv.platform.upper()} thread",
                    message=(
                        f"Conversation '{conv.subject_title or conv.external_conversation_id}' "
                        f"missed SLA target at {due.isoformat()}."
                    ),
                    dedup_key=f"inbox_sla_breach:{conv.id}",
                    metadata={
                        "conversation_id": str(conv.id),
                        "platform": conv.platform,
                        "escalation_team_id": str(pol.escalation_team_id)
                        if pol and pol.escalation_team_id
                        else None,
                    },
                    request_email_hook=True,
                )
                db.add(
                    InboxAuditLog(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        business_id=conv.business_id,
                        location_id=conv.location_id,
                        conversation_id=conv.id,
                        action="inbox:sla_breached",
                        resource_type="inbox_conversation",
                        resource_id=str(conv.id),
                        severity="WARNING",
                        details_json={"due_at": due.isoformat()},
                    )
                )
            continue

        threshold_pct = (pol.warning_threshold_percent if pol else 80) / 100.0
        total_secs = max(60.0, (due - start).total_seconds())
        elapsed_secs = (now - start).total_seconds()
        if (elapsed_secs / total_secs) >= threshold_pct and conv.sla_warning_sent_at is None:
            conv.sla_status = InboxSlaStatus.AT_RISK.value
            conv.sla_warning_sent_at = now
            warnings += 1
            await emit_publishing_notification(
                db,
                organization_id=organization_id,
                business_id=conv.business_id,
                recipient_user_id=recipient,
                notification_type=PublishingNotificationType.INBOX_SLA_WARNING.value,
                severity="WARNING",
                title=f"SLA At Risk: {conv.platform.upper()} thread",
                message=(
                    f"Conversation '{conv.subject_title or conv.external_conversation_id}' "
                    f"is approaching SLA deadline ({due.isoformat()})."
                ),
                dedup_key=f"inbox_sla_warn:{conv.id}",
                metadata={"conversation_id": str(conv.id), "platform": conv.platform},
            )

    await db.flush()
    return {"evaluated": len(convs), "warnings_emitted": warnings, "breaches_recorded": breaches}
