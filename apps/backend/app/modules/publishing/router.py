"""
FastAPI Router for Content Calendar, Multi-Platform Publishing Scheduler,
Media Staging, Queue Controls, Execution History, Notifications & Audit Trails (/api/v1/publishing).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PermissionDeniedException
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.publishing import notifications as notif_service
from app.modules.publishing import service
from app.modules.publishing.schemas import (
    CalendarQueryResponseDTO,
    ContentScheduleDTO,
    DestinationAccountDTO,
    DuplicateScheduleRequestDTO,
    ImportAiMediaRequestDTO,
    MediaPresignRequestDTO,
    MediaPresignResponseDTO,
    NotificationListResponseDTO,
    PreflightValidationResponseDTO,
    PublishingAuditLogDTO,
    PublishingHistoryResponseDTO,
    PublishingMediaAssetDTO,
    PublishingNotificationDTO,
    PublishingQueueResponseDTO,
    PublishingTargetDTO,
    RescheduleRequestDTO,
    ScheduleCreateRequestDTO,
    ScheduleUpdateRequestDTO,
    TargetValidateRequestDTO,
)

router = APIRouter(prefix="/publishing", tags=["Content Calendar & Publishing Scheduler"])


@router.get(
    "/destinations",
    response_model=StandardResponseEnvelope[list[DestinationAccountDTO]],
)
async def list_publishable_destinations(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    provider_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[DestinationAccountDTO]]:
    rows = await service.list_publishable_destinations(
        db, tenant_context=tenant_context, business_id=business_id, provider_key=provider_key
    )
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/media/presign",
    response_model=StandardResponseEnvelope[MediaPresignResponseDTO],
)
async def presign_media_upload(
    dto: MediaPresignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MediaPresignResponseDTO]:
    res = await service.presign_media_upload(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/media/{media_asset_id}/complete",
    response_model=StandardResponseEnvelope[PublishingMediaAssetDTO],
)
async def complete_media_upload(
    media_asset_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingMediaAssetDTO]:
    res = await service.complete_media_upload(
        db, tenant_context=tenant_context, media_asset_id=media_asset_id
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/media/import-ai",
    response_model=StandardResponseEnvelope[PublishingMediaAssetDTO],
)
async def import_ai_media_asset(
    dto: ImportAiMediaRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingMediaAssetDTO]:
    res = await service.import_ai_media_asset(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


@router.get(
    "/media",
    response_model=StandardResponseEnvelope[list[PublishingMediaAssetDTO]],
)
async def list_media_assets(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[PublishingMediaAssetDTO]]:
    rows = await service.list_media_assets(
        db, tenant_context=tenant_context, business_id=business_id, limit=limit
    )
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/validate",
    response_model=StandardResponseEnvelope[PreflightValidationResponseDTO],
)
async def preflight_validate_targets(
    dto: TargetValidateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PreflightValidationResponseDTO]:
    res = await service.preflight_validate_targets(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


@router.get(
    "/calendar",
    response_model=StandardResponseEnvelope[CalendarQueryResponseDTO],
)
async def get_calendar_view(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    view_mode: str = Query(default="month", pattern="^(month|week|day|agenda)$"),
    anchor_date: date | None = Query(default=None),
    timezone: str = Query(default="UTC", max_length=64),
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    provider_key: str | None = Query(default=None),
    external_account_ref_id: str | None = Query(default=None),
    content_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    assigned_user_id: uuid.UUID | None = Query(default=None),
    content_category: str | None = Query(default=None),
    campaign_label: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> StandardResponseEnvelope[CalendarQueryResponseDTO]:
    cal = await service.get_calendar_view(
        db,
        tenant_context=tenant_context,
        view_mode=view_mode,
        anchor_date=anchor_date,
        timezone_name=timezone,
        business_id=business_id,
        location_id=location_id,
        provider_key=provider_key,
        external_account_ref_id=external_account_ref_id,
        content_type=content_type,
        status_filter=status,
        assigned_user_id=assigned_user_id,
        content_category=content_category,
        campaign_label=campaign_label,
        search=search,
    )
    return StandardResponseEnvelope(data=cal)


@router.post(
    "/schedules",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def create_schedule(
    dto: ScheduleCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.create_schedule(
        db, tenant_context=tenant_context, dto=dto, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/schedules/{schedule_id}",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def get_schedule(
    schedule_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.get_schedule(db, tenant_context=tenant_context, schedule_id=schedule_id)
    return StandardResponseEnvelope(data=res)


@router.patch(
    "/schedules/{schedule_id}",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def update_schedule(
    schedule_id: uuid.UUID,
    dto: ScheduleUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.update_schedule(
        db, tenant_context=tenant_context, schedule_id=schedule_id, dto=dto
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/schedules/{schedule_id}/reschedule",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def reschedule_schedule(
    schedule_id: uuid.UUID,
    dto: RescheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.reschedule_schedule(
        db, tenant_context=tenant_context, schedule_id=schedule_id, dto=dto
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/schedules/{schedule_id}/duplicate",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def duplicate_schedule(
    schedule_id: uuid.UUID,
    dto: DuplicateScheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.duplicate_schedule(
        db, tenant_context=tenant_context, schedule_id=schedule_id, dto=dto
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/schedules/{schedule_id}/cancel",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def cancel_schedule(
    schedule_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.cancel_schedule(db, tenant_context=tenant_context, schedule_id=schedule_id)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/schedules/{schedule_id}/pause",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def pause_schedule(
    schedule_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.pause_schedule(db, tenant_context=tenant_context, schedule_id=schedule_id)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/schedules/{schedule_id}/resume",
    response_model=StandardResponseEnvelope[ContentScheduleDTO],
)
async def resume_schedule(
    schedule_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ContentScheduleDTO]:
    res = await service.resume_schedule(db, tenant_context=tenant_context, schedule_id=schedule_id)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/targets/{target_id}/retry",
    response_model=StandardResponseEnvelope[PublishingTargetDTO],
)
async def retry_target(
    target_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingTargetDTO]:
    res = await service.retry_target(db, tenant_context=tenant_context, target_id=target_id)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/targets/{target_id}/cancel",
    response_model=StandardResponseEnvelope[PublishingTargetDTO],
)
async def cancel_target(
    target_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingTargetDTO]:
    res = await service.cancel_target(db, tenant_context=tenant_context, target_id=target_id)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/targets/{target_id}/pause",
    response_model=StandardResponseEnvelope[PublishingTargetDTO],
)
async def pause_target(
    target_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingTargetDTO]:
    res = await service.pause_target(db, tenant_context=tenant_context, target_id=target_id)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/targets/{target_id}/resume",
    response_model=StandardResponseEnvelope[PublishingTargetDTO],
)
async def resume_target(
    target_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingTargetDTO]:
    res = await service.resume_target(db, tenant_context=tenant_context, target_id=target_id)
    return StandardResponseEnvelope(data=res)


@router.get(
    "/queue",
    response_model=StandardResponseEnvelope[PublishingQueueResponseDTO],
)
async def list_publishing_queue(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    provider_key: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[PublishingQueueResponseDTO]:
    res = await service.list_publishing_queue(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        provider_key=provider_key,
        status_filter=status,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/history",
    response_model=StandardResponseEnvelope[PublishingHistoryResponseDTO],
)
async def get_publishing_history(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    provider_key: str | None = Query(default=None),
    status: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[PublishingHistoryResponseDTO]:
    res = await service.get_publishing_history(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        provider_key=provider_key,
        status_filter=status,
        days=days,
        limit=limit,
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/notifications",
    response_model=StandardResponseEnvelope[NotificationListResponseDTO],
)
async def list_publishing_notifications(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[NotificationListResponseDTO]:
    if not tenant_context.has_permission(Permission.NOTIFICATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.NOTIFICATIONS_VIEW.value)
    allowed_biz: list[uuid.UUID] | None = None
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_biz = [uuid.UUID(b) for b in tenant_context.restricted_business_ids]
    unread, rows = await notif_service.list_publishing_notifications(
        db,
        organization_id=tenant_context.organization.id,
        business_id=business_id,
        unread_only=unread_only,
        limit=limit,
        user_id=tenant_context.user.id,
        allowed_business_ids=allowed_biz,
    )
    return StandardResponseEnvelope(
        data=NotificationListResponseDTO(
            unread_count=unread,
            items=[PublishingNotificationDTO.model_validate(r) for r in rows],
        )
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=StandardResponseEnvelope[PublishingNotificationDTO],
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublishingNotificationDTO]:
    if not tenant_context.has_permission(Permission.NOTIFICATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.NOTIFICATIONS_MANAGE.value)
    row = await notif_service.mark_notification_read(
        db,
        organization_id=tenant_context.organization.id,
        notification_id=notification_id,
        user_id=tenant_context.user.id,
    )
    await db.commit()
    return StandardResponseEnvelope(data=PublishingNotificationDTO.model_validate(row))


@router.post(
    "/notifications/read-all",
    response_model=StandardResponseEnvelope[dict[str, int]],
)
async def mark_all_notifications_read(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, int]]:
    if not tenant_context.has_permission(Permission.NOTIFICATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.NOTIFICATIONS_MANAGE.value)
    updated = await notif_service.mark_all_notifications_read(
        db,
        organization_id=tenant_context.organization.id,
        business_id=business_id,
        user_id=tenant_context.user.id,
    )
    await db.commit()
    return StandardResponseEnvelope(data={"marked_read": updated})


@router.get(
    "/audit-logs",
    response_model=StandardResponseEnvelope[list[PublishingAuditLogDTO]],
)
async def list_publishing_audit_logs(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    schedule_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[PublishingAuditLogDTO]]:
    rows = await service.list_publishing_audit_logs(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        schedule_id=schedule_id,
        limit=limit,
    )
    return StandardResponseEnvelope(data=[PublishingAuditLogDTO.model_validate(r) for r in rows])
