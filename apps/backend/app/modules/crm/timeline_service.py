"""Task/Activity Management & Unified Customer Timeline Service (Prompt 35 §8 & §9)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import (
    ListQueryParams,
    PaginationMeta,
    build_pagination_meta,
    resolve_sort_expressions,
)
from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext
from app.modules.business.services import authorize_business_access
from app.modules.campaigns.models import Campaign
from app.modules.crm.models import (
    CrmActivity,
    CrmActivityStatus,
    CrmAuditLog,
    CrmCommunicationLog,
    CrmContact,
    CrmLead,
    CrmLifecycleHistory,
    CrmOpportunity,
    CrmOpportunityStageHistory,
)
from app.modules.crm.schemas import (
    CrmActivityCreateDTO,
    CrmActivityDTO,
    CrmActivityUpdateDTO,
    CrmTimelineItemDTO,
)
from app.modules.crm.service import emit_crm_event, record_crm_audit
from app.modules.inbox.models import InboxItem
from app.modules.integrations.whatsapp.models import WhatsAppConversation, WhatsAppMessage
from app.modules.publishing.notifications import emit_publishing_notification


async def create_activity(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmActivityCreateDTO
) -> CrmActivity:
    if not ctx.has_permission(Permission.CRM_ACTIVITIES_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_ACTIVITIES_MANAGE.value)
    if dto.business_id:
        await authorize_business_access(
            db, ctx, dto.business_id, Permission.CRM_ACTIVITIES_MANAGE.value, dto.location_id
        )

    # Google Calendar connector is not installed; record honest capability status rather than faking sync
    calendar_status = "CONNECTOR_UNAVAILABLE" if dto.sync_google_calendar else "NOT_CONNECTED"

    act = CrmActivity(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        contact_id=dto.contact_id,
        company_id=dto.company_id,
        lead_id=dto.lead_id,
        opportunity_id=dto.opportunity_id,
        assigned_user_id=dto.assigned_user_id or ctx.user.id,
        created_by_user_id=ctx.user.id,
        activity_type=dto.activity_type,
        custom_type_label=dto.custom_type_label,
        title=dto.title.strip(),
        description=dto.description,
        priority=dto.priority,
        due_at=dto.due_at,
        reminder_at=dto.reminder_at,
        external_calendar_status=calendar_status,
    )
    db.add(act)

    now = datetime.now(timezone.utc)
    if dto.contact_id:
        ct = await db.get(CrmContact, dto.contact_id)
        if ct and ct.organization_id == ctx.organization.id:
            ct.last_interaction_at = now
    if dto.lead_id:
        ld = await db.get(CrmLead, dto.lead_id)
        if ld and ld.organization_id == ctx.organization.id:
            ld.last_activity_at = now
            if ld.first_response_at is None and dto.activity_type in {
                "CALL",
                "EMAIL",
                "WHATSAPP",
                "MEETING",
                "FOLLOW_UP",
            }:
                ld.first_response_at = now

    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:activity_created",
        resource_type="crm_activity",
        resource_id=str(act.id),
        details={"activity_type": act.activity_type},
    )
    await db.commit()
    await db.refresh(act)
    return act


async def list_activities(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    assigned_user_id: uuid.UUID | None = None,
    status: str | None = None,
    activity_type: str | None = None,
    contact_id: uuid.UUID | None = None,
    lead_id: uuid.UUID | None = None,
    opportunity_id: uuid.UUID | None = None,
    overdue_only: bool = False,
) -> tuple[list[CrmActivityDTO], PaginationMeta]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmActivity).where(
        CrmActivity.organization_id == ctx.organization.id,
        CrmActivity.is_deleted.is_(False),
    )
    if assigned_user_id:
        stmt = stmt.where(CrmActivity.assigned_user_id == assigned_user_id)
    if status:
        stmt = stmt.where(CrmActivity.status == status.upper())
    if activity_type:
        stmt = stmt.where(CrmActivity.activity_type == activity_type.upper())
    if contact_id:
        stmt = stmt.where(CrmActivity.contact_id == contact_id)
    if lead_id:
        stmt = stmt.where(CrmActivity.lead_id == lead_id)
    if opportunity_id:
        stmt = stmt.where(CrmActivity.opportunity_id == opportunity_id)
    if overdue_only:
        now = datetime.now(timezone.utc)
        stmt = stmt.where(
            CrmActivity.status.in_(
                [CrmActivityStatus.OPEN.value, CrmActivityStatus.IN_PROGRESS.value]
            ),
            CrmActivity.due_at.is_not(None),
            CrmActivity.due_at < now,
        )
    if query.search:
        pat = f"%{query.search.strip()}%"
        stmt = stmt.where(or_(CrmActivity.title.ilike(pat), CrmActivity.description.ilike(pat)))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        allowed_columns={
            "created_at": CrmActivity.created_at,
            "due_at": CrmActivity.due_at,
            "priority": CrmActivity.priority,
            "status": CrmActivity.status,
        },
        default_sort=("created_at", "desc"),
    )
    rows = list(
        (await db.execute(stmt.order_by(*order_exprs).offset(query.offset).limit(query.page_size)))
        .scalars()
        .all()
    )
    meta = build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=primary_sort,
        sort_order=primary_dir,
    )
    return [CrmActivityDTO.model_validate(r) for r in rows], meta


async def update_activity(
    db: AsyncSession, *, ctx: TenantContext, activity_id: uuid.UUID, dto: CrmActivityUpdateDTO
) -> CrmActivity:
    if not ctx.has_permission(Permission.CRM_ACTIVITIES_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_ACTIVITIES_MANAGE.value)
    act = await db.get(CrmActivity, activity_id)
    if act is None or act.organization_id != ctx.organization.id or act.is_deleted:
        raise ResourceNotFoundException("CrmActivity", str(activity_id))
    data = dto.model_dump(exclude_unset=True)
    if data.get("status") == CrmActivityStatus.COMPLETED.value and act.completed_at is None:
        act.completed_at = datetime.now(timezone.utc)
    for k, v in data.items():
        setattr(act, k, v)
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:activity_updated",
        resource_type="crm_activity",
        resource_id=str(act.id),
    )
    await db.commit()
    await db.refresh(act)
    return act


async def notify_overdue_activities_for_org(db: AsyncSession, *, organization_id: uuid.UUID) -> int:
    """Dispatches deduplicated in-app notifications for overdue CRM activities & emits automation event."""
    now = datetime.now(timezone.utc)
    rows = list(
        (
            await db.execute(
                select(CrmActivity)
                .where(
                    CrmActivity.organization_id == organization_id,
                    CrmActivity.is_deleted.is_(False),
                    CrmActivity.status.in_(
                        [CrmActivityStatus.OPEN.value, CrmActivityStatus.IN_PROGRESS.value]
                    ),
                    CrmActivity.due_at.is_not(None),
                    CrmActivity.due_at < now,
                    CrmActivity.overdue_notified_at.is_(None),
                )
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    notified = 0
    for act in rows:
        await emit_publishing_notification(
            db,
            organization_id=organization_id,
            business_id=act.business_id,
            recipient_user_id=act.assigned_user_id,
            notification_type="CRM_ACTIVITY_OVERDUE",
            severity="WARNING",
            title=f"Overdue CRM {act.activity_type}: {act.title}",
            message=f"Activity '{act.title}' was due at {act.due_at.isoformat() if act.due_at else 'N/A'}.",
            dedup_key=f"crm-overdue:{act.id}",
        )
        act.overdue_notified_at = now
        emit_crm_event(
            db,
            organization_id=organization_id,
            business_id=act.business_id,
            event_type="crm.followup_overdue",
            facts={
                "activity_id": str(act.id),
                "contact_id": str(act.contact_id) if act.contact_id else None,
                "lead_id": str(act.lead_id) if act.lead_id else None,
            },
        )
        notified += 1
    await db.flush()
    return notified


async def get_customer_timeline(
    db: AsyncSession, *, ctx: TenantContext, contact_id: uuid.UUID, limit: int = 100
) -> list[CrmTimelineItemDTO]:
    """Consolidates CRM, Inbox, WhatsApp, Campaign, Opportunity & Lifecycle events without duplicating data."""
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    contact = await db.get(CrmContact, contact_id)
    if contact is None or contact.organization_id != ctx.organization.id or contact.is_deleted:
        raise ResourceNotFoundException("CrmContact", str(contact_id))

    items: list[CrmTimelineItemDTO] = [
        CrmTimelineItemDTO(
            id=f"contact-created-{contact.id}",
            source="CRM",
            event_type="CONTACT_CREATED",
            title=f"Contact Created ({contact.contact_source})",
            summary=f"Lifecycle stage initialized at {contact.lifecycle_stage_key}",
            occurred_at=contact.created_at,
        )
    ]

    # 1. CRM Activities
    acts = list(
        (
            await db.execute(
                select(CrmActivity)
                .where(
                    CrmActivity.organization_id == ctx.organization.id,
                    CrmActivity.contact_id == contact.id,
                    CrmActivity.is_deleted.is_(False),
                )
                .order_by(desc(CrmActivity.created_at))
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    for a in acts:
        items.append(
            CrmTimelineItemDTO(
                id=f"act-{a.id}",
                source="CRM_ACTIVITY",
                event_type=a.activity_type,
                title=a.title,
                summary=a.description or f"Status: {a.status} | Priority: {a.priority}",
                occurred_at=a.completed_at or a.created_at,
                actor_user_id=a.assigned_user_id or a.created_by_user_id,
                metadata={"status": a.status, "priority": a.priority},
            )
        )

    # 2. Lifecycle transitions
    lifes = list(
        (
            await db.execute(
                select(CrmLifecycleHistory)
                .where(
                    CrmLifecycleHistory.organization_id == ctx.organization.id,
                    CrmLifecycleHistory.contact_id == contact.id,
                )
                .order_by(desc(CrmLifecycleHistory.occurred_at))
                .limit(30)
            )
        )
        .scalars()
        .all()
    )
    for lf in lifes:
        items.append(
            CrmTimelineItemDTO(
                id=f"life-{lf.id}",
                source="CRM_LIFECYCLE",
                event_type="LIFECYCLE_TRANSITION",
                title=f"Stage: {lf.from_stage_key or 'NEW'} -> {lf.to_stage_key}",
                summary=lf.reason or f"Triggered by {lf.trigger_source}",
                occurred_at=lf.occurred_at,
                actor_user_id=lf.actor_user_id,
            )
        )

    # 3. Leads & Campaign Attribution
    leads = list(
        (
            await db.execute(
                select(CrmLead)
                .where(
                    CrmLead.organization_id == ctx.organization.id,
                    CrmLead.contact_id == contact.id,
                    CrmLead.is_deleted.is_(False),
                )
                .order_by(desc(CrmLead.created_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    for ld in leads:
        items.append(
            CrmTimelineItemDTO(
                id=f"lead-{ld.id}",
                source="CRM_LEAD",
                event_type="LEAD_CAPTURED",
                title=f"Lead Captured ({ld.source_key})",
                summary=f"Status: {ld.status} | Score: {ld.lead_score}",
                occurred_at=ld.created_at,
                metadata={"lead_id": str(ld.id), "platform": ld.platform},
            )
        )
        if ld.campaign_id:
            camp = await db.get(Campaign, ld.campaign_id)
            if camp:
                items.append(
                    CrmTimelineItemDTO(
                        id=f"camp-{camp.id}-{ld.id}",
                        source="CAMPAIGNS",
                        event_type="CAMPAIGN_PARTICIPATION",
                        title=f"Attributed to Campaign: {camp.name}",
                        summary=f"Objective: {camp.objective} ({camp.status})",
                        occurred_at=ld.created_at,
                        metadata={"campaign_id": str(camp.id)},
                    )
                )

    # 4. Opportunities & Stage History
    opps = list(
        (
            await db.execute(
                select(CrmOpportunity)
                .where(
                    CrmOpportunity.organization_id == ctx.organization.id,
                    CrmOpportunity.contact_id == contact.id,
                    CrmOpportunity.is_deleted.is_(False),
                )
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    opp_ids = [o.id for o in opps]
    if opp_ids:
        hist = list(
            (
                await db.execute(
                    select(CrmOpportunityStageHistory)
                    .where(
                        CrmOpportunityStageHistory.organization_id == ctx.organization.id,
                        CrmOpportunityStageHistory.opportunity_id.in_(opp_ids),
                    )
                    .order_by(desc(CrmOpportunityStageHistory.occurred_at))
                    .limit(40)
                )
            )
            .scalars()
            .all()
        )
        opp_map = {o.id: o for o in opps}
        for h in hist:
            opp = opp_map.get(h.opportunity_id)
            items.append(
                CrmTimelineItemDTO(
                    id=f"opp-hist-{h.id}",
                    source="CRM_PIPELINE",
                    event_type="OPPORTUNITY_CHANGE",
                    title=f"Opportunity '{opp.title if opp else h.opportunity_id}': {h.to_status}",
                    summary=h.reason,
                    occurred_at=h.occurred_at,
                    actor_user_id=h.actor_user_id,
                    metadata={
                        "opportunity_id": str(h.opportunity_id),
                        "amount_cents": h.to_amount_cents,
                    },
                )
            )

    # 5. CRM Communication Logs (Email / WhatsApp 1:1)
    comms = list(
        (
            await db.execute(
                select(CrmCommunicationLog)
                .where(
                    CrmCommunicationLog.organization_id == ctx.organization.id,
                    CrmCommunicationLog.contact_id == contact.id,
                )
                .order_by(desc(CrmCommunicationLog.occurred_at))
                .limit(40)
            )
        )
        .scalars()
        .all()
    )
    for cm in comms:
        items.append(
            CrmTimelineItemDTO(
                id=f"comm-{cm.id}",
                source=f"CRM_{cm.channel}",
                event_type=f"{cm.channel}_{cm.direction}",
                title=cm.subject or f"{cm.channel} ({cm.status})",
                summary=cm.body_preview,
                occurred_at=cm.occurred_at,
                actor_user_id=cm.sent_by_user_id,
                metadata={"status": cm.status},
            )
        )

    # 6. Read-through Unified Social Inbox items (no duplication)
    if contact.inbox_contact_id:
        inbox_items = list(
            (
                await db.execute(
                    select(InboxItem)
                    .where(
                        InboxItem.organization_id == ctx.organization.id,
                        InboxItem.contact_id == contact.inbox_contact_id,
                    )
                    .order_by(desc(InboxItem.occurred_at))
                    .limit(30)
                )
            )
            .scalars()
            .all()
        )
        for it in inbox_items:
            items.append(
                CrmTimelineItemDTO(
                    id=f"inbox-{it.id}",
                    source=f"INBOX_{it.platform.upper()}",
                    event_type=it.item_type,
                    title=f"{it.platform.title()} {it.item_type.replace('_', ' ').title()} ({it.direction})",
                    summary=it.body_text[:280],
                    occurred_at=it.occurred_at,
                    metadata={
                        "conversation_id": str(it.conversation_id),
                        "delivery_status": it.delivery_status,
                    },
                )
            )

    # 7. Read-through WhatsApp Messages (if consent & linked WhatsAppContact exist)
    if contact.whatsapp_contact_id and not contact.do_not_contact:
        wa_convs = list(
            (
                await db.execute(
                    select(WhatsAppConversation.id).where(
                        WhatsAppConversation.organization_id == ctx.organization.id,
                        WhatsAppConversation.contact_db_id == contact.whatsapp_contact_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        if wa_convs:
            wa_msgs = list(
                (
                    await db.execute(
                        select(WhatsAppMessage)
                        .where(
                            WhatsAppMessage.organization_id == ctx.organization.id,
                            WhatsAppMessage.conversation_db_id.in_(wa_convs),
                        )
                        .order_by(desc(WhatsAppMessage.created_at))
                        .limit(30)
                    )
                )
                .scalars()
                .all()
            )
            for wm in wa_msgs:
                items.append(
                    CrmTimelineItemDTO(
                        id=f"wa-{wm.id}",
                        source="WHATSAPP",
                        event_type=f"WHATSAPP_{wm.direction}",
                        title=f"WhatsApp {wm.message_type} ({wm.delivery_status})",
                        summary=(wm.text_body or wm.template_name or "")[:280],
                        occurred_at=wm.sent_at or wm.delivered_at or wm.created_at,
                    )
                )

    # 8. CRM Contact Audit updates
    audits = list(
        (
            await db.execute(
                select(CrmAuditLog)
                .where(
                    CrmAuditLog.organization_id == ctx.organization.id,
                    CrmAuditLog.resource_type == "crm_contact",
                    CrmAuditLog.resource_id == str(contact.id),
                )
                .order_by(desc(CrmAuditLog.created_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    for au in audits:
        items.append(
            CrmTimelineItemDTO(
                id=f"audit-{au.id}",
                source="CRM_AUDIT",
                event_type=au.action,
                title=au.action.replace("crm:", "").replace("_", " ").title(),
                summary=str(au.details_json) if au.details_json else None,
                occurred_at=au.created_at,
                actor_user_id=au.actor_user_id,
            )
        )

    items.sort(key=lambda item: item.occurred_at, reverse=True)
    return items[:limit]
