"""
FastAPI Router for Unified Social Inbox & Customer Engagement Management (/api/v1/inbox).
Exposes multi-channel triage, search, capability matrix, outbound replies (with Idempotency-Key),
moderation, assignments, private internal notes/@mentions, contacts, labels, saved views/replies,
AI reply drafting, SLA policies, reputation analytics, and audit exports.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.inbox import ai_assistant, service
from app.modules.inbox.schemas import (
    InboxAiAssistRequestDTO,
    InboxAiDraftDTO,
    InboxAuditLogDTO,
    InboxCapabilityMatrixItemDTO,
    InboxContactLinkRequestDTO,
    InboxContactSummaryDTO,
    InboxContactUpdateDTO,
    InboxConversationAssignDTO,
    InboxConversationDetailDTO,
    InboxConversationListResponseDTO,
    InboxConversationStatusUpdateDTO,
    InboxInternalNoteCreateDTO,
    InboxInternalNoteDTO,
    InboxInternalNoteUpdateDTO,
    InboxLabelCreateDTO,
    InboxLabelDTO,
    InboxReplyRequestDTO,
    InboxReputationAnalyticsDTO,
    InboxSavedReplyCreateDTO,
    InboxSavedReplyDTO,
    InboxSavedReplyUpdateDTO,
    InboxSavedViewCreateDTO,
    InboxSavedViewDTO,
    InboxSlaPolicyCreateDTO,
    InboxSlaPolicyDTO,
    InboxSyncSummaryDTO,
    InboxSyncTriggerRequestDTO,
)

router = APIRouter(prefix="/inbox", tags=["Unified Social Inbox & Engagement"])


# ── Capabilities & Sync ───────────────────────────────────────────────────────


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[InboxCapabilityMatrixItemDTO]],
    summary="List Platform Interaction Capabilities & Connected Account Scopes",
)
async def list_capabilities_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InboxCapabilityMatrixItemDTO]]:
    rows = await service.list_inbox_capabilities(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows)})


@router.post(
    "/sync",
    response_model=StandardResponseEnvelope[InboxSyncSummaryDTO],
    summary="Synchronize & Normalize Connected Channel Interactions into Unified Inbox",
)
async def sync_inbox_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: InboxSyncTriggerRequestDTO | None = None,
) -> StandardResponseEnvelope[InboxSyncSummaryDTO]:
    res = await service.sync_inbox_from_channels(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


# ── Conversations Queue, Search & Thread Workspace ────────────────────────────


@router.get(
    "/conversations",
    response_model=StandardResponseEnvelope[InboxConversationListResponseDTO],
    summary="List & Search Unified Inbox Conversations",
)
async def list_conversations_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    platform: str | None = Query(default=None),
    interaction_type: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    sentiment: str | None = Query(default=None),
    intent: str | None = Query(default=None),
    lead_status: str | None = Query(default=None),
    sla_status: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    assigned_user_id: uuid.UUID | None = Query(default=None),
    assigned_team_id: uuid.UUID | None = Query(default=None),
    unassigned_only: bool = Query(default=False),
    mine_only: bool = Query(default=False),
    team_queue: bool = Query(default=False),
    potential_leads_only: bool = Query(default=False),
    unread_only: bool = Query(default=False),
    pinned_only: bool = Query(default=False),
    external_account_id: str | None = Query(default=None),
    star_rating: int | None = Query(default=None, ge=1, le=5),
    label_id: uuid.UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[InboxConversationListResponseDTO]:
    res = await service.list_conversations(
        db,
        tenant_context=tenant_context,
        platform=platform,
        interaction_type=interaction_type,
        status_filter=status_filter,
        priority=priority,
        sentiment=sentiment,
        intent=intent,
        lead_status=lead_status,
        sla_status=sla_status,
        business_id=business_id,
        location_id=location_id,
        assigned_user_id=assigned_user_id,
        assigned_team_id=assigned_team_id,
        unassigned_only=unassigned_only,
        mine_only=mine_only,
        team_queue=team_queue,
        potential_leads_only=potential_leads_only,
        unread_only=unread_only,
        pinned_only=pinned_only,
        external_account_id=external_account_id,
        star_rating=star_rating,
        label_id=label_id,
        q=q,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/conversations/{conversation_id}",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Get Full Unified Conversation Thread, Notes & AI Drafts",
)
async def get_conversation_detail_endpoint(
    conversation_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    mark_read: bool = Query(default=False),
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.get_conversation_detail(
        db, conversation_id=conversation_id, tenant_context=tenant_context, mark_read=mark_read
    )
    return StandardResponseEnvelope(data=detail)


@router.post(
    "/conversations/{conversation_id}/reply",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Send Capability-Guarded Outbound Reply (with Idempotency-Key)",
)
async def reply_conversation_endpoint(
    conversation_id: uuid.UUID,
    dto: InboxReplyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.reply_to_conversation(
        db,
        conversation_id=conversation_id,
        dto=dto,
        tenant_context=tenant_context,
        idempotency_key=idempotency_key,
    )
    return StandardResponseEnvelope(data=detail)


@router.post(
    "/conversations/{conversation_id}/items/{item_id}/moderate",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Execute Platform Moderation Action (Hide/Delete Comment, Delete Reply, Manual X Engage)",
)
async def moderate_item_endpoint(
    conversation_id: uuid.UUID,
    item_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    action: str = Query(
        ...,
        description="hide | unhide | delete_comment | delete_review_reply | like | unlike | repost | unrepost | delete_customer_review",
    ),
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.moderate_conversation_item(
        db,
        conversation_id=conversation_id,
        item_id=item_id,
        action=action,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=detail)


@router.post(
    "/conversations/{conversation_id}/assign",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Assign or Transfer Conversation to User or Team",
)
async def assign_conversation_endpoint(
    conversation_id: uuid.UUID,
    dto: InboxConversationAssignDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.assign_conversation(
        db, conversation_id=conversation_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=detail)


@router.patch(
    "/conversations/{conversation_id}",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Update Conversation Status, Priority, Sentiment, Intent, or Lead State",
)
async def update_conversation_endpoint(
    conversation_id: uuid.UUID,
    dto: InboxConversationStatusUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.update_conversation_status_or_triage(
        db, conversation_id=conversation_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=detail)


# ── Internal Team Notes & @Mentions (Strictly Internal) ───────────────────────


@router.post(
    "/conversations/{conversation_id}/notes",
    response_model=StandardResponseEnvelope[InboxInternalNoteDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Add Strictly Private Internal Note with Optional @Mentions",
)
async def create_internal_note_endpoint(
    conversation_id: uuid.UUID,
    dto: InboxInternalNoteCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxInternalNoteDTO]:
    note = await service.create_internal_note(
        db, conversation_id=conversation_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=note)


@router.patch(
    "/conversations/{conversation_id}/notes/{note_id}",
    response_model=StandardResponseEnvelope[InboxInternalNoteDTO],
    summary="Edit Internal Note",
)
async def update_internal_note_endpoint(
    conversation_id: uuid.UUID,
    note_id: uuid.UUID,
    dto: InboxInternalNoteUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxInternalNoteDTO]:
    note = await service.update_internal_note(
        db,
        conversation_id=conversation_id,
        note_id=note_id,
        dto=dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=note)


# ── AI Creative Studio Assistant (Draft-Only, Zero Auto-Send) ──────────────────


@router.post(
    "/conversations/{conversation_id}/ai-assist",
    response_model=StandardResponseEnvelope[InboxAiDraftDTO],
    summary="Generate Human-Reviewable AI Reply Draft, Summary, Translation, or Lead Analysis",
)
async def ai_assist_endpoint(
    conversation_id: uuid.UUID,
    dto: InboxAiAssistRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxAiDraftDTO]:
    draft = await ai_assistant.generate_inbox_ai_assist(
        db, conversation_id=conversation_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=draft)


# ── Labels & Categorization ───────────────────────────────────────────────────


@router.get(
    "/labels",
    response_model=StandardResponseEnvelope[list[InboxLabelDTO]],
    summary="List Inbox Labels",
)
async def list_labels_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InboxLabelDTO]]:
    rows = await service.list_labels(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/labels",
    response_model=StandardResponseEnvelope[InboxLabelDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Inbox Label",
)
async def create_label_endpoint(
    dto: InboxLabelCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxLabelDTO]:
    row = await service.create_label(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=row)


@router.post(
    "/conversations/{conversation_id}/labels/{label_id}",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Attach Label to Conversation",
)
async def attach_label_endpoint(
    conversation_id: uuid.UUID,
    label_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.attach_label_to_conversation(
        db, conversation_id=conversation_id, label_id=label_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=detail)


@router.delete(
    "/conversations/{conversation_id}/labels/{label_id}",
    response_model=StandardResponseEnvelope[InboxConversationDetailDTO],
    summary="Detach Label from Conversation",
)
async def detach_label_endpoint(
    conversation_id: uuid.UUID,
    label_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxConversationDetailDTO]:
    detail = await service.detach_label_from_conversation(
        db, conversation_id=conversation_id, label_id=label_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=detail)


# ── Contacts & Conservative Identity Linking ──────────────────────────────────


@router.get(
    "/contacts",
    response_model=StandardResponseEnvelope[list[InboxContactSummaryDTO]],
    summary="List & Search Normalized Customer Contacts",
)
async def list_contacts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    platform: str | None = Query(default=None),
    lead_status: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[InboxContactSummaryDTO]]:
    rows = await service.list_contacts(
        db, tenant_context=tenant_context, platform=platform, lead_status=lead_status, q=q
    )
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows)})


@router.patch(
    "/contacts/{contact_id}",
    response_model=StandardResponseEnvelope[InboxContactSummaryDTO],
    summary="Update Contact Details, Lead Status, Lead Score, or VIP Flag",
)
async def update_contact_endpoint(
    contact_id: uuid.UUID,
    dto: InboxContactUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxContactSummaryDTO]:
    row = await service.update_contact(
        db, contact_id=contact_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/contacts/{contact_id}/link",
    response_model=StandardResponseEnvelope[InboxContactSummaryDTO],
    summary="Manually Link Verified Customer Identities Across Channels",
)
async def link_contact_endpoint(
    contact_id: uuid.UUID,
    dto: InboxContactLinkRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxContactSummaryDTO]:
    row = await service.link_contact_identity(
        db, contact_id=contact_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=row)


# ── Saved Views & Saved Replies ───────────────────────────────────────────────


@router.get(
    "/saved-views",
    response_model=StandardResponseEnvelope[list[InboxSavedViewDTO]],
    summary="List Saved Inbox Filter Views",
)
async def list_saved_views_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InboxSavedViewDTO]]:
    rows = await service.list_saved_views(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/saved-views",
    response_model=StandardResponseEnvelope[InboxSavedViewDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Saved Inbox Filter View",
)
async def create_saved_view_endpoint(
    dto: InboxSavedViewCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxSavedViewDTO]:
    row = await service.create_saved_view(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=row)


@router.get(
    "/saved-replies",
    response_model=StandardResponseEnvelope[list[InboxSavedReplyDTO]],
    summary="List Reusable Saved Reply Templates",
)
async def list_saved_replies_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InboxSavedReplyDTO]]:
    rows = await service.list_saved_replies(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/saved-replies",
    response_model=StandardResponseEnvelope[InboxSavedReplyDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Reusable Saved Reply Template",
)
async def create_saved_reply_endpoint(
    dto: InboxSavedReplyCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxSavedReplyDTO]:
    row = await service.create_saved_reply(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=row)


@router.patch(
    "/saved-replies/{reply_id}",
    response_model=StandardResponseEnvelope[InboxSavedReplyDTO],
    summary="Update Reusable Saved Reply Template",
)
async def update_saved_reply_endpoint(
    reply_id: uuid.UUID,
    dto: InboxSavedReplyUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxSavedReplyDTO]:
    row = await service.update_saved_reply(
        db, reply_id=reply_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=row)


@router.delete(
    "/saved-replies/{reply_id}",
    response_model=StandardResponseEnvelope[dict],
    summary="Delete Reusable Saved Reply Template",
)
async def delete_saved_reply_endpoint(
    reply_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict]:
    res = await service.delete_saved_reply(db, reply_id=reply_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=res)


# ── SLA Policies, Reputation Analytics & Audit Logs ───────────────────────────


@router.get(
    "/sla-policies",
    response_model=StandardResponseEnvelope[list[InboxSlaPolicyDTO]],
    summary="List Inbox SLA Policies",
)
async def list_sla_policies_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InboxSlaPolicyDTO]]:
    rows = await service.list_sla_policies(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/sla-policies",
    response_model=StandardResponseEnvelope[InboxSlaPolicyDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Business-Hours & Priority-Aware SLA Policy",
)
async def create_sla_policy_endpoint(
    dto: InboxSlaPolicyCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxSlaPolicyDTO]:
    row = await service.create_sla_policy(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=row)


@router.post(
    "/sla/scan",
    response_model=StandardResponseEnvelope[dict[str, int]],
    summary="Trigger Organization SLA Warning & Breach Escalation Scan",
)
async def trigger_sla_scan_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, int]]:
    res = await service.run_sla_scan_for_org(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=res)


@router.get(
    "/reputation/analytics",
    response_model=StandardResponseEnvelope[InboxReputationAnalyticsDTO],
    summary="Get Google Business Review & Reputation Analytics",
)
async def reputation_analytics_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[InboxReputationAnalyticsDTO]:
    res = await service.get_reputation_analytics(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/audit-logs",
    response_model=StandardResponseEnvelope[list[InboxAuditLogDTO]],
    summary="List Unified Inbox Audit Logs",
)
async def list_audit_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=100, ge=1, le=500),
) -> StandardResponseEnvelope[list[InboxAuditLogDTO]]:
    rows = await service.list_inbox_audit_logs(db, tenant_context=tenant_context, limit=limit)
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows)})


@router.get(
    "/audit-logs/export",
    summary="Export Unified Inbox Audit Logs as CSV",
)
async def export_audit_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    csv_text = await service.export_inbox_audit_csv(db, tenant_context=tenant_context)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="inbox-audit-logs.csv"'},
    )
