"""
Enterprise Customer Support, Internal/External Comment Separation,
Attachment Governance & Business-Hour SLA Analytics Service for Prompt 38.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, build_pagination_meta, resolve_sort_expressions
from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.identity.models import User
from app.modules.platform_ops.models import (
    PlatformOpsAuditLog,
    PlatformSlaPolicy,
    PlatformSupportAttachment,
    PlatformSupportComment,
    PlatformSupportTicket,
    SupportTicketStatus,
)
from app.modules.tenancy import services as tenancy_service

_TICKET_SORT_MAP = {
    "created_at": PlatformSupportTicket.created_at,
    "updated_at": PlatformSupportTicket.updated_at,
    "priority": PlatformSupportTicket.priority,
    "status": PlatformSupportTicket.status,
}


def compute_business_elapsed_minutes(
    start_utc: datetime,
    end_utc: datetime,
    *,
    business_hours_only: bool,
    start_hour: int,
    end_hour: int,
    tz_name: str,
    holidays: list[str],
) -> float | None:
    """Computes elapsed SLA minutes cleanly; returns None when timestamps or TZ are invalid."""
    if end_utc < start_utc:
        return None
    if not business_hours_only:
        return round((end_utc - start_utc).total_seconds() / 60.0, 2)
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        return None

    holiday_set = set(holidays)
    cur = start_utc.astimezone(tz)
    end_local = end_utc.astimezone(tz)
    total_minutes = 0.0

    day_cursor = cur.date()
    end_date = end_local.date()
    while day_cursor <= end_date:
        if day_cursor.weekday() < 5 and day_cursor.isoformat() not in holiday_set:
            window_start = datetime(
                day_cursor.year, day_cursor.month, day_cursor.day, start_hour, 0, tzinfo=tz
            )
            window_end = datetime(
                day_cursor.year, day_cursor.month, day_cursor.day, end_hour, 0, tzinfo=tz
            )
            eff_start = max(cur, window_start)
            eff_end = min(end_local, window_end)
            if eff_end > eff_start:
                total_minutes += (eff_end - eff_start).total_seconds() / 60.0
        day_cursor += timedelta(days=1)
    return round(total_minutes, 2)


async def list_tenant_tickets_paginated(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    params: ListQueryParams,
    status: str | None = None,
    category: str | None = None,
    priority: str | None = None,
) -> tuple[list[PlatformSupportTicket], dict[str, Any]]:
    if not tenant_context.has_permission(Permission.SUPPORT_VIEW.value):
        raise PermissionDeniedException(Permission.SUPPORT_VIEW.value)

    stmt = select(PlatformSupportTicket).where(
        PlatformSupportTicket.organization_id == tenant_context.organization.id,
        PlatformSupportTicket.is_deleted.is_(False),
    )
    count_stmt = select(func.count(PlatformSupportTicket.id)).where(
        PlatformSupportTicket.organization_id == tenant_context.organization.id,
        PlatformSupportTicket.is_deleted.is_(False),
    )
    if status:
        stmt = stmt.where(PlatformSupportTicket.status == status.upper())
        count_stmt = count_stmt.where(PlatformSupportTicket.status == status.upper())
    if category:
        stmt = stmt.where(PlatformSupportTicket.category == category.upper())
        count_stmt = count_stmt.where(PlatformSupportTicket.category == category.upper())
    if priority:
        stmt = stmt.where(PlatformSupportTicket.priority == priority.upper())
        count_stmt = count_stmt.where(PlatformSupportTicket.priority == priority.upper())
    if params.search:
        pat = f"%{params.search.strip()}%"
        cond = PlatformSupportTicket.subject.ilike(pat) | PlatformSupportTicket.ticket_number.ilike(
            pat
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int((await db.execute(count_stmt)).scalar() or 0)
    sort_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=params.sort_by,
        sort_order=params.sort_order,
        allowed_columns=_TICKET_SORT_MAP,
        default_sort=("created_at", "desc"),
    )
    rows = list(
        (await db.execute(stmt.order_by(*sort_exprs).offset(params.offset).limit(params.page_size)))
        .scalars()
        .all()
    )
    meta = build_pagination_meta(
        page=params.page,
        page_size=params.page_size,
        total_items=total,
        sort_by=primary_sort,
        sort_order=primary_dir,
    )
    return rows, meta.model_dump()


async def get_ticket_detail(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    include_internal: bool,
) -> dict[str, Any]:
    await db.execute(
        text("SELECT set_config('app.current_organization_id', :org_id, true);"),
        {"org_id": str(organization_id)},
    )
    ticket = (
        await db.execute(
            select(PlatformSupportTicket).where(
                PlatformSupportTicket.id == ticket_id,
                PlatformSupportTicket.organization_id == organization_id,
                PlatformSupportTicket.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise ResourceNotFoundException("PlatformSupportTicket", str(ticket_id))

    comm_stmt = select(PlatformSupportComment).where(
        PlatformSupportComment.ticket_id == ticket.id,
        PlatformSupportComment.organization_id == organization_id,
    )
    att_stmt = select(PlatformSupportAttachment).where(
        PlatformSupportAttachment.ticket_id == ticket.id,
        PlatformSupportAttachment.organization_id == organization_id,
    )
    if not include_internal:
        comm_stmt = comm_stmt.where(PlatformSupportComment.is_internal.is_(False))
        att_stmt = att_stmt.where(PlatformSupportAttachment.is_internal.is_(False))

    comments = list(
        (await db.execute(comm_stmt.order_by(PlatformSupportComment.created_at.asc())))
        .scalars()
        .all()
    )
    attachments = list(
        (await db.execute(att_stmt.order_by(PlatformSupportAttachment.created_at.asc())))
        .scalars()
        .all()
    )
    return {"ticket": ticket, "comments": comments, "attachments": attachments}


async def add_ticket_comment(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    author: User,
    author_role: str,
    body: str,
    is_internal: bool,
    is_admin_actor: bool,
) -> PlatformSupportComment:
    if is_internal and not is_admin_actor:
        raise PermissionDeniedException("support:internal_notes")
    await db.execute(
        text("SELECT set_config('app.current_organization_id', :org_id, true);"),
        {"org_id": str(organization_id)},
    )
    ticket = (
        await db.execute(
            select(PlatformSupportTicket).where(
                PlatformSupportTicket.id == ticket_id,
                PlatformSupportTicket.organization_id == organization_id,
                PlatformSupportTicket.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise ResourceNotFoundException("PlatformSupportTicket", str(ticket_id))

    now = datetime.now(timezone.utc)
    if is_admin_actor and not is_internal and ticket.first_responded_at is None:
        ticket.first_responded_at = now
        if ticket.status == SupportTicketStatus.OPEN.value:
            ticket.status = SupportTicketStatus.IN_PROGRESS.value
    elif not is_admin_actor and ticket.status in (
        SupportTicketStatus.RESOLVED.value,
        SupportTicketStatus.WAITING_CUSTOMER.value,
    ):
        if ticket.status == SupportTicketStatus.RESOLVED.value:
            ticket.reopened_count += 1
        ticket.status = SupportTicketStatus.OPEN.value

    comment = PlatformSupportComment(
        id=uuid.uuid4(),
        organization_id=organization_id,
        ticket_id=ticket.id,
        author_user_id=author.id,
        author_role=author_role,
        is_internal=is_internal,
        body=body.strip(),
    )
    db.add(comment)
    await db.flush()
    return comment


async def add_ticket_attachment(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    uploader: User,
    dto_data: dict[str, Any],
    is_admin_actor: bool,
) -> PlatformSupportAttachment:
    if dto_data.get("is_internal") and not is_admin_actor:
        raise PermissionDeniedException("support:internal_notes")
    await db.execute(
        text("SELECT set_config('app.current_organization_id', :org_id, true);"),
        {"org_id": str(organization_id)},
    )
    ticket = (
        await db.execute(
            select(PlatformSupportTicket).where(
                PlatformSupportTicket.id == ticket_id,
                PlatformSupportTicket.organization_id == organization_id,
                PlatformSupportTicket.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise ResourceNotFoundException("PlatformSupportTicket", str(ticket_id))

    att = PlatformSupportAttachment(
        id=uuid.uuid4(),
        organization_id=organization_id,
        ticket_id=ticket.id,
        uploaded_by_user_id=uploader.id,
        filename=dto_data["filename"].strip(),
        content_type=dto_data["content_type"].strip(),
        file_size_bytes=dto_data["file_size_bytes"],
        sha256_digest=dto_data["sha256_digest"].strip(),
        s3_key=dto_data["s3_key"].strip(),
        scan_status="SCAN_SKIPPED_UNCONFIGURED",
        is_internal=bool(dto_data.get("is_internal", False)),
    )
    db.add(att)
    await db.flush()
    return att


async def upsert_sla_policy(
    db: AsyncSession, *, dto_data: dict[str, Any], actor: User
) -> PlatformSlaPolicy:
    if dto_data["business_end_hour"] <= dto_data["business_start_hour"]:
        raise ValidationException("business_end_hour must be greater than business_start_hour.")
    try:
        ZoneInfo(dto_data["timezone"])
    except Exception as exc:
        raise ValidationException(f"Invalid IANA timezone: {dto_data['timezone']}") from exc

    policy = (
        await db.execute(
            select(PlatformSlaPolicy).where(PlatformSlaPolicy.policy_key == dto_data["policy_key"])
        )
    ).scalar_one_or_none()
    if policy is None:
        policy = PlatformSlaPolicy(
            id=uuid.uuid4(),
            policy_key=dto_data["policy_key"],
            name=dto_data["name"],
            priority=dto_data["priority"],
            first_response_minutes=dto_data["first_response_minutes"],
            resolution_minutes=dto_data["resolution_minutes"],
            business_hours_only=dto_data["business_hours_only"],
            business_start_hour=dto_data["business_start_hour"],
            business_end_hour=dto_data["business_end_hour"],
            timezone=dto_data["timezone"],
            holidays_json=dto_data["holidays_json"],
            is_active=dto_data["is_active"],
            updated_by_user_id=actor.id,
        )
        db.add(policy)
    else:
        for k in (
            "name",
            "priority",
            "first_response_minutes",
            "resolution_minutes",
            "business_hours_only",
            "business_start_hour",
            "business_end_hour",
            "timezone",
            "holidays_json",
            "is_active",
        ):
            setattr(policy, k, dto_data[k])
        policy.updated_by_user_id = actor.id

    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key="DEV",
            actor_user_id=actor.id,
            actor_role=getattr(actor, "platform_role", None) or "SUPPORT_ADMIN",
            action="platform.sla_policy.upserted",
            resource_type="PlatformSlaPolicy",
            resource_id=policy.policy_key,
            details_json={"priority": policy.priority},
        )
    )
    await db.flush()
    return policy


async def list_sla_policies(db: AsyncSession) -> list[PlatformSlaPolicy]:
    return list(
        (await db.execute(select(PlatformSlaPolicy).order_by(PlatformSlaPolicy.priority.asc())))
        .scalars()
        .all()
    )


async def get_sla_analytics(db: AsyncSession) -> dict[str, Any]:
    """Computes support & SLA metrics honestly; marks missing-timestamp SLAs as UNKNOWN."""
    policies = {p.priority: p for p in await list_sla_policies(db) if p.is_active}
    orgs = await tenancy_service.list_all_organizations(db)
    tickets: list[PlatformSupportTicket] = []
    for org in orgs:
        await db.execute(
            text("SELECT set_config('app.current_organization_id', :org_id, true);"),
            {"org_id": str(org.id)},
        )
        rows = list(
            (
                await db.execute(
                    select(PlatformSupportTicket).where(
                        PlatformSupportTicket.organization_id == org.id,
                        PlatformSupportTicket.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        tickets.extend(rows)

    now = datetime.now(timezone.utc)
    by_category: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    by_org: dict[str, int] = {}
    agent_workload: dict[str, int] = {}
    first_resp_samples: list[float] = []
    resolution_samples: list[float] = []
    overdue_count = 0
    escalated_count = 0
    reopened_tickets = 0
    ratings: list[int] = []
    sla_unknown_count = 0

    for t in tickets:
        by_category[t.category] = by_category.get(t.category, 0) + 1
        by_priority[t.priority] = by_priority.get(t.priority, 0) + 1
        by_org[str(t.organization_id)] = by_org.get(str(t.organization_id), 0) + 1
        if t.assigned_admin_user_id:
            aid = str(t.assigned_admin_user_id)
            agent_workload[aid] = agent_workload.get(aid, 0) + 1
        if t.status == SupportTicketStatus.ESCALATED.value:
            escalated_count += 1
        if getattr(t, "reopened_count", 0) > 0:
            reopened_tickets += 1
        if getattr(t, "satisfaction_rating", None) is not None:
            ratings.append(int(t.satisfaction_rating))

        policy = policies.get(t.priority)
        if policy is None:
            sla_unknown_count += 1
            continue

        if t.first_responded_at is not None:
            elapsed = compute_business_elapsed_minutes(
                t.created_at,
                t.first_responded_at,
                business_hours_only=policy.business_hours_only,
                start_hour=policy.business_start_hour,
                end_hour=policy.business_end_hour,
                tz_name=policy.timezone,
                holidays=policy.holidays_json,
            )
            if elapsed is not None:
                first_resp_samples.append(elapsed)
        elif t.status not in (
            SupportTicketStatus.RESOLVED.value,
            SupportTicketStatus.CLOSED.value,
        ):
            elapsed_open = compute_business_elapsed_minutes(
                t.created_at,
                now,
                business_hours_only=policy.business_hours_only,
                start_hour=policy.business_start_hour,
                end_hour=policy.business_end_hour,
                tz_name=policy.timezone,
                holidays=policy.holidays_json,
            )
            if elapsed_open is None:
                sla_unknown_count += 1
            elif elapsed_open > policy.first_response_minutes:
                overdue_count += 1

        if t.resolved_at is not None:
            res_elapsed = compute_business_elapsed_minutes(
                t.created_at,
                t.resolved_at,
                business_hours_only=policy.business_hours_only,
                start_hour=policy.business_start_hour,
                end_hour=policy.business_end_hour,
                tz_name=policy.timezone,
                holidays=policy.holidays_json,
            )
            if res_elapsed is not None:
                resolution_samples.append(res_elapsed)

    total = len(tickets)
    return {
        "total_tickets": total,
        "overdue_tickets": overdue_count,
        "sla_unknown_or_unmeasured": sla_unknown_count,
        "avg_first_response_minutes": round(sum(first_resp_samples) / len(first_resp_samples), 2)
        if first_resp_samples
        else None,
        "avg_resolution_minutes": round(sum(resolution_samples) / len(resolution_samples), 2)
        if resolution_samples
        else None,
        "escalation_rate_pct": round((escalated_count / total) * 100, 2) if total else 0.0,
        "reopened_tickets": reopened_tickets,
        "avg_satisfaction_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "by_category": by_category,
        "by_priority": by_priority,
        "by_organization": by_org,
        "agent_workload": agent_workload,
    }
