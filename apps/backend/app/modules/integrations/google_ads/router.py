"""
FastAPI REST API Router for Google Ads API v26 Integration.
Mounted under /api/v1/integrations/google-ads.
Reuses Prompt 17 OAuth 2.0 PKCE + AES-256-GCM TokenVault, enforces RBAC & Tenant RLS,
Idempotency-Key headers, spend-affecting confirmations, single-currency GAQL reporting,
and explicit HTTP 422 unsupported capability guards.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.integrations import services as int_services
from app.modules.integrations.google_ads import service
from app.modules.integrations.google_ads.schemas import (
    GoogleAdsAccountResponseDTO,
    GoogleAdsAdCreateRequestDTO,
    GoogleAdsAdGroupCreateRequestDTO,
    GoogleAdsAdGroupResponseDTO,
    GoogleAdsAdGroupUpdateRequestDTO,
    GoogleAdsAdResponseDTO,
    GoogleAdsBudgetCreateRequestDTO,
    GoogleAdsBudgetResponseDTO,
    GoogleAdsBudgetUpdateRequestDTO,
    GoogleAdsCampaignCreateRequestDTO,
    GoogleAdsCampaignResponseDTO,
    GoogleAdsCampaignUpdateRequestDTO,
    GoogleAdsConversionActionResponseDTO,
    GoogleAdsDiscoverRequestDTO,
    GoogleAdsKeywordCreateRequestDTO,
    GoogleAdsKeywordResponseDTO,
    GoogleAdsKeywordUpdateRequestDTO,
    GoogleAdsMappingCreateRequestDTO,
    GoogleAdsMappingResponseDTO,
    GoogleAdsOAuthAuthorizeRequestDTO,
    GoogleAdsOAuthCallbackRequestDTO,
    GoogleAdsReportQueryRequestDTO,
    GoogleAdsReportSummaryResponseDTO,
    GoogleAdsSpendConfirmationDTO,
    GoogleAdsStatusResponseDTO,
    GoogleAdsSyncCheckpointResponseDTO,
    GoogleAdsUnsupportedActionDTO,
)
from app.modules.integrations.google_ads.validators import (
    GOOGLE_ADS_DEFAULT_SCOPES,
    raise_unsupported_google_ads_operation,
)
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.schemas import (
    IntegrationConnectionResponseDTO,
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
    ProviderCapabilityDTO,
)

router = APIRouter(
    prefix="/integrations/google-ads",
    tags=["Google Ads API v26"],
)


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[GoogleAdsStatusResponseDTO],
    summary="Get Google Ads API v26 Connection & Project Access Tier Status",
)
async def get_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsStatusResponseDTO]:
    data = await service.get_google_ads_status(db, tenant_context)
    return StandardResponseEnvelope(data=GoogleAdsStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified Supported & Unsupported Google Ads Capabilities",
)
async def list_capabilities_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db, ProviderKey.GOOGLE_ADS.value, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── OAuth 2.0 PKCE ────────────────────────────────────────────────────────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate Google Ads OAuth 2.0 PKCE Handshake (adwords scope)",
)
async def initiate_oauth_endpoint(
    dto: GoogleAdsOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=dto.scopes or list(GOOGLE_ADS_DEFAULT_SCOPES),
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.GOOGLE_ADS.value,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Complete Google Ads OAuth Callback & Discover Customer / MCC Hierarchy",
)
async def oauth_callback_endpoint(
    dto: GoogleAdsOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.complete_google_ads_oauth_callback(
        db,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        login_customer_id=dto.login_customer_id,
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
                GoogleAdsAccountResponseDTO.model_validate(a).model_dump(mode="json")
                for a in res["accounts"]
            ],
        }
    )


# ── Account Discovery, MCC Hierarchy, Health & Mapping ────────────────────────


@router.post(
    "/discover",
    response_model=StandardResponseEnvelope[list[GoogleAdsAccountResponseDTO]],
    summary="Discover Accessible Customer & MCC Accounts via listAccessibleCustomers + GAQL",
)
async def discover_accounts_endpoint(
    dto: GoogleAdsDiscoverRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAdsAccountResponseDTO]]:
    items = await service.discover_accounts(
        db,
        connection_id=dto.connection_id,
        tenant_context=tenant_context,
        login_customer_id=dto.login_customer_id,
    )
    return StandardResponseEnvelope(
        data=[GoogleAdsAccountResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.get(
    "/accounts",
    response_model=StandardResponseEnvelope[list[GoogleAdsAccountResponseDTO]],
    summary="List Connected Google Ads Customer & MCC Accounts",
)
async def list_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAdsAccountResponseDTO]]:
    items = await service.list_accounts(db, tenant_context)
    return StandardResponseEnvelope(
        data=[GoogleAdsAccountResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.get(
    "/accounts/{account_db_id}/health",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Check Google Ads Account Authorization, Access Tier & Suspension Status",
)
async def account_health_endpoint(
    account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.check_account_health(
        db, account_db_id=account_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=data)


@router.post(
    "/accounts/{account_db_id}/disconnect",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Disconnect Google Ads Account & Revoke OAuth Tokens",
)
async def disconnect_account_endpoint(
    account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.disconnect_account(
        db, account_db_id=account_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=data)


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[GoogleAdsMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map Google Ads Customer Account to SocionAI Business & Branch",
)
async def create_mapping_endpoint(
    dto: GoogleAdsMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsMappingResponseDTO]:
    mapping = await service.create_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GoogleAdsMappingResponseDTO.model_validate(mapping))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[GoogleAdsMappingResponseDTO]],
    summary="List Google Ads Account <-> Business Mappings",
)
async def list_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAdsMappingResponseDTO]]:
    items = await service.list_mappings(db, tenant_context)
    return StandardResponseEnvelope(
        data=[GoogleAdsMappingResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


# ── Budgets & Spend Safety ────────────────────────────────────────────────────


@router.post(
    "/budgets",
    response_model=StandardResponseEnvelope[GoogleAdsBudgetResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Google Ads Micros Campaign Budget (Spend Confirmation Required)",
)
async def create_budget_endpoint(
    dto: GoogleAdsBudgetCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsBudgetResponseDTO]:
    b = await service.create_budget(db, dto, tenant_context)
    return StandardResponseEnvelope(data=service.serialize_budget_dto(b))


@router.get(
    "/budgets",
    response_model=StandardResponseEnvelope[list[GoogleAdsBudgetResponseDTO]],
    summary="List Configured Google Ads Budgets (Micros & Currency)",
)
async def list_budgets_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    account_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAdsBudgetResponseDTO]]:
    items = await service.list_budgets(db, tenant_context, account_db_id=account_db_id)
    return StandardResponseEnvelope(
        data=[service.serialize_budget_dto(i) for i in items],
        meta={"total": len(items)},
    )


@router.patch(
    "/budgets/{budget_db_id}",
    response_model=StandardResponseEnvelope[GoogleAdsBudgetResponseDTO],
    summary="Update Campaign Budget (Explicit Confirmation Required on Increases)",
)
async def update_budget_endpoint(
    budget_db_id: uuid.UUID,
    dto: GoogleAdsBudgetUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsBudgetResponseDTO]:
    b = await service.update_budget(
        db, budget_db_id=budget_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=service.serialize_budget_dto(b))


# ── Campaigns & Approval Workflows ────────────────────────────────────────────


@router.post(
    "/campaigns",
    response_model=StandardResponseEnvelope[GoogleAdsCampaignResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Google Ads Campaign (Defaults PAUSED; Requires Spend Confirmation to Activate)",
)
async def create_campaign_endpoint(
    dto: GoogleAdsCampaignCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[GoogleAdsCampaignResponseDTO]:
    camp = await service.create_campaign(db, dto, tenant_context, idempotency_key=idempotency_key)
    return StandardResponseEnvelope(data=service.serialize_campaign_dto(camp))


@router.get(
    "/campaigns",
    response_model=StandardResponseEnvelope[list[GoogleAdsCampaignResponseDTO]],
    summary="List Google Ads Campaigns",
)
async def list_campaigns_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    account_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAdsCampaignResponseDTO]]:
    items = await service.list_campaigns(db, tenant_context, account_db_id=account_db_id)
    return StandardResponseEnvelope(
        data=[service.serialize_campaign_dto(i) for i in items],
        meta={"total": len(items)},
    )


@router.patch(
    "/campaigns/{campaign_db_id}",
    response_model=StandardResponseEnvelope[GoogleAdsCampaignResponseDTO],
    summary="Update Google Ads Campaign Settings, Bidding or Budget",
)
async def update_campaign_endpoint(
    campaign_db_id: uuid.UUID,
    dto: GoogleAdsCampaignUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsCampaignResponseDTO]:
    camp = await service.update_campaign(
        db, campaign_db_id=campaign_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=service.serialize_campaign_dto(camp))


@router.post(
    "/campaigns/{campaign_db_id}/approve",
    response_model=StandardResponseEnvelope[GoogleAdsCampaignResponseDTO],
    summary="Record SocionAI Campaign Budget Approval (Stays PAUSED Until Spend-Confirmed Activation)",
)
async def approve_campaign_endpoint(
    campaign_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsCampaignResponseDTO]:
    camp = await service.approve_campaign(
        db, campaign_db_id=campaign_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=service.serialize_campaign_dto(camp))


@router.post(
    "/campaigns/{campaign_db_id}/activate",
    response_model=StandardResponseEnvelope[GoogleAdsCampaignResponseDTO],
    summary="Activate Campaign (Requires Budgets Approve Role & confirm_spend_action=true)",
)
async def activate_campaign_endpoint(
    campaign_db_id: uuid.UUID,
    dto: GoogleAdsSpendConfirmationDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsCampaignResponseDTO]:
    camp = await service.activate_campaign(
        db, campaign_db_id=campaign_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=service.serialize_campaign_dto(camp))


@router.post(
    "/campaigns/{campaign_db_id}/pause",
    response_model=StandardResponseEnvelope[GoogleAdsCampaignResponseDTO],
    summary="Pause Active Google Ads Campaign",
)
async def pause_campaign_endpoint(
    campaign_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsCampaignResponseDTO]:
    camp = await service.pause_campaign(
        db, campaign_db_id=campaign_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=service.serialize_campaign_dto(camp))


# ── Ad Groups, Ads & Keywords ─────────────────────────────────────────────────


@router.post(
    "/ad-groups",
    response_model=StandardResponseEnvelope[GoogleAdsAdGroupResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Channel-Compatible Ad Group (or AssetGroup for PMax)",
)
async def create_ad_group_endpoint(
    dto: GoogleAdsAdGroupCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsAdGroupResponseDTO]:
    ag = await service.create_ad_group(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GoogleAdsAdGroupResponseDTO.model_validate(ag))


@router.get(
    "/ad-groups",
    response_model=StandardResponseEnvelope[list[GoogleAdsAdGroupResponseDTO]],
    summary="List Ad Groups",
)
async def list_ad_groups_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    campaign_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAdsAdGroupResponseDTO]]:
    items = await service.list_ad_groups(db, tenant_context, campaign_db_id=campaign_db_id)
    return StandardResponseEnvelope(
        data=[GoogleAdsAdGroupResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.patch(
    "/ad-groups/{ad_group_db_id}",
    response_model=StandardResponseEnvelope[GoogleAdsAdGroupResponseDTO],
    summary="Update or Pause/Resume Ad Group",
)
async def update_ad_group_endpoint(
    ad_group_db_id: uuid.UUID,
    dto: GoogleAdsAdGroupUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsAdGroupResponseDTO]:
    ag = await service.update_ad_group(
        db, ad_group_db_id=ad_group_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GoogleAdsAdGroupResponseDTO.model_validate(ag))


@router.post(
    "/ads",
    response_model=StandardResponseEnvelope[GoogleAdsAdResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Validated Responsive Search / Display / Video Ad (Enters PENDING_REVIEW)",
)
async def create_ad_endpoint(
    dto: GoogleAdsAdCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsAdResponseDTO]:
    ad = await service.create_ad(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GoogleAdsAdResponseDTO.model_validate(ad))


@router.get(
    "/ads",
    response_model=StandardResponseEnvelope[list[GoogleAdsAdResponseDTO]],
    summary="List Ads & Policy Review Statuses",
)
async def list_ads_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    campaign_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAdsAdResponseDTO]]:
    items = await service.list_ads(db, tenant_context, campaign_db_id=campaign_db_id)
    return StandardResponseEnvelope(
        data=[GoogleAdsAdResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/keywords",
    response_model=StandardResponseEnvelope[GoogleAdsKeywordResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Add Search Keyword (EXACT/PHRASE/BROAD) or Negative Keyword",
)
async def create_keyword_endpoint(
    dto: GoogleAdsKeywordCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsKeywordResponseDTO]:
    kw = await service.create_keyword(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GoogleAdsKeywordResponseDTO.model_validate(kw))


@router.get(
    "/keywords",
    response_model=StandardResponseEnvelope[list[GoogleAdsKeywordResponseDTO]],
    summary="List Keywords & Negative Keywords",
)
async def list_keywords_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    campaign_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAdsKeywordResponseDTO]]:
    items = await service.list_keywords(db, tenant_context, campaign_db_id=campaign_db_id)
    return StandardResponseEnvelope(
        data=[GoogleAdsKeywordResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.patch(
    "/keywords/{keyword_db_id}",
    response_model=StandardResponseEnvelope[GoogleAdsKeywordResponseDTO],
    summary="Pause, Enable, Remove or Update Keyword Match Type",
)
async def update_keyword_endpoint(
    keyword_db_id: uuid.UUID,
    dto: GoogleAdsKeywordUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsKeywordResponseDTO]:
    kw = await service.update_keyword(
        db, keyword_db_id=keyword_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GoogleAdsKeywordResponseDTO.model_validate(kw))


# ── Conversions, GAQL Reporting & Cross-Currency Safe Summary ─────────────────


@router.post(
    "/conversions/sync",
    response_model=StandardResponseEnvelope[list[GoogleAdsConversionActionResponseDTO]],
    summary="Discover Read-Only Conversion Actions via GAQL",
)
async def sync_conversions_endpoint(
    account_db_id: uuid.UUID = Query(...),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
    db: AsyncSession = Depends(get_db_session),
) -> StandardResponseEnvelope[list[GoogleAdsConversionActionResponseDTO]]:
    items = await service.sync_conversion_actions(
        db, account_db_id=account_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[GoogleAdsConversionActionResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.get(
    "/conversions",
    response_model=StandardResponseEnvelope[list[GoogleAdsConversionActionResponseDTO]],
    summary="List Discovered Read-Only Google Ads Conversion Actions",
)
async def list_conversions_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    account_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GoogleAdsConversionActionResponseDTO]]:
    items = await service.list_conversion_actions(db, tenant_context, account_db_id=account_db_id)
    return StandardResponseEnvelope(
        data=[GoogleAdsConversionActionResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/reports/query",
    response_model=StandardResponseEnvelope[GoogleAdsReportSummaryResponseDTO],
    summary="Execute Single-Currency GoogleAdsService GAQL Report with Period Comparison",
)
async def query_reports_endpoint(
    dto: GoogleAdsReportQueryRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GoogleAdsReportSummaryResponseDTO]:
    res = await service.query_performance_report(db, dto, tenant_context)
    return StandardResponseEnvelope(data=GoogleAdsReportSummaryResponseDTO(**res))


@router.get(
    "/reports/summary",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Currency-Grouped Cross-Campaign Spend & ROAS Summary",
)
async def cross_currency_summary_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_multi_currency_safe_summary(db, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.get(
    "/sync/checkpoints",
    response_model=StandardResponseEnvelope[list[GoogleAdsSyncCheckpointResponseDTO]],
    summary="List Google Ads Incremental Sync Checkpoints & Quota Consumption",
)
async def list_checkpoints_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GoogleAdsSyncCheckpointResponseDTO]]:
    items = await service.list_checkpoints(db, tenant_context)
    return StandardResponseEnvelope(
        data=[GoogleAdsSyncCheckpointResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/unsupported-actions",
    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    summary="Explicitly Reject Unsupported Google Ads Operations (HTTP 422)",
)
async def unsupported_action_endpoint(
    dto: GoogleAdsUnsupportedActionDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> None:
    _ = tenant_context
    raise_unsupported_google_ads_operation(dto.operation)
