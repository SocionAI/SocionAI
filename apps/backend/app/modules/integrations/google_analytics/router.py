"""
FastAPI Router for Google Analytics 4 (GA4) Data API v1beta & Admin API v1beta Integration.
Mounted under /api/v1/integrations/google-analytics.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.integrations import services as int_services
from app.modules.integrations.google_analytics import service
from app.modules.integrations.google_analytics.adapter import GoogleAnalyticsAdapter
from app.modules.integrations.google_analytics.models import GA4ReportCategory
from app.modules.integrations.google_analytics.schemas import (
    GA4AdminConfigMutateRequestDTO,
    GA4CustomReportExecuteRequestDTO,
    GA4CustomReportValidateRequestDTO,
    GA4MetricRecordResponseDTO,
    GA4RealtimeReportRequestDTO,
    GA4ReportDefinitionCreateRequestDTO,
    GA4ReportDefinitionResponseDTO,
    GA4StandardReportRequestDTO,
    GoogleAnalyticsAccountResponseDTO,
    GoogleAnalyticsDataStreamResponseDTO,
    GoogleAnalyticsDiscoverRequestDTO,
    GoogleAnalyticsMappingCreateRequestDTO,
    GoogleAnalyticsMappingResponseDTO,
    GoogleAnalyticsOAuthAuthorizeRequestDTO,
    GoogleAnalyticsOAuthCallbackRequestDTO,
    GoogleAnalyticsPropertyResponseDTO,
    GoogleAnalyticsStatusResponseDTO,
)
from app.modules.integrations.google_analytics.validators import GA4_DEFAULT_SCOPES
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.schemas import (
    IntegrationConnectionResponseDTO,
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
)

router = APIRouter(
    prefix="/integrations/google-analytics",
    tags=["Google Analytics 4 (GA4) Integration"],
)


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[GoogleAnalyticsStatusResponseDTO],
    summary="Get Google Analytics 4 Integration Status, Freshness & Quotas",
)
async def get_ga4_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAnalyticsStatusResponseDTO]:
    data = await service.get_ga4_status(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=GoogleAnalyticsStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Verified Supported & Unsupported GA4 Capabilities",
)
async def get_ga4_capabilities_endpoint() -> StandardResponseEnvelope[list[dict[str, Any]]]:
    caps = GoogleAnalyticsAdapter().get_capabilities(ProviderKey.GOOGLE_ANALYTICS.value)
    return StandardResponseEnvelope(
        data=[
            {
                "capability_key": c.capability_key,
                "display_name": c.display_name,
                "access_type": c.access_type,
                "api_availability": c.api_availability,
                "implementation_status": c.implementation_status,
                "is_supported": c.is_supported,
                "required_scopes": c.required_scopes,
                "limitations": c.limitations,
                "supported_account_types": c.supported_account_types,
            }
            for c in caps
        ],
        meta={"total": len(caps)},
    )


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate Google Analytics 4 OAuth 2.0 PKCE Handshake",
)
async def initiate_oauth_endpoint(
    dto: GoogleAnalyticsOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=dto.scopes or list(GA4_DEFAULT_SCOPES),
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.GOOGLE_ANALYTICS.value,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Complete GA4 OAuth Callback & Discover Accounts, Properties & Data Streams",
)
async def oauth_callback_endpoint(
    dto: GoogleAnalyticsOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.complete_google_analytics_oauth_callback(
        db,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        tenant_context=tenant_context,
    )
    conn = res["oauth"].get("connection")
    return StandardResponseEnvelope(
        data={
            "status": res["oauth"]["status"],
            "connection": (
                IntegrationConnectionResponseDTO.model_validate(conn).model_dump(mode="json")
                if conn is not None
                else None
            ),
            "accounts": [
                GoogleAnalyticsAccountResponseDTO.model_validate(a).model_dump(mode="json")
                for a in res.get("accounts", [])
            ],
            "properties": [
                GoogleAnalyticsPropertyResponseDTO.model_validate(p).model_dump(mode="json")
                for p in res.get("properties", [])
            ],
        }
    )


@router.post(
    "/discover",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Refresh GA4 Account & Property Discovery via Admin API v1beta",
)
async def discover_properties_endpoint(
    dto: GoogleAnalyticsDiscoverRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.discover_accounts_and_properties(
        db, connection_id=dto.connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data={
            "accounts": [
                GoogleAnalyticsAccountResponseDTO.model_validate(a).model_dump(mode="json")
                for a in res["accounts"]
            ],
            "properties": [
                GoogleAnalyticsPropertyResponseDTO.model_validate(p).model_dump(mode="json")
                for p in res["properties"]
            ],
        }
    )


@router.get(
    "/accounts",
    response_model=StandardResponseEnvelope[list[GoogleAnalyticsAccountResponseDTO]],
    summary="List Discovered GA4 Accounts",
)
async def list_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAnalyticsAccountResponseDTO]]:
    accounts = await service.list_accounts(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(
        data=[GoogleAnalyticsAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.get(
    "/properties",
    response_model=StandardResponseEnvelope[list[GoogleAnalyticsPropertyResponseDTO]],
    summary="List Connected GA4 Properties",
)
async def list_properties_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAnalyticsPropertyResponseDTO]]:
    props = await service.list_properties(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(
        data=[GoogleAnalyticsPropertyResponseDTO.model_validate(p) for p in props],
        meta={"total": len(props)},
    )


@router.get(
    "/properties/{property_db_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get GA4 Property Details, Data Streams & Admin Metadata",
)
async def get_property_detail_endpoint(
    property_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    prop, streams = await service.get_property_detail(
        db, property_db_id=property_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data={
            "property": GoogleAnalyticsPropertyResponseDTO.model_validate(prop).model_dump(
                mode="json"
            ),
            "data_streams": [
                GoogleAnalyticsDataStreamResponseDTO.model_validate(s).model_dump(mode="json")
                for s in streams
            ],
        }
    )


@router.get(
    "/properties/{property_db_id}/streams",
    response_model=StandardResponseEnvelope[list[GoogleAnalyticsDataStreamResponseDTO]],
    summary="List Discovered Web & App Data Streams for GA4 Property",
)
async def list_property_streams_endpoint(
    property_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAnalyticsDataStreamResponseDTO]]:
    _, streams = await service.get_property_detail(
        db, property_db_id=property_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[GoogleAnalyticsDataStreamResponseDTO.model_validate(s) for s in streams],
        meta={"total": len(streams)},
    )


@router.get(
    "/properties/{property_db_id}/admin-metadata",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Read-Only Admin API v1beta Metadata (Custom Dimensions/Metrics, Key Events, Ads Links)",
)
async def get_property_admin_metadata_endpoint(
    property_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    prop, streams = await service.get_property_detail(
        db, property_db_id=property_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data={
            "property_id": prop.property_id,
            "data_retention_event_ttl": prop.data_retention_event_ttl,
            "ecommerce_enabled": prop.ecommerce_enabled,
            "google_signals_active": prop.google_signals_active,
            "custom_dimensions": prop.custom_dimensions_json,
            "custom_metrics": prop.custom_metrics_json,
            "key_events": prop.key_events_json,
            "google_ads_links": prop.google_ads_links_json,
            "data_streams_count": len(streams),
            "admin_mutation_policy": "READ_ONLY_BY_DEFAULT",
        }
    )


@router.post(
    "/properties/{property_db_id}/admin-mutate",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Guarded Admin Configuration Mutation Gate (Requires analytics.edit + Confirmation)",
)
async def guard_admin_mutation_endpoint(
    property_db_id: uuid.UUID,
    dto: GA4AdminConfigMutateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.guard_admin_mutation_request(
        db, property_db_id=property_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/properties/{property_db_id}/disconnect",
    response_model=StandardResponseEnvelope[GoogleAnalyticsPropertyResponseDTO],
    summary="Disconnect GA4 Property Mapping & Sync",
)
async def disconnect_property_endpoint(
    property_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAnalyticsPropertyResponseDTO]:
    prop = await service.disconnect_property(
        db, property_db_id=property_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GoogleAnalyticsPropertyResponseDTO.model_validate(prop))


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[GoogleAnalyticsMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map GA4 Property to SocionAI Business, Branch, Website or App",
)
async def create_mapping_endpoint(
    dto: GoogleAnalyticsMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAnalyticsMappingResponseDTO]:
    mapping = await service.create_property_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GoogleAnalyticsMappingResponseDTO.model_validate(mapping))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[GoogleAnalyticsMappingResponseDTO]],
    summary="List GA4 Business & Branch Mappings",
)
async def list_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAnalyticsMappingResponseDTO]]:
    rows = await service.list_property_mappings(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(
        data=[GoogleAnalyticsMappingResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/reports/standard",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run Standard GA4 Historical Overview Report",
)
async def run_standard_report_endpoint(
    dto: GA4StandardReportRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_historical_report(
        db,
        property_db_id=dto.google_analytics_property_db_id,
        category=GA4ReportCategory.STANDARD.value,
        dimensions=dto.dimensions or ["date", "deviceCategory", "country"],
        metrics=dto.metrics
        or [
            "activeUsers",
            "newUsers",
            "sessions",
            "screenPageViews",
            "engagementRate",
            "averageSessionDuration",
            "keyEvents",
        ],
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
        row_limit=dto.row_limit,
        offset=dto.offset,
        persist_records=dto.persist_records,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/acquisition",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run GA4 Traffic & User Acquisition Report",
)
async def run_acquisition_report_endpoint(
    dto: GA4StandardReportRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_historical_report(
        db,
        property_db_id=dto.google_analytics_property_db_id,
        category=GA4ReportCategory.ACQUISITION.value,
        dimensions=dto.dimensions
        or [
            "sessionDefaultChannelGroup",
            "sessionSource",
            "sessionMedium",
            "sessionCampaignName",
            "firstUserSource",
            "firstUserMedium",
        ],
        metrics=dto.metrics
        or ["activeUsers", "newUsers", "sessions", "engagedSessions", "keyEvents"],
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
        row_limit=dto.row_limit,
        offset=dto.offset,
        persist_records=dto.persist_records,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/engagement",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run GA4 Engagement & User Behavior Report",
)
async def run_engagement_report_endpoint(
    dto: GA4StandardReportRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_historical_report(
        db,
        property_db_id=dto.google_analytics_property_db_id,
        category=GA4ReportCategory.ENGAGEMENT.value,
        dimensions=dto.dimensions
        or ["pagePath", "pageTitle", "landingPage", "deviceCategory", "country", "city"],
        metrics=dto.metrics
        or [
            "activeUsers",
            "totalUsers",
            "screenPageViews",
            "eventCount",
            "engagementRate",
            "userEngagementDuration",
            "engagedSessions",
            "screenPageViewsPerSession",
        ],
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
        row_limit=dto.row_limit,
        offset=dto.offset,
        persist_records=dto.persist_records,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/conversions",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run GA4 Key Events & Conversion Performance Report",
)
async def run_conversions_report_endpoint(
    dto: GA4StandardReportRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_historical_report(
        db,
        property_db_id=dto.google_analytics_property_db_id,
        category=GA4ReportCategory.CONVERSIONS.value,
        dimensions=dto.dimensions or ["eventName", "sessionDefaultChannelGroup"],
        metrics=dto.metrics or ["keyEvents", "eventCount", "eventValue", "sessionKeyEventRate"],
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
        row_limit=dto.row_limit,
        offset=dto.offset,
        persist_records=dto.persist_records,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/ecommerce",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run Conditional GA4 E-Commerce Product & Funnel Report",
)
async def run_ecommerce_report_endpoint(
    dto: GA4StandardReportRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_historical_report(
        db,
        property_db_id=dto.google_analytics_property_db_id,
        category=GA4ReportCategory.ECOMMERCE.value,
        dimensions=dto.dimensions or ["itemName", "itemCategory"],
        metrics=dto.metrics
        or ["itemsViewed", "itemsAddedToCart", "itemsCheckedOut", "itemsPurchased", "itemRevenue"],
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
        row_limit=dto.row_limit,
        offset=dto.offset,
        persist_records=dto.persist_records,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/realtime",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run GA4 Realtime Data API Report (Trailing 30m Only)",
)
async def run_realtime_report_endpoint(
    dto: GA4RealtimeReportRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_realtime_report(db, dto, tenant_context)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/custom/validate",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Validate GA4 Custom Dimensions & Metrics via checkCompatibility",
)
async def validate_custom_report_endpoint(
    dto: GA4CustomReportValidateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.validate_custom_report_query(db, dto, tenant_context)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/custom/execute",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Execute Compatibility-Verified Custom GA4 Report",
)
async def execute_custom_report_endpoint(
    dto: GA4CustomReportExecuteRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_historical_report(
        db,
        property_db_id=dto.google_analytics_property_db_id,
        category=GA4ReportCategory.CUSTOM.value,
        dimensions=dto.dimensions,
        metrics=dto.metrics,
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
        dimension_filter=dto.dimension_filter.model_dump() if dto.dimension_filter else None,
        order_bys=[o.model_dump() for o in dto.order_bys],
        row_limit=dto.row_limit,
        offset=dto.offset,
        persist_records=dto.persist_records,
        report_definition_db_id=dto.report_definition_db_id,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/reports/definitions",
    response_model=StandardResponseEnvelope[GA4ReportDefinitionResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Save Reusable GA4 Custom Report Definition",
)
async def create_report_definition_endpoint(
    dto: GA4ReportDefinitionCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GA4ReportDefinitionResponseDTO]:
    rep_def = await service.create_report_definition(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GA4ReportDefinitionResponseDTO.model_validate(rep_def))


@router.get(
    "/reports/definitions",
    response_model=StandardResponseEnvelope[list[GA4ReportDefinitionResponseDTO]],
    summary="List Saved GA4 Report Definitions",
)
async def list_report_definitions_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    property_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GA4ReportDefinitionResponseDTO]]:
    rows = await service.list_report_definitions(
        db, tenant_context=tenant_context, property_db_id=property_db_id
    )
    return StandardResponseEnvelope(
        data=[GA4ReportDefinitionResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/reports/google-ads-attribution",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Cross-Provider Linked Google Ads + GA4 Paid Traffic Comparison (No Double-Counting)",
)
async def get_google_ads_attribution_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    property_db_id: uuid.UUID = Query(...),
    start_date: str = Query(..., min_length=10, max_length=10),
    end_date: str = Query(..., min_length=10, max_length=10),
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.get_google_ads_attribution_comparison(
        db,
        property_db_id=property_db_id,
        start_date=start_date,
        end_date=end_date,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/cross-platform-summary",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Cross-Platform SocionAI Normalized Analytics Summary (All 10 Providers)",
)
async def get_cross_platform_summary_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    limit_per_provider: int = Query(default=10, ge=1, le=50),
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.get_cross_platform_summary(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        limit_per_provider=limit_per_provider,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/properties/{property_db_id}/sync",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Synchronize GA4 Historical Metrics & Freshness Checkpoint",
)
async def sync_property_endpoint(
    property_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.sync_property(
        db, property_db_id=property_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/freshness",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get GA4 Freshness, Thresholding & Quota Status",
)
async def get_freshness_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_ga4_status(db, tenant_context=tenant_context)
    props = await service.list_properties(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(
        data={
            "freshness_notice": data["freshness_notice"],
            "quota_policy": data["quota_policy"],
            "properties": [
                {
                    "property_id": p.property_id,
                    "display_name": p.display_name,
                    "time_zone": p.time_zone,
                    "currency_code": p.currency_code,
                    "access_status": p.access_status,
                    "has_insufficient_permissions": p.has_insufficient_permissions,
                    "ecommerce_enabled": p.ecommerce_enabled,
                    "google_signals_active": p.google_signals_active,
                    "last_synced_at": p.last_synced_at.isoformat() if p.last_synced_at else None,
                    "last_data_freshness_at": p.last_data_freshness_at.isoformat()
                    if p.last_data_freshness_at
                    else None,
                    "freshness_lag_hours": p.freshness_lag_hours,
                }
                for p in props
            ],
        }
    )


@router.get(
    "/records",
    response_model=StandardResponseEnvelope[list[GA4MetricRecordResponseDTO]],
    summary="List Persisted Normalized GA4 Metric Records",
)
async def list_records_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    property_db_id: uuid.UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> StandardResponseEnvelope[list[GA4MetricRecordResponseDTO]]:
    rows = await service.list_metric_records(
        db,
        tenant_context=tenant_context,
        property_db_id=property_db_id,
        category=category,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[
            GA4MetricRecordResponseDTO(
                id=r.id,
                organization_id=r.organization_id,
                google_analytics_property_db_id=r.google_analytics_property_db_id,
                business_id=r.business_id,
                location_id=r.location_id,
                provider_key=r.provider_key,
                property_id=r.property_id,
                report_category=r.report_category,
                metric_name=r.metric_name,
                metric_value=str(r.metric_value),
                dimensions_json=r.dimensions_json,
                reporting_period_start=r.reporting_period_start,
                reporting_period_end=r.reporting_period_end,
                is_realtime=r.is_realtime,
                currency_code=r.currency_code,
                data_source=r.data_source,
                retrieved_at=r.retrieved_at,
                freshness_note=r.freshness_note,
                is_thresholded=r.is_thresholded,
            )
            for r in rows
        ],
        meta={"total": len(rows)},
    )


@router.get(
    "/exports/csv",
    summary="Export Stored GA4 Metric Records as CSV (Formula-Injection Safe)",
)
async def export_csv_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    property_db_id: uuid.UUID | None = Query(default=None),
) -> Response:
    csv_body = await service.export_metrics_csv(
        db, tenant_context=tenant_context, property_db_id=property_db_id
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="socionai-ga4-metrics.csv"'},
    )
