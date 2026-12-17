"""
FastAPI Routers for Consolidated Analytics, Custom BI Reports & Platform Admin BI (Prompt 34).

Endpoints:
  - /api/v1/analytics/*
  - /api/v1/reports/*
  - /api/v1/platform/admin/bi
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import (
    TenantContext,
    require_permission,
    require_platform_permission,
)
from app.modules.analytics import (
    admin_bi,
    aggregator,
    ai_insights,
    marketing_score,
    reports_service,
    service,
)
from app.modules.analytics.catalog import (
    METRIC_SPECS,
    PLATFORM_CAPABILITY_MATRIX,
    ensure_catalog_seeded,
)
from app.modules.analytics.date_utils import resolve_date_window
from app.modules.analytics.models import AnalyticsSyncRun
from app.modules.analytics.schemas import (
    AdminPlatformBiResponse,
    AgencyMultiLocationResponse,
    AiInsightDTO,
    AiInsightGenerateRequest,
    AnalyticsSettingsDTO,
    AnalyticsSettingsUpdate,
    AnalyticsSyncRunDTO,
    AnalyticsSyncTriggerRequest,
    CampaignAnalyticsResponse,
    ContentPerformanceResponse,
    PlatformReportResponse,
    ReportConfigPayload,
    ReportDefinitionCreate,
    ReportDefinitionDTO,
    ReportDefinitionUpdate,
    ReportExecutionDTO,
    ReportExportRequest,
    ReportPreviewResponse,
    ReportTemplateDTO,
    ScheduledReportCreate,
    ScheduledReportDTO,
    ScheduledReportUpdate,
    UnifiedDashboardResponse,
)

analytics_router = APIRouter(prefix="/analytics", tags=["Consolidated Analytics & BI"])
reports_router = APIRouter(prefix="/reports", tags=["Enterprise BI Report Builder & Delivery"])
admin_bi_router = APIRouter(prefix="/platform/admin", tags=["Platform Admin BI"])


# ── Consolidated Analytics Endpoints ──────────────────────────────────────────


@analytics_router.get(
    "/catalog",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_analytics_catalog(
    _: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    await ensure_catalog_seeded(db)
    await db.commit()
    return StandardResponseEnvelope(
        data={
            "metrics": [
                {
                    "metric_key": m.metric_key,
                    "display_name": m.display_name,
                    "category": m.category,
                    "unit": m.unit,
                    "aggregation_type": m.aggregation_type,
                    "supported_providers": list(m.supported_providers),
                    "is_financial": m.is_financial,
                    "is_advertising": m.is_advertising,
                    "description": m.description,
                }
                for m in METRIC_SPECS
            ],
            "platforms": PLATFORM_CAPABILITY_MATRIX,
        }
    )


@analytics_router.get(
    "/settings",
    response_model=StandardResponseEnvelope[AnalyticsSettingsDTO],
)
async def get_analytics_settings(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AnalyticsSettingsDTO]:
    row = await aggregator.get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    await db.commit()
    return StandardResponseEnvelope(data=AnalyticsSettingsDTO.model_validate(row))


@analytics_router.patch(
    "/settings",
    response_model=StandardResponseEnvelope[AnalyticsSettingsDTO],
)
async def patch_analytics_settings(
    payload: AnalyticsSettingsUpdate,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_SCHEDULE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AnalyticsSettingsDTO]:
    row = await ai_insights.update_analytics_settings(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=AnalyticsSettingsDTO.model_validate(row))


@analytics_router.get(
    "/dashboard",
    response_model=StandardResponseEnvelope[UnifiedDashboardResponse],
)
async def get_unified_analytics_dashboard(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    preset: str = Query(default="last_30d"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone_name: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    platforms: list[str] | None = Query(default=None),
    campaign_id: uuid.UUID | None = Query(default=None),
    content_type: str | None = Query(default=None),
    compare_previous: bool = Query(default=True),
) -> StandardResponseEnvelope[UnifiedDashboardResponse]:
    data = await service.get_unified_dashboard(
        db,
        ctx=ctx,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
        business_id=business_id,
        location_id=location_id,
        platforms=platforms,
        campaign_id=campaign_id,
        content_type=content_type,
        compare_previous=compare_previous,
    )
    await db.commit()
    return StandardResponseEnvelope(data=data)


@analytics_router.get(
    "/platforms/{provider_key}",
    response_model=StandardResponseEnvelope[PlatformReportResponse],
)
async def get_platform_analytics_report(
    provider_key: str,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    preset: str = Query(default="last_30d"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone_name: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[PlatformReportResponse]:
    data = await service.get_platform_report(
        db,
        ctx=ctx,
        provider_key=provider_key,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
        business_id=business_id,
        location_id=location_id,
    )
    await db.commit()
    return StandardResponseEnvelope(data=data)


@analytics_router.get(
    "/campaigns",
    response_model=StandardResponseEnvelope[CampaignAnalyticsResponse],
)
async def get_campaigns_bi_analytics(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    preset: str = Query(default="last_30d"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone_name: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    campaign_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[CampaignAnalyticsResponse]:
    data, meta = await service.get_campaign_analytics(
        db,
        ctx=ctx,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
        business_id=business_id,
        campaign_id=campaign_id,
        query=query,
    )
    return StandardResponseEnvelope(data=data, meta=meta)


@analytics_router.get(
    "/content",
    response_model=StandardResponseEnvelope[ContentPerformanceResponse],
)
async def get_content_bi_analytics(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    preset: str = Query(default="last_30d"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone_name: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    content_type: str | None = Query(default=None),
    platform: str | None = Query(default=None),
) -> StandardResponseEnvelope[ContentPerformanceResponse]:
    data = await service.get_content_performance(
        db,
        ctx=ctx,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
        business_id=business_id,
        content_type=content_type,
        platform_filter=platform,
    )
    return StandardResponseEnvelope(data=data)


@analytics_router.post(
    "/content/{post_id}/reuse-candidate",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def mark_content_reuse_candidate(
    post_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_CREATE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    is_reuse_candidate: bool = Query(default=True),
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await service.flag_content_reuse_candidate(
        db, ctx=ctx, post_id=post_id, is_reuse_candidate=is_reuse_candidate
    )
    await db.commit()
    return StandardResponseEnvelope(data=result)


@analytics_router.get(
    "/agency-locations",
    response_model=StandardResponseEnvelope[AgencyMultiLocationResponse],
)
async def get_agency_locations_analytics(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    preset: str = Query(default="last_30d"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone_name: str | None = Query(default=None),
    client_org_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[AgencyMultiLocationResponse]:
    data = await service.get_agency_multi_location_report(
        db,
        ctx=ctx,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
        client_org_id=client_org_id,
    )
    return StandardResponseEnvelope(data=data)


@analytics_router.get(
    "/crm",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_crm_bi_analytics(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    owner_user_id: uuid.UUID | None = Query(default=None),
    source_key: str | None = Query(default=None),
    campaign_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    pipeline_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    from app.modules.crm.analytics_service import get_crm_analytics

    data = await get_crm_analytics(
        db,
        ctx=ctx,
        start_date=start_date,
        end_date=end_date,
        owner_user_id=owner_user_id,
        source_key=source_key,
        campaign_id=campaign_id,
        location_id=location_id,
        pipeline_id=pipeline_id,
    )
    return StandardResponseEnvelope(data=data)


@analytics_router.post(
    "/sync",
    response_model=StandardResponseEnvelope[list[AnalyticsSyncRunDTO]],
)
async def trigger_analytics_sync(
    payload: AnalyticsSyncTriggerRequest,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[AnalyticsSyncRunDTO]]:
    window = resolve_date_window(
        preset=payload.preset,
        start_date=payload.start_date,
        end_date=payload.end_date,
        timezone_name=payload.timezone_name,
    )
    runs = await aggregator.run_analytics_sync(
        db,
        organization_id=ctx.organization.id,
        start_date=window.start_date,
        end_date=window.end_date,
        timezone_name=window.timezone_name,
        provider_key=payload.provider_key,
    )
    await db.commit()
    return StandardResponseEnvelope(data=[AnalyticsSyncRunDTO.model_validate(r) for r in runs])


@analytics_router.get(
    "/sync-runs",
    response_model=StandardResponseEnvelope[list[AnalyticsSyncRunDTO]],
)
async def list_analytics_sync_runs(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=25, ge=1, le=100),
) -> StandardResponseEnvelope[list[AnalyticsSyncRunDTO]]:
    rows = (
        (
            await db.execute(
                select(AnalyticsSyncRun)
                .where(AnalyticsSyncRun.organization_id == ctx.organization.id)
                .order_by(desc(AnalyticsSyncRun.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[AnalyticsSyncRunDTO.model_validate(r) for r in rows])


@analytics_router.get(
    "/insights",
    response_model=StandardResponseEnvelope[list[AiInsightDTO]],
)
async def list_ai_bi_insights(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=20, ge=1, le=100),
) -> StandardResponseEnvelope[list[AiInsightDTO]]:
    rows = await ai_insights.list_ai_insights(db, ctx=ctx, limit=limit)
    return StandardResponseEnvelope(data=[AiInsightDTO.model_validate(r) for r in rows])


@analytics_router.post(
    "/insights/generate",
    response_model=StandardResponseEnvelope[AiInsightDTO],
    status_code=status.HTTP_201_CREATED,
)
async def generate_ai_bi_insight(
    payload: AiInsightGenerateRequest,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiInsightDTO]:
    insight = await ai_insights.generate_ai_insight(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=AiInsightDTO.model_validate(insight))


# ── Custom Report Builder, Export & Schedule Endpoints ────────────────────────
# Static routes strictly precede dynamic /{report_id} routes.


@reports_router.get(
    "/templates",
    response_model=StandardResponseEnvelope[list[ReportTemplateDTO]],
)
async def list_bi_report_templates(
    _: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ReportTemplateDTO]]:
    rows = await reports_service.list_report_templates(db)
    await db.commit()
    return StandardResponseEnvelope(data=[ReportTemplateDTO.model_validate(r) for r in rows])


@reports_router.post(
    "/preview",
    response_model=StandardResponseEnvelope[ReportPreviewResponse],
)
async def preview_adhoc_report(
    config: ReportConfigPayload,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    title: str | None = Query(default=None),
) -> StandardResponseEnvelope[ReportPreviewResponse]:
    preview = await reports_service.preview_report(db, ctx=ctx, config_override=config, title=title)
    await db.commit()
    return StandardResponseEnvelope(data=preview)


@reports_router.get(
    "/schedules",
    response_model=StandardResponseEnvelope[list[ScheduledReportDTO]],
)
async def list_bi_scheduled_reports(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
) -> StandardResponseEnvelope[list[ScheduledReportDTO]]:
    items, meta = await reports_service.list_scheduled_reports(db, ctx=ctx, query=query)
    return StandardResponseEnvelope(data=items, meta=meta)


@reports_router.post(
    "/schedules",
    response_model=StandardResponseEnvelope[ScheduledReportDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_bi_scheduled_report(
    payload: ScheduledReportCreate,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_SCHEDULE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ScheduledReportDTO]:
    sched = await reports_service.create_scheduled_report(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=sched)


@reports_router.patch(
    "/schedules/{schedule_id}",
    response_model=StandardResponseEnvelope[ScheduledReportDTO],
)
async def update_bi_scheduled_report(
    schedule_id: uuid.UUID,
    payload: ScheduledReportUpdate,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_SCHEDULE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ScheduledReportDTO]:
    sched = await reports_service.update_scheduled_report(
        db, ctx=ctx, schedule_id=schedule_id, payload=payload
    )
    await db.commit()
    return StandardResponseEnvelope(data=sched)


@reports_router.post(
    "/schedules/{schedule_id}/execute",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def execute_bi_scheduled_report_now(
    schedule_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_SCHEDULE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await reports_service.execute_scheduled_report_now(
        db, ctx=ctx, schedule_id=schedule_id, idempotency_key=idempotency_key
    )
    await db.commit()
    return StandardResponseEnvelope(data=res)


@reports_router.get(
    "/executions",
    response_model=StandardResponseEnvelope[list[ReportExecutionDTO]],
)
async def list_bi_report_executions(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    report_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[ReportExecutionDTO]]:
    rows, meta = await reports_service.list_report_executions(
        db, ctx=ctx, report_id=report_id, query=query
    )
    return StandardResponseEnvelope(
        data=[ReportExecutionDTO.model_validate(r) for r in rows], meta=meta
    )


@reports_router.get("/executions/{execution_id}/download")
async def download_bi_report_execution(
    execution_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    row, data, mime = await reports_service.download_report_execution(
        db, ctx=ctx, execution_id=execution_id
    )
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{row.filename}"'},
    )


@reports_router.get(
    "",
    response_model=StandardResponseEnvelope[list[ReportDefinitionDTO]],
)
async def list_bi_reports(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
) -> StandardResponseEnvelope[list[ReportDefinitionDTO]]:
    rows, meta = await reports_service.list_report_definitions(db, ctx=ctx, query=query)
    return StandardResponseEnvelope(
        data=[ReportDefinitionDTO.model_validate(r) for r in rows], meta=meta
    )


@reports_router.post(
    "",
    response_model=StandardResponseEnvelope[ReportDefinitionDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_bi_report(
    payload: ReportDefinitionCreate,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_CREATE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReportDefinitionDTO]:
    defn = await reports_service.create_report_definition(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=ReportDefinitionDTO.model_validate(defn))


@reports_router.get(
    "/{report_id}",
    response_model=StandardResponseEnvelope[ReportDefinitionDTO],
)
async def get_bi_report(
    report_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReportDefinitionDTO]:
    defn = await reports_service.get_report_definition(db, ctx=ctx, report_id=report_id)
    return StandardResponseEnvelope(data=ReportDefinitionDTO.model_validate(defn))


@reports_router.patch(
    "/{report_id}",
    response_model=StandardResponseEnvelope[ReportDefinitionDTO],
)
async def update_bi_report(
    report_id: uuid.UUID,
    payload: ReportDefinitionUpdate,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_EDIT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReportDefinitionDTO]:
    defn = await reports_service.update_report_definition(
        db, ctx=ctx, report_id=report_id, payload=payload
    )
    await db.commit()
    return StandardResponseEnvelope(data=ReportDefinitionDTO.model_validate(defn))


@reports_router.delete(
    "/{report_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def delete_bi_report(
    report_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_EDIT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await reports_service.delete_report_definition(db, ctx=ctx, report_id=report_id)
    await db.commit()
    return StandardResponseEnvelope(data=res)


@reports_router.post(
    "/{report_id}/preview",
    response_model=StandardResponseEnvelope[ReportPreviewResponse],
)
async def preview_saved_bi_report(
    report_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReportPreviewResponse]:
    preview = await reports_service.preview_report(db, ctx=ctx, report_id=report_id)
    await db.commit()
    return StandardResponseEnvelope(data=preview)


@reports_router.post(
    "/{report_id}/export",
    response_model=StandardResponseEnvelope[ReportExecutionDTO],
    status_code=status.HTTP_201_CREATED,
)
async def export_saved_bi_report(
    report_id: uuid.UUID,
    payload: ReportExportRequest,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.REPORTS_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReportExecutionDTO]:
    execution, _, _ = await reports_service.export_report(
        db, ctx=ctx, report_id=report_id, export_format=payload.export_format
    )
    await db.commit()
    return StandardResponseEnvelope(data=ReportExecutionDTO.model_validate(execution))


# ── Platform Admin BI Endpoints ───────────────────────────────────────────────


@admin_bi_router.get(
    "/bi",
    response_model=StandardResponseEnvelope[AdminPlatformBiResponse],
)
async def get_platform_admin_bi_dashboard(
    _: Annotated[
        TenantContext,
        Depends(require_platform_permission(PlatformPermission.ANALYTICS_PLATFORM_VIEW.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    preset: str = Query(default="last_30d"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    timezone_name: str = Query(default="UTC"),
) -> StandardResponseEnvelope[AdminPlatformBiResponse]:
    data = await admin_bi.get_admin_platform_bi(
        db,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )
    return StandardResponseEnvelope(data=data)


@analytics_router.get(
    "/marketing-score",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Compute Tenant Marketing Score & Action Plan",
)
async def get_marketing_score_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    score_payload = await marketing_score.compute_marketing_score(db, ctx=ctx)
    return StandardResponseEnvelope(data=score_payload)
