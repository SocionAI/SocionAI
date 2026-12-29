"""
RESTful Endpoints for External Platform Integration Catalogue, OAuth 2.0 Flows,
Connection Lifecycle, External Account Discovery & Mapping, Webhooks & Sync.
Mounted under /api/v1/integrations.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import (
    TenantContext,
    get_current_tenant_context,
    require_platform_admin,
    require_platform_permission,
)
from app.modules.identity.models import User
from app.modules.integrations import services, setup_service
from app.modules.integrations.schemas import (
    AccountMapRequestDTO,
    BusinessIntegrationMappingResponseDTO,
    ConnectionStatusResponseDTO,
    DisconnectRequestDTO,
    ExternalAccountResponseDTO,
    HealthCheckResponseDTO,
    IntegrationAuditLogResponseDTO,
    IntegrationConnectionResponseDTO,
    KeyRotationRequestDTO,
    KeyRotationResponseDTO,
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
    OAuthCallbackRequestDTO,
    OAuthCallbackResultDTO,
    ProviderCapabilityDTO,
    ProviderDetailDTO,
    ProviderSummaryDTO,
    ReconnectRequestDTO,
    SyncJobResponseDTO,
    SyncTriggerRequestDTO,
    UnifiedCalendarItemDTO,
    WebhookEventResponseDTO,
    WebhookIngestResponseDTO,
    WebhookSubscriptionCreateDTO,
    WebhookSubscriptionResponseDTO,
)

router = APIRouter(prefix="/integrations", tags=["External Platform Integrations & OAuth"])


# ── Provider Catalogue & Capability Endpoints ────────────────────────────────


@router.get(
    "/providers",
    response_model=StandardResponseEnvelope[list[ProviderSummaryDTO]],
    summary="List Integration Providers",
)
async def list_providers_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    category: str | None = Query(default=None),
    active_only: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderSummaryDTO]]:
    providers = await services.list_providers(db, category=category, active_only=active_only)
    return StandardResponseEnvelope(
        data=[ProviderSummaryDTO.model_validate(p) for p in providers],
        meta={"total": len(providers)},
    )


@router.post(
    "/providers/seed",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Seed Default 10-Provider Integration Catalogue (Platform Admin)",
)
async def seed_providers_endpoint(
    admin_user: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    providers = await services.seed_default_integration_catalogue(db)
    return StandardResponseEnvelope(
        data={
            "status": "Integration provider catalogue seeded",
            "seeded_count": len(providers),
            "actor_id": str(admin_user.id),
        }
    )


@router.get(
    "/providers/{provider_id}",
    response_model=StandardResponseEnvelope[ProviderDetailDTO],
    summary="Get Integration Provider Details",
)
async def get_provider_endpoint(
    provider_id: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ProviderDetailDTO]:
    provider = await services.resolve_provider(db, provider_id, with_capabilities=True)
    return StandardResponseEnvelope(data=ProviderDetailDTO.model_validate(provider))


@router.get(
    "/providers/{provider_id}/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Provider Capabilities",
)
async def list_provider_capabilities_endpoint(
    provider_id: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await services.list_provider_capabilities(
        db, provider_id, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── OAuth 2.0 + PKCE Authorization Endpoints ─────────────────────────────────


@router.post(
    "/providers/{provider_id}/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Initiate OAuth 2.0 Authorization Flow",
)
async def initiate_oauth_endpoint(
    provider_id: str,
    dto: OAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    res = await services.initiate_oauth_authorization(
        db,
        provider_id_or_key=provider_id,
        dto=dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.get(
    "/oauth/callback/{provider_id}",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Handle OAuth Callback & Establish Connection",
)
async def oauth_callback_endpoint(
    provider_id: str,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    state: str = Query(..., min_length=10),
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    redirect_uri: str | None = Query(default=None),
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    result = await services.handle_oauth_callback(
        db,
        provider_id_or_key=provider_id,
        state=state,
        code=code,
        error=error,
        error_description=error_description,
        redirect_uri=redirect_uri,
        tenant_context=tenant_context,
    )
    conn_dto = (
        IntegrationConnectionResponseDTO.model_validate(result["connection"])
        if result["connection"]
        else None
    )
    return StandardResponseEnvelope(
        data=OAuthCallbackResultDTO(
            status=result["status"],
            connection=conn_dto,
            provider_key=result["provider_key"],
            granted_scopes=result["granted_scopes"],
            missing_recommended_scopes=result["missing_recommended_scopes"],
            discovered_accounts_count=result["discovered_accounts_count"],
            message=result["message"],
        )
    )


@router.post(
    "/oauth/callback/{provider_id}",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete OAuth Authorization With a Protected JSON Body",
)
async def oauth_callback_post_endpoint(
    provider_id: str,
    dto: OAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    return await oauth_callback_endpoint(
        provider_id=provider_id,
        tenant_context=tenant_context,
        db=db,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
    )


# ── Connection Lifecycle & Health Endpoints ───────────────────────────────────


@router.get(
    "/connections",
    response_model=StandardResponseEnvelope[list[IntegrationConnectionResponseDTO]],
    summary="List Organization Integration Connections",
)
async def list_connections_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    provider_key: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[IntegrationConnectionResponseDTO]]:
    conns = await services.list_connections(
        db,
        tenant_context,
        business_id=business_id,
        provider_key=provider_key,
        status_filter=status_filter,
    )
    return StandardResponseEnvelope(
        data=[IntegrationConnectionResponseDTO.model_validate(c) for c in conns],
        meta={"total": len(conns)},
    )


@router.get(
    "/connections/{connection_id}",
    response_model=StandardResponseEnvelope[IntegrationConnectionResponseDTO],
    summary="Get Integration Connection Details",
)
async def get_connection_endpoint(
    connection_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IntegrationConnectionResponseDTO]:
    conn = await services.get_connection(db, connection_id, tenant_context)
    return StandardResponseEnvelope(data=IntegrationConnectionResponseDTO.model_validate(conn))


@router.post(
    "/connections/{connection_id}/reconnect",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Reconnect or Refresh Integration Connection",
)
async def reconnect_connection_endpoint(
    connection_id: uuid.UUID,
    dto: ReconnectRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await services.reconnect_connection(
        db, connection_id=connection_id, dto=dto, tenant_context=tenant_context
    )
    if res["mode"] == "token_refreshed":
        return StandardResponseEnvelope(
            data={
                "mode": "token_refreshed",
                "connection": IntegrationConnectionResponseDTO.model_validate(
                    res["connection"]
                ).model_dump(mode="json"),
            }
        )
    return StandardResponseEnvelope(
        data={
            "mode": "oauth_reauthorize",
            "oauth": OAuthAuthorizeResponseDTO(**res["oauth"]).model_dump(mode="json"),
        }
    )


@router.post(
    "/connections/{connection_id}/disconnect",
    response_model=StandardResponseEnvelope[IntegrationConnectionResponseDTO],
    summary="Disconnect Integration & Revoke Credentials",
)
async def disconnect_connection_endpoint(
    connection_id: uuid.UUID,
    dto: DisconnectRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IntegrationConnectionResponseDTO]:
    conn = await services.disconnect_connection(
        db, connection_id=connection_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=IntegrationConnectionResponseDTO.model_validate(conn))


@router.get(
    "/connections/{connection_id}/status",
    response_model=StandardResponseEnvelope[ConnectionStatusResponseDTO],
    summary="Get Integration Connection Status",
)
async def get_connection_status_endpoint(
    connection_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ConnectionStatusResponseDTO]:
    status_data = await services.get_connection_status(
        db, connection_id=connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=ConnectionStatusResponseDTO(**status_data))


@router.post(
    "/connections/{connection_id}/health-check",
    response_model=StandardResponseEnvelope[HealthCheckResponseDTO],
    summary="Run Connection Health Check",
)
async def connection_health_check_endpoint(
    connection_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[HealthCheckResponseDTO]:
    res = await services.run_connection_health_check(
        db, connection_id=connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=HealthCheckResponseDTO(**res))


# ── External Account Discovery & Mapping Endpoints ────────────────────────────


@router.get(
    "/connections/{connection_id}/accounts",
    response_model=StandardResponseEnvelope[list[ExternalAccountResponseDTO]],
    summary="List Discovered External Accounts",
)
async def list_connection_accounts_endpoint(
    connection_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ExternalAccountResponseDTO]]:
    accounts = await services.list_connection_accounts(
        db, connection_id=connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[ExternalAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.post(
    "/connections/{connection_id}/accounts/discover",
    response_model=StandardResponseEnvelope[list[ExternalAccountResponseDTO]],
    summary="Refresh Discovered External Accounts",
)
async def discover_connection_accounts_endpoint(
    connection_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ExternalAccountResponseDTO]]:
    accounts = await services.discover_connection_accounts(
        db, connection_id=connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[ExternalAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.post(
    "/connections/{connection_id}/accounts/{account_id}/map",
    response_model=StandardResponseEnvelope[BusinessIntegrationMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map External Account to SocionAI Business or Branch",
)
async def map_external_account_endpoint(
    connection_id: uuid.UUID,
    account_id: uuid.UUID,
    dto: AccountMapRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessIntegrationMappingResponseDTO]:
    mapping = await services.map_external_account(
        db,
        connection_id=connection_id,
        account_id=account_id,
        dto=dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(
        data=BusinessIntegrationMappingResponseDTO.model_validate(mapping)
    )


@router.delete(
    "/connections/{connection_id}/accounts/{account_id}/map",
    response_model=StandardResponseEnvelope[dict[str, int]],
    summary="Remove External Account Business/Branch Mapping",
)
async def unmap_external_account_endpoint(
    connection_id: uuid.UUID,
    account_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, int]]:
    count = await services.unmap_external_account(
        db,
        connection_id=connection_id,
        account_id=account_id,
        tenant_context=tenant_context,
        business_id=business_id,
        location_id=location_id,
    )
    return StandardResponseEnvelope(data={"unmapped_count": count})


# ── Synchronization Endpoints ─────────────────────────────────────────────────


@router.post(
    "/connections/{connection_id}/sync",
    response_model=StandardResponseEnvelope[SyncJobResponseDTO],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger Connection Synchronization Job",
)
async def trigger_sync_endpoint(
    connection_id: uuid.UUID,
    dto: SyncTriggerRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SyncJobResponseDTO]:
    job = await services.trigger_connection_sync(
        db, connection_id=connection_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=SyncJobResponseDTO.model_validate(job))


@router.get(
    "/connections/{connection_id}/sync-history",
    response_model=StandardResponseEnvelope[list[SyncJobResponseDTO]],
    summary="List Synchronization Job History",
)
async def list_sync_history_endpoint(
    connection_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[SyncJobResponseDTO]]:
    jobs = await services.list_sync_history(
        db, connection_id=connection_id, tenant_context=tenant_context, limit=limit
    )
    return StandardResponseEnvelope(
        data=[SyncJobResponseDTO.model_validate(j) for j in jobs],
        meta={"total": len(jobs)},
    )


# ── Webhook Management & Ingress Endpoints ────────────────────────────────────


@router.post(
    "/webhooks/{provider_id}/subscriptions",
    response_model=StandardResponseEnvelope[WebhookSubscriptionResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Register Tenant Webhook Subscription",
)
async def create_webhook_subscription_endpoint(
    provider_id: str,
    dto: WebhookSubscriptionCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WebhookSubscriptionResponseDTO]:
    sub = await services.create_webhook_subscription(
        db, provider_id_or_key=provider_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WebhookSubscriptionResponseDTO.model_validate(sub))


@router.get(
    "/webhooks/{provider_id}",
    response_class=PlainTextResponse,
    summary="Provider Webhook Verification Handshake",
)
async def webhook_challenge_endpoint(
    provider_id: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
    hub_topic: str | None = Query(default=None, alias="hub.topic"),
) -> PlainTextResponse:
    challenge = await services.verify_webhook_challenge(
        db,
        provider_id_or_key=provider_id,
        hub_mode=hub_mode,
        hub_verify_token=hub_verify_token,
        hub_challenge=hub_challenge,
        hub_topic=hub_topic,
    )
    return PlainTextResponse(content=challenge, status_code=status.HTTP_200_OK)


@router.post(
    "/webhooks/{provider_id}",
    response_model=StandardResponseEnvelope[WebhookIngestResponseDTO],
    summary="Ingest Verified Provider Webhook Event",
)
async def ingest_webhook_endpoint(
    provider_id: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WebhookIngestResponseDTO]:
    payload_bytes = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    res = await services.ingest_provider_webhook(
        db,
        provider_id_or_key=provider_id,
        payload_bytes=payload_bytes,
        headers=headers,
    )
    return StandardResponseEnvelope(data=WebhookIngestResponseDTO(**res))


@router.get(
    "/webhooks/{provider_id}/events",
    response_model=StandardResponseEnvelope[list[WebhookEventResponseDTO]],
    summary="List Tenant Webhook Events",
)
async def list_webhook_events_endpoint(
    provider_id: str,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[WebhookEventResponseDTO]]:
    events = await services.list_webhook_events(
        db, provider_id_or_key=provider_id, tenant_context=tenant_context, limit=limit
    )
    return StandardResponseEnvelope(
        data=[WebhookEventResponseDTO.model_validate(e) for e in events],
        meta={"total": len(events)},
    )


# ── Vault Rotation & Audit Log Endpoints ──────────────────────────────────────


@router.post(
    "/vault/rotate-key",
    response_model=StandardResponseEnvelope[KeyRotationResponseDTO],
    summary="Rotate Token Vault Encryption Key for Organization",
)
async def rotate_vault_key_endpoint(
    dto: KeyRotationRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[KeyRotationResponseDTO]:
    res = await services.rotate_org_vault_keys(db, tenant_context=tenant_context, force=dto.force)
    return StandardResponseEnvelope(data=KeyRotationResponseDTO(**res))


@router.get(
    "/audit-logs",
    response_model=StandardResponseEnvelope[list[IntegrationAuditLogResponseDTO]],
    summary="List Redacted Integration Audit Logs",
)
async def list_integration_audit_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[IntegrationAuditLogResponseDTO]]:
    logs = await services.list_integration_audit_logs(
        db,
        tenant_context=tenant_context,
        connection_id=connection_id,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[IntegrationAuditLogResponseDTO.model_validate(item) for item in logs],
        meta={"total": len(logs), "limit": limit, "offset": offset},
    )


@router.get(
    "/calendar",
    response_model=StandardResponseEnvelope[list[UnifiedCalendarItemDTO]],
    summary="List Unified Multi-Platform Content Calendar (GBP, Meta, LinkedIn, X, YouTube)",
)
async def list_unified_calendar_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    platform: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    start_at: datetime | None = Query(default=None),
    end_at: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[list[UnifiedCalendarItemDTO]]:
    items = await services.list_unified_content_calendar(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        platform=platform,
        status_filter=status_filter,
        start_at=start_at,
        end_at=end_at,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[UnifiedCalendarItemDTO(**item) for item in items],
        meta={"total": len(items)},
    )


@router.get(
    "/overview",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Centralized Organization Social Account & Integration Center Overview",
)
async def get_integrations_overview_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await services.get_connections_overview(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=data)


@router.get(
    "/admin/overview",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Platform Admin Sanitized Integration Fleet Overview",
)
async def get_admin_integrations_overview_endpoint(
    _: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await services.get_admin_integrations_summary(db)
    return StandardResponseEnvelope(data=data)


@router.get(
    "/setup-readiness",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Customer Workspace Setup & Service Connections Readiness",
)
async def get_workspace_setup_readiness_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await setup_service.get_workspace_setup_readiness(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=data)


@router.get(
    "/admin/service-connections",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Platform Service Vault & OAuth App Configurations",
)
async def list_platform_service_connections_endpoint(
    _: Annotated[
        User,
        Depends(require_platform_permission(PlatformPermission.INTEGRATIONS_ADMIN_READ.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    data = await setup_service.list_platform_service_connections(db)
    return StandardResponseEnvelope(data=data)


@router.put(
    "/admin/service-connections/{service_key}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Update Platform Service Configuration & Encrypted Secrets (AES-256-GCM)",
)
async def update_platform_service_connection_endpoint(
    service_key: str,
    dto: setup_service.PlatformServiceConnectionUpdateRequest,
    actor: Annotated[
        User,
        Depends(require_platform_permission(PlatformPermission.CONFIG_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await setup_service.upsert_platform_service_connection(
        db, service_key=service_key, dto=dto, actor=actor
    )
    return StandardResponseEnvelope(data=data)


@router.post(
    "/admin/service-connections/{service_key}/test",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Validate & Test Platform Service Connection Readiness",
)
async def test_platform_service_connection_endpoint(
    service_key: str,
    actor: Annotated[
        User,
        Depends(require_platform_permission(PlatformPermission.CONFIG_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await setup_service.test_platform_service_connection(
        db, service_key=service_key, actor=actor
    )
    return StandardResponseEnvelope(data=data)
