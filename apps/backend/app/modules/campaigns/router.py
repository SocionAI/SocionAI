"""
FastAPI Router for Unified Campaign Management & Omnichannel Marketing Orchestration (/api/v1/campaigns).
Static routes are strictly registered ahead of dynamic /{campaign_id} paths.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, require_permission
from app.modules.campaigns import service
from app.modules.campaigns.schemas import (
    CampaignAnalyticsSummaryDTO,
    CampaignAssetLinkCreateDTO,
    CampaignAssetLinkResponseDTO,
    CampaignAudienceAttachDTO,
    CampaignAudienceSegmentCreateDTO,
    CampaignAudienceSegmentResponseDTO,
    CampaignBudgetResponseDTO,
    CampaignBudgetUpdateDTO,
    CampaignCalendarEventDTO,
    CampaignChannelAttachDTO,
    CampaignChannelResponseDTO,
    CampaignCommentCreateDTO,
    CampaignCommentResponseDTO,
    CampaignCreateDTO,
    CampaignDashboardDTO,
    CampaignDetailDTO,
    CampaignMetricSnapshotDTO,
    CampaignSubmitApprovalDTO,
    CampaignSummaryDTO,
    CampaignTaskCreateDTO,
    CampaignTaskResponseDTO,
    CampaignTaskUpdateDTO,
    CampaignTransitionDTO,
    CampaignUpdateDTO,
    CampaignUtmCreateDTO,
    CampaignUtmResponseDTO,
)

router = APIRouter(prefix="/campaigns", tags=["Campaign Management & Orchestration"])


@router.get(
    "/objectives",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_campaign_objectives_and_capabilities(
    _: Annotated[TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))],
) -> StandardResponseEnvelope[dict[str, Any]]:
    """Returns supported campaign objectives and honest per-channel platform capabilities."""
    return StandardResponseEnvelope(data=service.get_objectives_and_capabilities())


@router.get(
    "/dashboard",
    response_model=StandardResponseEnvelope[CampaignDashboardDTO],
)
async def get_campaign_dashboard(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDashboardDTO]:
    """Returns organization-wide campaign counts, budget burn, and attribution KPIs."""
    summary = await service.get_dashboard_overview(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=summary)


@router.get(
    "/audiences",
    response_model=StandardResponseEnvelope[list[CampaignAudienceSegmentResponseDTO]],
)
async def list_audience_segments(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    params: Annotated[ListQueryParams, Depends(get_list_query_params)],
) -> StandardResponseEnvelope[list[CampaignAudienceSegmentResponseDTO]]:
    rows, meta = await service.list_audience_segments(
        db, tenant_context=tenant_context, params=params
    )
    return StandardResponseEnvelope(
        data=rows,
        meta={"pagination": meta.model_dump(mode="json")},
    )


@router.post(
    "/audiences",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignAudienceSegmentResponseDTO],
)
async def create_audience_segment(
    payload: CampaignAudienceSegmentCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignAudienceSegmentResponseDTO]:
    seg = await service.create_audience_segment(db, tenant_context=tenant_context, dto=payload)
    return StandardResponseEnvelope(data=seg)


@router.get(
    "/calendar",
    response_model=StandardResponseEnvelope[list[CampaignCalendarEventDTO]],
)
async def get_campaign_calendar(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    start_at: datetime | None = Query(default=None),
    end_at: datetime | None = Query(default=None),
) -> StandardResponseEnvelope[list[CampaignCalendarEventDTO]]:
    events = await service.get_campaign_calendar(
        db, tenant_context=tenant_context, start_at=start_at, end_at=end_at
    )
    return StandardResponseEnvelope(data=events)


@router.get(
    "/analytics/summary",
    response_model=StandardResponseEnvelope[CampaignAnalyticsSummaryDTO],
)
async def get_organization_campaign_analytics(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_ANALYTICS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignAnalyticsSummaryDTO]:
    summary = await service.get_analytics_summary(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=summary)


@router.get("/analytics/export")
async def export_campaign_reports(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_EXPORT.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    export_format: str = Query(default="csv", pattern="^(csv|json)$"),
) -> Response:
    content, media_type = await service.export_campaigns_report(
        db, tenant_context=tenant_context, export_format=export_format
    )
    ext = "json" if export_format.lower() == "json" else "csv"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="socionai-campaigns-report.{ext}"'},
    )


@router.get(
    "",
    response_model=StandardResponseEnvelope[list[CampaignSummaryDTO]],
)
async def list_campaigns(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    params: Annotated[ListQueryParams, Depends(get_list_query_params)],
    status_filter: str | None = Query(default=None, alias="status"),
    objective: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    owner_user_id: uuid.UUID | None = Query(default=None),
    provider_key: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
) -> StandardResponseEnvelope[list[CampaignSummaryDTO]]:
    """Lists campaigns with server-side pagination (10/20/50/100), filtering, search, and allowlist sorting."""
    rows, meta = await service.list_campaigns_paginated(
        db,
        tenant_context=tenant_context,
        params=params,
        status_filter=status_filter,
        objective_filter=objective,
        business_id=business_id,
        owner_user_id=owner_user_id,
        provider_key=provider_key,
        date_from=date_from,
        date_to=date_to,
    )
    return StandardResponseEnvelope(
        data=rows,
        meta={"pagination": meta.model_dump(mode="json")},
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def create_campaign(
    payload: CampaignCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    detail = await service.create_campaign(
        db,
        tenant_context=tenant_context,
        payload=payload,
        idempotency_key=idempotency_key,
    )
    return StandardResponseEnvelope(data=detail)


@router.get(
    "/{campaign_id}",
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def get_campaign_detail(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    detail = await service.get_campaign_detail(
        db, tenant_context=tenant_context, campaign_id=campaign_id
    )
    return StandardResponseEnvelope(data=detail)


@router.patch(
    "/{campaign_id}",
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def update_campaign(
    campaign_id: uuid.UUID,
    payload: CampaignUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    detail = await service.update_campaign(
        db, tenant_context=tenant_context, campaign_id=campaign_id, payload=payload
    )
    return StandardResponseEnvelope(data=detail)


@router.delete(
    "/{campaign_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def delete_campaign(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    await service.delete_campaign(db, tenant_context=tenant_context, campaign_id=campaign_id)
    return StandardResponseEnvelope(data={"deleted": True, "campaign_id": str(campaign_id)})


@router.post(
    "/{campaign_id}/clone",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def clone_campaign(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    cloned = await service.clone_campaign(
        db, tenant_context=tenant_context, campaign_id=campaign_id
    )
    return StandardResponseEnvelope(data=cloned)


@router.post(
    "/{campaign_id}/transition",
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def transition_campaign_status(
    campaign_id: uuid.UUID,
    payload: CampaignTransitionDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    detail = await service.transition_campaign_status(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=detail)


@router.post(
    "/{campaign_id}/submit-approval",
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def submit_campaign_approval(
    campaign_id: uuid.UUID,
    payload: CampaignSubmitApprovalDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    detail = await service.submit_campaign_for_approval(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=detail)


@router.post(
    "/{campaign_id}/channels",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignChannelResponseDTO],
)
async def attach_campaign_channel(
    campaign_id: uuid.UUID,
    payload: CampaignChannelAttachDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignChannelResponseDTO]:
    ch = await service.attach_campaign_channel(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=ch)


@router.delete(
    "/{campaign_id}/channels/{channel_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def remove_campaign_channel(
    campaign_id: uuid.UUID,
    channel_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    await service.remove_campaign_channel(
        db, tenant_context=tenant_context, campaign_id=campaign_id, channel_id=channel_id
    )
    return StandardResponseEnvelope(data={"removed": True})


@router.post(
    "/{campaign_id}/assets",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignAssetLinkResponseDTO],
)
async def attach_campaign_asset(
    campaign_id: uuid.UUID,
    payload: CampaignAssetLinkCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignAssetLinkResponseDTO]:
    asset = await service.attach_campaign_asset(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=asset)


@router.delete(
    "/{campaign_id}/assets/{asset_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def remove_campaign_asset(
    campaign_id: uuid.UUID,
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    await service.remove_campaign_asset(
        db, tenant_context=tenant_context, campaign_id=campaign_id, asset_id=asset_id
    )
    return StandardResponseEnvelope(data={"removed": True})


@router.post(
    "/{campaign_id}/audiences/attach",
    response_model=StandardResponseEnvelope[CampaignDetailDTO],
)
async def attach_campaign_audience(
    campaign_id: uuid.UUID,
    payload: CampaignAudienceAttachDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignDetailDTO]:
    detail = await service.attach_audience_to_campaign(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=detail)


@router.put(
    "/{campaign_id}/budget",
    response_model=StandardResponseEnvelope[CampaignBudgetResponseDTO],
)
async def update_campaign_budget(
    campaign_id: uuid.UUID,
    payload: CampaignBudgetUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_BUDGET_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignBudgetResponseDTO]:
    budget = await service.update_campaign_budget(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=budget)


@router.post(
    "/{campaign_id}/utms",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignUtmResponseDTO],
)
async def create_campaign_utm(
    campaign_id: uuid.UUID,
    payload: CampaignUtmCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignUtmResponseDTO]:
    utm = await service.create_campaign_utm(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=utm)


@router.post(
    "/{campaign_id}/metrics/sync",
    response_model=StandardResponseEnvelope[list[CampaignMetricSnapshotDTO]],
)
async def sync_campaign_metrics(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_ANALYTICS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CampaignMetricSnapshotDTO]]:
    snaps = await service.sync_campaign_metrics(
        db, tenant_context=tenant_context, campaign_id=campaign_id
    )
    return StandardResponseEnvelope(data=snaps)


@router.get(
    "/{campaign_id}/analytics",
    response_model=StandardResponseEnvelope[CampaignAnalyticsSummaryDTO],
)
async def get_single_campaign_analytics(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_ANALYTICS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignAnalyticsSummaryDTO]:
    summary = await service.get_analytics_summary(
        db, tenant_context=tenant_context, campaign_id=campaign_id
    )
    return StandardResponseEnvelope(data=summary)


@router.post(
    "/{campaign_id}/tasks",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignTaskResponseDTO],
)
async def create_campaign_task(
    campaign_id: uuid.UUID,
    payload: CampaignTaskCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignTaskResponseDTO]:
    task = await service.create_campaign_task(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=task)


@router.patch(
    "/{campaign_id}/tasks/{task_id}",
    response_model=StandardResponseEnvelope[CampaignTaskResponseDTO],
)
async def update_campaign_task(
    campaign_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: CampaignTaskUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignTaskResponseDTO]:
    task = await service.update_campaign_task(
        db,
        tenant_context=tenant_context,
        campaign_id=campaign_id,
        task_id=task_id,
        dto=payload,
    )
    return StandardResponseEnvelope(data=task)


@router.post(
    "/{campaign_id}/comments",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CampaignCommentResponseDTO],
)
async def add_campaign_comment(
    campaign_id: uuid.UUID,
    payload: CampaignCommentCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CampaignCommentResponseDTO]:
    comment = await service.add_campaign_comment(
        db, tenant_context=tenant_context, campaign_id=campaign_id, dto=payload
    )
    return StandardResponseEnvelope(data=comment)
