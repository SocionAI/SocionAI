"""
FastAPI Routers for Enterprise SEO & Social Media Optimization (Prompt 36).

Endpoints:
  - /api/v1/seo/*
  - /api/v1/platform/admin/seo/*
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PlatformPermission
from app.core.database import bind_organization_context, get_db_session
from app.core.tenancy import (
    TenantContext,
    require_permission,
    require_platform_permission,
)
from app.modules.analytics import reports_service
from app.modules.seo import service_core, service_growth
from app.modules.seo.models import SeoAuditSchedule, SeoBacklinkProviderConfig, SeoSettings
from app.modules.seo.schemas import (
    DomainVerificationChallengeRequestDTO,
    DomainVerificationVerifyRequestDTO,
    LandingPageCroAnalyzeRequestDTO,
    LandingPageCroAnalyzeResponseDTO,
    SeoAiOptimizeRequestDTO,
    SeoAuditExecutionLogDTO,
    SeoAuditJobDTO,
    SeoAuditResultDTO,
    SeoAuditRunRequestDTO,
    SeoAuditScheduleCreateDTO,
    SeoAuditScheduleDTO,
    SeoBacklinkObservationDTO,
    SeoBacklinkProviderDTO,
    SeoBacklinkProviderUpsertDTO,
    SeoCompetitorCreateDTO,
    SeoCompetitorDTO,
    SeoDomainCreateDTO,
    SeoDomainDTO,
    SeoDomainVerificationDTO,
    SeoIssueDTO,
    SeoKeywordCreateDTO,
    SeoKeywordDTO,
    SeoKeywordGroupCreateDTO,
    SeoKeywordGroupDTO,
    SeoKeywordUpdateDTO,
    SeoPageSnapshotDTO,
    SeoProjectCreateDTO,
    SeoProjectDTO,
    SeoRecommendationDTO,
    SeoRecommendationUpdateDTO,
    SeoSettingsDTO,
    SeoSettingsUpdateDTO,
    SeoSocialOptimizationAnalyzeDTO,
    SeoSocialOptimizationReportDTO,
    SeoWebsiteCreateDTO,
    SeoWebsiteDTO,
    SeoWebsiteUpdateDTO,
)
from app.modules.tenancy.models import Organization

seo_router = APIRouter(prefix="/seo", tags=["Enterprise SEO & SMO"])
admin_seo_router = APIRouter(prefix="/platform/admin/seo", tags=["Admin SEO & Crawler Governance"])


# ── Dashboard & Settings ──────────────────────────────────────────────────────


@seo_router.get("/dashboard", response_model=StandardResponseEnvelope[dict[str, Any]])
async def get_dashboard(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    preset: str = Query("last_30d"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    timezone_name: str = Query("UTC"),
    website_id: uuid.UUID | None = Query(None),
    domain: str | None = Query(None),
    location_id: uuid.UUID | None = Query(None),
    platform: str | None = Query(None),
    keyword_group_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service_growth.get_seo_dashboard(
        db,
        ctx=ctx,
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
        website_id=website_id,
        domain=domain,
        location_id=location_id,
        platform=platform,
        keyword_group_id=keyword_group_id,
    )
    return StandardResponseEnvelope(data=data)


@seo_router.get("/settings", response_model=StandardResponseEnvelope[SeoSettingsDTO])
async def get_settings_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoSettingsDTO]:
    row = await service_core.get_or_create_seo_settings(db, organization_id=ctx.organization.id)
    await db.commit()
    return StandardResponseEnvelope(data=SeoSettingsDTO.model_validate(row))


@seo_router.put("/settings", response_model=StandardResponseEnvelope[SeoSettingsDTO])
async def update_settings_endpoint(
    payload: SeoSettingsUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoSettingsDTO]:
    row = await service_core.update_seo_settings(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoSettingsDTO.model_validate(row))


@seo_router.get(
    "/backlink-providers",
    response_model=StandardResponseEnvelope[list[SeoBacklinkProviderDTO]],
)
async def list_backlink_providers_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SeoBacklinkProviderDTO]]:
    rows = await service_core.list_backlink_providers(db, organization_id=ctx.organization.id)
    items = [
        SeoBacklinkProviderDTO(
            id=r.id,
            provider_key=r.provider_key,
            display_name=r.display_name,
            api_base_url=r.api_base_url,
            api_key_masked=r.api_key_masked,
            has_api_key=bool(r.encrypted_api_key),
            is_enabled=r.is_enabled,
            status=r.status,
            last_verified_at=r.last_verified_at,
            metadata_json=r.metadata_json,
        )
        for r in rows
    ]
    return StandardResponseEnvelope(data=items)


@seo_router.put(
    "/backlink-providers",
    response_model=StandardResponseEnvelope[SeoBacklinkProviderDTO],
)
async def upsert_backlink_provider_endpoint(
    payload: SeoBacklinkProviderUpsertDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoBacklinkProviderDTO]:
    r = await service_core.upsert_backlink_provider(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(
        data=SeoBacklinkProviderDTO(
            id=r.id,
            provider_key=r.provider_key,
            display_name=r.display_name,
            api_base_url=r.api_base_url,
            api_key_masked=r.api_key_masked,
            has_api_key=bool(r.encrypted_api_key),
            is_enabled=r.is_enabled,
            status=r.status,
            last_verified_at=r.last_verified_at,
            metadata_json=r.metadata_json,
        )
    )


# ── Projects, Websites & Domains ──────────────────────────────────────────────


@seo_router.post(
    "/projects",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoProjectDTO],
)
async def create_project_endpoint(
    payload: SeoProjectCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_WEBSITES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoProjectDTO]:
    row = await service_core.create_seo_project(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoProjectDTO.model_validate(row))


@seo_router.get("/projects", response_model=StandardResponseEnvelope[list[SeoProjectDTO]])
async def list_projects_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SeoProjectDTO]]:
    rows = await service_core.list_seo_projects(db, ctx=ctx)
    return StandardResponseEnvelope(data=[SeoProjectDTO.model_validate(r) for r in rows])


@seo_router.post(
    "/websites",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoWebsiteDTO],
)
async def create_website_endpoint(
    payload: SeoWebsiteCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_WEBSITES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[SeoWebsiteDTO]:
    dto = await service_core.create_seo_website(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=dto)


@seo_router.get("/websites", response_model=StandardResponseEnvelope[list[SeoWebsiteDTO]])
async def list_websites_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(None),
    verification_status: str | None = Query(None),
) -> StandardResponseEnvelope[list[SeoWebsiteDTO]]:
    items, meta = await service_core.list_seo_websites(
        db, ctx=ctx, query=query, business_id=business_id, verification_status=verification_status
    )
    return StandardResponseEnvelope(data=items, meta=meta)


@seo_router.patch("/websites/{website_id}", response_model=StandardResponseEnvelope[SeoWebsiteDTO])
async def update_website_endpoint(
    website_id: uuid.UUID,
    payload: SeoWebsiteUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_WEBSITES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoWebsiteDTO]:
    dto = await service_core.update_seo_website(db, ctx=ctx, website_id=website_id, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=dto)


@seo_router.post(
    "/domains",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoDomainDTO],
)
async def create_domain_endpoint(
    payload: SeoDomainCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_DOMAINS_VERIFY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoDomainDTO]:
    row = await service_core.create_seo_domain(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoDomainDTO.model_validate(row))


@seo_router.get("/domains", response_model=StandardResponseEnvelope[list[SeoDomainDTO]])
async def list_domains_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    website_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoDomainDTO]]:
    rows = await service_core.list_seo_domains(db, ctx=ctx, website_id=website_id)
    return StandardResponseEnvelope(data=[SeoDomainDTO.model_validate(r) for r in rows])


@seo_router.post(
    "/domains/{domain_id}/challenge",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoDomainVerificationDTO],
)
async def create_domain_challenge_endpoint(
    domain_id: uuid.UUID,
    payload: DomainVerificationChallengeRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_DOMAINS_VERIFY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoDomainVerificationDTO]:
    row = await service_core.create_domain_verification_challenge(
        db, ctx=ctx, domain_id=domain_id, payload=payload
    )
    await db.commit()
    return StandardResponseEnvelope(data=SeoDomainVerificationDTO.model_validate(row))


@seo_router.post(
    "/domains/{domain_id}/verify",
    response_model=StandardResponseEnvelope[SeoDomainVerificationDTO],
)
async def verify_domain_endpoint(
    domain_id: uuid.UUID,
    payload: DomainVerificationVerifyRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_DOMAINS_VERIFY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoDomainVerificationDTO]:
    row = await service_core.verify_seo_domain(db, ctx=ctx, domain_id=domain_id, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoDomainVerificationDTO.model_validate(row))


# ── Audits & Page Inspector ───────────────────────────────────────────────────


@seo_router.post(
    "/audits/run",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoAuditJobDTO],
)
async def run_audit_endpoint(
    payload: SeoAuditRunRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_AUDITS_RUN.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[SeoAuditJobDTO]:
    job = await service_core.execute_website_audit(db, ctx=ctx, payload=payload)
    await db.commit()
    if job.status == "QUEUED":
        from app.modules.seo.tasks import run_seo_audit_job_task

        run_seo_audit_job_task.delay(str(ctx.organization.id), str(job.id))
    return StandardResponseEnvelope(data=SeoAuditJobDTO.model_validate(job))


@seo_router.get("/audits", response_model=StandardResponseEnvelope[list[SeoAuditJobDTO]])
async def list_audits_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    website_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoAuditJobDTO]]:
    rows, meta = await service_core.list_audit_jobs(db, ctx=ctx, query=query, website_id=website_id)
    return StandardResponseEnvelope(
        data=[SeoAuditJobDTO.model_validate(r) for r in rows], meta=meta
    )


@seo_router.get("/audits/{audit_job_id}", response_model=StandardResponseEnvelope[dict[str, Any]])
async def get_audit_detail_endpoint(
    audit_job_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    detail = await service_core.get_audit_detail(db, ctx=ctx, audit_job_id=audit_job_id)
    return StandardResponseEnvelope(
        data={
            "job": SeoAuditJobDTO.model_validate(detail["job"]).model_dump(mode="json"),
            "result": SeoAuditResultDTO.model_validate(detail["result"]).model_dump(mode="json")
            if detail["result"]
            else None,
            "issues": [
                SeoIssueDTO.model_validate(i).model_dump(mode="json") for i in detail["issues"]
            ],
            "pages": [
                SeoPageSnapshotDTO.model_validate(p).model_dump(mode="json")
                for p in detail["pages"]
            ],
            "logs": [
                SeoAuditExecutionLogDTO.model_validate(lg).model_dump(mode="json")
                for lg in detail["logs"]
            ],
            "historical_comparison": detail["historical_comparison"],
        }
    )


@seo_router.post(
    "/audit-schedules",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoAuditScheduleDTO],
)
async def create_audit_schedule_endpoint(
    payload: SeoAuditScheduleCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_AUDITS_RUN.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoAuditScheduleDTO]:
    row = await service_core.create_audit_schedule(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoAuditScheduleDTO.model_validate(row))


@seo_router.get(
    "/audit-schedules",
    response_model=StandardResponseEnvelope[list[SeoAuditScheduleDTO]],
)
async def list_audit_schedules_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    website_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoAuditScheduleDTO]]:
    rows = await service_core.list_audit_schedules(db, ctx=ctx, website_id=website_id)
    return StandardResponseEnvelope(data=[SeoAuditScheduleDTO.model_validate(r) for r in rows])


# ── Keywords & Search Console ─────────────────────────────────────────────────


@seo_router.post(
    "/keyword-groups",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoKeywordGroupDTO],
)
async def create_keyword_group_endpoint(
    payload: SeoKeywordGroupCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_KEYWORDS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoKeywordGroupDTO]:
    row = await service_core.create_keyword_group(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoKeywordGroupDTO.model_validate(row))


@seo_router.get(
    "/keyword-groups", response_model=StandardResponseEnvelope[list[SeoKeywordGroupDTO]]
)
async def list_keyword_groups_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    website_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoKeywordGroupDTO]]:
    rows = await service_core.list_keyword_groups(db, ctx=ctx, website_id=website_id)
    return StandardResponseEnvelope(data=[SeoKeywordGroupDTO.model_validate(r) for r in rows])


@seo_router.post(
    "/keywords",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoKeywordDTO],
)
async def create_keyword_endpoint(
    payload: SeoKeywordCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_KEYWORDS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoKeywordDTO]:
    row = await service_core.create_keyword(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoKeywordDTO.model_validate(row))


@seo_router.get("/keywords", response_model=StandardResponseEnvelope[list[SeoKeywordDTO]])
async def list_keywords_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    website_id: uuid.UUID | None = Query(None),
    intent_category: str | None = Query(None),
    keyword_group_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoKeywordDTO]]:
    rows, meta = await service_core.list_keywords(
        db,
        ctx=ctx,
        query=query,
        website_id=website_id,
        intent_category=intent_category,
        keyword_group_id=keyword_group_id,
    )
    return StandardResponseEnvelope(data=[SeoKeywordDTO.model_validate(r) for r in rows], meta=meta)


@seo_router.patch("/keywords/{keyword_id}", response_model=StandardResponseEnvelope[SeoKeywordDTO])
async def update_keyword_endpoint(
    keyword_id: uuid.UUID,
    payload: SeoKeywordUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_KEYWORDS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoKeywordDTO]:
    row = await service_core.update_keyword(db, ctx=ctx, keyword_id=keyword_id, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoKeywordDTO.model_validate(row))


@seo_router.post(
    "/websites/{website_id}/keywords/sync",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def sync_keywords_endpoint(
    website_id: uuid.UUID,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_KEYWORDS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service_core.sync_website_keywords_from_sources(db, ctx=ctx, website_id=website_id)
    await db.commit()
    return StandardResponseEnvelope(data=data)


@seo_router.get(
    "/websites/{website_id}/search-console",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_gsc_performance_endpoint(
    website_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dimension: str = Query("query"),
    search_type: str = Query("web"),
    days: int = Query(30, ge=1, le=180),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service_growth.get_search_console_performance(
        db, ctx=ctx, website_id=website_id, dimension=dimension, search_type=search_type, days=days
    )
    return StandardResponseEnvelope(data=data)


@seo_router.post(
    "/websites/{website_id}/url-inspect",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def inspect_gsc_url_endpoint(
    website_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    inspection_url: str = Query(..., min_length=8, max_length=500),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service_growth.inspect_website_url_in_gsc(
        db, ctx=ctx, website_id=website_id, inspection_url=inspection_url
    )
    return StandardResponseEnvelope(data=data)


# ── Local SEO, Competitors, Backlinks, SMO, AI & Recommendations ──────────────


@seo_router.get("/local-seo", response_model=StandardResponseEnvelope[dict[str, Any]])
async def local_seo_endpoint(
    business_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service_growth.analyze_local_seo(db, ctx=ctx, business_id=business_id)
    await db.commit()
    return StandardResponseEnvelope(data=data)


@seo_router.post(
    "/competitors",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SeoCompetitorDTO],
)
async def create_competitor_endpoint(
    payload: SeoCompetitorCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_COMPETITORS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoCompetitorDTO]:
    row = await service_growth.create_competitor(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=SeoCompetitorDTO.model_validate(row))


@seo_router.get("/competitors", response_model=StandardResponseEnvelope[list[SeoCompetitorDTO]])
async def list_competitors_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoCompetitorDTO]]:
    rows = await service_growth.list_competitors(db, ctx=ctx, business_id=business_id)
    return StandardResponseEnvelope(data=[SeoCompetitorDTO.model_validate(r) for r in rows])


@seo_router.post(
    "/competitors/{competitor_id}/analyze",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def analyze_competitor_endpoint(
    competitor_id: uuid.UUID,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_COMPETITORS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    snap = await service_growth.analyze_competitor_public_snapshot(
        db, ctx=ctx, competitor_id=competitor_id
    )
    await db.commit()
    return StandardResponseEnvelope(
        data={
            "id": str(snap.id),
            "competitor_id": str(snap.competitor_id),
            "data_source": snap.data_source,
            "limitations_note": snap.limitations_note,
            "page_title": snap.page_title,
            "meta_description": snap.meta_description,
            "content_topics": snap.content_topics_json,
            "structured_data_types": snap.structured_data_types_json,
            "response_time_ms": snap.response_time_ms,
            "heuristic_score": snap.heuristic_score,
            "indicators": snap.indicators_json,
        }
    )


@seo_router.get(
    "/websites/{website_id}/backlinks",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_backlinks_endpoint(
    website_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    sync_now: bool = Query(False),
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service_growth.get_or_sync_backlinks(
        db, ctx=ctx, website_id=website_id, sync_now=sync_now
    )
    if sync_now:
        await db.commit()
    res["items"] = [
        SeoBacklinkObservationDTO.model_validate(i).model_dump(mode="json") for i in res["items"]
    ]
    return StandardResponseEnvelope(data=res)


@seo_router.post(
    "/smo/analyze",
    response_model=StandardResponseEnvelope[list[SeoSocialOptimizationReportDTO]],
)
async def analyze_smo_endpoint(
    payload: SeoSocialOptimizationAnalyzeDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_SMO_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SeoSocialOptimizationReportDTO]]:
    rows = await service_growth.run_smo_analysis(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(
        data=[SeoSocialOptimizationReportDTO.model_validate(r) for r in rows]
    )


@seo_router.get(
    "/smo", response_model=StandardResponseEnvelope[list[SeoSocialOptimizationReportDTO]]
)
async def list_smo_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[SeoSocialOptimizationReportDTO]]:
    rows = await service_growth.list_smo_reports(db, ctx=ctx, business_id=business_id)
    return StandardResponseEnvelope(
        data=[SeoSocialOptimizationReportDTO.model_validate(r) for r in rows]
    )


@seo_router.post("/ai/optimize", response_model=StandardResponseEnvelope[dict[str, Any]])
async def ai_optimize_endpoint(
    payload: SeoAiOptimizeRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_AI_OPTIMIZE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service_growth.generate_seo_ai_optimization(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=data)


@seo_router.post(
    "/landing-page/analyze",
    response_model=StandardResponseEnvelope[LandingPageCroAnalyzeResponseDTO],
)
async def analyze_landing_page_endpoint(
    payload: LandingPageCroAnalyzeRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_AI_OPTIMIZE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LandingPageCroAnalyzeResponseDTO]:
    data = await service_growth.analyze_landing_page_cro(db, ctx=ctx, payload=payload)
    await db.commit()
    return StandardResponseEnvelope(data=LandingPageCroAnalyzeResponseDTO.model_validate(data))


@seo_router.get(
    "/recommendations",
    response_model=StandardResponseEnvelope[list[SeoRecommendationDTO]],
)
async def list_recommendations_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    website_id: uuid.UUID | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = Query(None),
) -> StandardResponseEnvelope[list[SeoRecommendationDTO]]:
    rows, meta = await service_core.list_recommendations(
        db,
        ctx=ctx,
        query=query,
        website_id=website_id,
        status_filter=status_filter,
        priority=priority,
    )
    return StandardResponseEnvelope(
        data=[SeoRecommendationDTO.model_validate(r) for r in rows], meta=meta
    )


@seo_router.patch(
    "/recommendations/{recommendation_id}",
    response_model=StandardResponseEnvelope[SeoRecommendationDTO],
)
async def update_recommendation_endpoint(
    recommendation_id: uuid.UUID,
    payload: SeoRecommendationUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.SEO_RECOMMENDATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SeoRecommendationDTO]:
    row = await service_core.update_recommendation(
        db, ctx=ctx, recommendation_id=recommendation_id, payload=payload
    )
    await db.commit()
    return StandardResponseEnvelope(data=SeoRecommendationDTO.model_validate(row))


@seo_router.post("/reports/export")
async def export_seo_report_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.SEO_REPORTS_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    template_key: str = Query("monthly_seo_performance"),
    export_format: str = Query("CSV"),
    website_id: uuid.UUID | None = Query(None),
) -> Response:
    """Reuses Prompt 34 BI Report Exporters (PDF/XLSX/CSV) for SEO & SMO reports."""
    from app.modules.analytics.exporters import generate_report_export

    dash = await service_growth.get_seo_dashboard(db, ctx=ctx, website_id=website_id)
    kpis = dash["kpis"]
    headers = ["Metric", "Value", "Availability"]
    rows = [
        ["Websites Monitored", kpis["websites_monitored"], "AVAILABLE"],
        ["Audits Completed", kpis["audits_completed"], "AVAILABLE"],
        [
            "Avg Site Health (Heuristic)",
            kpis["avg_site_health_score"] if kpis["avg_site_health_score"] is not None else "N/A",
            "AVAILABLE" if kpis["avg_site_health_score"] is not None else "NOT_SYNCHRONIZED",
        ],
        ["Critical Issues", kpis["critical_issues"], "AVAILABLE"],
        ["Resolved Recommendations", kpis["resolved_issues"], "AVAILABLE"],
        ["Keywords Tracked", kpis["keywords_tracked"], "AVAILABLE"],
        [
            "Search Impressions",
            kpis["search_impressions"] if kpis["search_impressions"] is not None else "Unavailable",
            kpis["search_availability_status"],
        ],
        [
            "Search Clicks",
            kpis["search_clicks"] if kpis["search_clicks"] is not None else "Unavailable",
            kpis["search_availability_status"],
        ],
        [
            "Organic Sessions (GA4)",
            kpis["organic_sessions"] if kpis["organic_sessions"] is not None else "Unavailable",
            kpis["ga4_availability_status"],
        ],
        [
            "Social Profile Health",
            kpis["social_profile_health_score"]
            if kpis["social_profile_health_score"] is not None
            else "Unavailable",
            kpis["social_availability_status"],
        ],
    ]
    fmt = export_format.strip().upper()
    if fmt not in ("PDF", "XLSX", "CSV"):
        fmt = "CSV"
    content, mime_type, ext, _checksum = generate_report_export(
        export_format=fmt,
        title=f"SEO & SMO Report ({template_key})",
        subtitle=f"Organization: {ctx.organization.name} | {dash['period']['start_date']} to {dash['period']['end_date']}",
        headers=headers,
        rows=rows,
    )
    # Also ensure Prompt 34 catalog templates remain seeded
    await reports_service.list_report_templates(db)
    await db.commit()
    return Response(
        content=content,
        media_type=mime_type,
        headers={"Content-Disposition": f'attachment; filename="seo-{template_key}.{ext}"'},
    )


# ── Platform Admin SEO Governance ─────────────────────────────────────────────


@admin_seo_router.get("/overview", response_model=StandardResponseEnvelope[dict[str, Any]])
async def admin_seo_overview_endpoint(
    _admin: Annotated[
        Any, Depends(require_platform_permission(PlatformPermission.SEO_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    org_ids = list(
        (await db.execute(select(Organization.id).where(Organization.deleted_at.is_(None))))
        .scalars()
        .all()
    )
    settings_rows: list[SeoSettings] = []
    providers: list[SeoBacklinkProviderConfig] = []
    schedules: list[SeoAuditSchedule] = []
    for org_id in org_ids:
        await bind_organization_context(db, org_id)
        settings_rows.extend(
            (await db.execute(select(SeoSettings).where(SeoSettings.organization_id == org_id)))
            .scalars()
            .all()
        )
        providers.extend(
            (
                await db.execute(
                    select(SeoBacklinkProviderConfig).where(
                        SeoBacklinkProviderConfig.organization_id == org_id
                    )
                )
            )
            .scalars()
            .all()
        )
        schedules.extend(
            (
                await db.execute(
                    select(SeoAuditSchedule).where(
                        SeoAuditSchedule.organization_id == org_id,
                        SeoAuditSchedule.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
    return StandardResponseEnvelope(
        data={
            "organizations_configured": len(settings_rows),
            "active_audit_schedules": sum(1 for s in schedules if s.is_active),
            "backlink_providers_configured": len([p for p in providers if p.is_enabled]),
            "settings_preview": [
                SeoSettingsDTO.model_validate(s).model_dump(mode="json") for s in settings_rows[:25]
            ],
            "providers": [
                {
                    "id": str(p.id),
                    "organization_id": str(p.organization_id),
                    "provider_key": p.provider_key,
                    "display_name": p.display_name,
                    "api_key_masked": p.api_key_masked,
                    "is_enabled": p.is_enabled,
                    "status": p.status,
                }
                for p in providers[:50]
            ],
        }
    )
