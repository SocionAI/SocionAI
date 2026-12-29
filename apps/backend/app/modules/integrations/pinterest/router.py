"""
RESTful Endpoints for Pinterest API v5 Integration.
Mounted under /api/v1/integrations/pinterest.
Reuses existing OAuth/Vault/Sync framework, enforces Tenant RLS + RBAC,
idempotency keys, confirmed deletions, and explicit unsupported operation guards.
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
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.pinterest import service
from app.modules.integrations.pinterest.schemas import (
    PinterestAccountResponseDTO,
    PinterestAnalyticsQueryRequestDTO,
    PinterestAnalyticsQueryResultDTO,
    PinterestAnalyticsRecordResponseDTO,
    PinterestBoardCreateRequestDTO,
    PinterestBoardResponseDTO,
    PinterestBoardUpdateRequestDTO,
    PinterestDiscoverRequestDTO,
    PinterestMappingCreateRequestDTO,
    PinterestMappingResponseDTO,
    PinterestMediaCompleteRequestDTO,
    PinterestMediaPresignRequestDTO,
    PinterestMediaPresignResponseDTO,
    PinterestMediaUploadResponseDTO,
    PinterestOAuthAuthorizeRequestDTO,
    PinterestOAuthCallbackRequestDTO,
    PinterestPinCreateRequestDTO,
    PinterestPinResponseDTO,
    PinterestPinScheduleRequestDTO,
    PinterestPinUpdateRequestDTO,
    PinterestStatusResponseDTO,
    PinterestSyncLogResponseDTO,
    PinterestSyncRequestDTO,
    PinterestUnsupportedActionRequestDTO,
)
from app.modules.integrations.pinterest.validators import (
    PINTEREST_DEFAULT_OAUTH_SCOPES,
    raise_unsupported_pinterest_operation,
)
from app.modules.integrations.schemas import (
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
    OAuthCallbackResultDTO,
    ProviderCapabilityDTO,
)

router = APIRouter(
    prefix="/integrations/pinterest",
    tags=["Pinterest"],
)


# ── Status & Capability Matrix ────────────────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[PinterestStatusResponseDTO],
    summary="Get Pinterest Integration Status & Access Tier Summary",
)
async def get_pinterest_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestStatusResponseDTO]:
    data = await service.get_pinterest_status(db, tenant_context)
    return StandardResponseEnvelope(data=PinterestStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified Pinterest API v5 Capabilities",
)
async def list_pinterest_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db, ProviderKey.PINTEREST.value, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── Pinterest OAuth 2.0 (Authorization Code + PKCE) ───────────────────────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate Pinterest OAuth 2.0 Authorization (Authorization Code + PKCE)",
)
async def initiate_pinterest_oauth_endpoint(
    dto: PinterestOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    scopes = list(dto.scopes) if dto.scopes else list(PINTEREST_DEFAULT_OAUTH_SCOPES)
    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=scopes,
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.PINTEREST.value,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete Pinterest OAuth Callback & Auto-Discover Account",
)
async def complete_pinterest_oauth_callback_endpoint(
    dto: PinterestOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.PINTEREST.value,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
        tenant_context=tenant_context,
    )
    conn = res.get("connection")
    if conn is not None:
        await service.discover_pinterest_accounts(db, tenant_context, connection_id=conn.id)
    return StandardResponseEnvelope(data=OAuthCallbackResultDTO(**res))


# ── Account Discovery, Health & Disconnect ────────────────────────────────────


@router.post(
    "/discover",
    response_model=StandardResponseEnvelope[list[PinterestAccountResponseDTO]],
    summary="Discover Pinterest Accounts via Connected OAuth Token",
)
async def discover_pinterest_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: PinterestDiscoverRequestDTO | None = None,
) -> StandardResponseEnvelope[list[PinterestAccountResponseDTO]]:
    rows = await service.discover_pinterest_accounts(
        db,
        tenant_context,
        connection_id=dto.connection_id if dto else None,
        include_health_check=dto.include_health_check if dto else True,
    )
    return StandardResponseEnvelope(
        data=[PinterestAccountResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/accounts",
    response_model=StandardResponseEnvelope[list[PinterestAccountResponseDTO]],
    summary="List Connected Pinterest Accounts",
)
async def list_pinterest_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[PinterestAccountResponseDTO]]:
    rows = await service.list_pinterest_accounts(db, tenant_context, connection_id=connection_id)
    return StandardResponseEnvelope(
        data=[PinterestAccountResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/accounts/{account_db_id}",
    response_model=StandardResponseEnvelope[PinterestAccountResponseDTO],
    summary="Get Pinterest Account Detail",
)
async def get_pinterest_account_endpoint(
    account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestAccountResponseDTO]:
    row = await service.get_pinterest_account(db, account_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestAccountResponseDTO.model_validate(row))


@router.get(
    "/accounts/{account_db_id}/health",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Verify Pinterest Account Token & Scope Health",
)
async def check_pinterest_account_health_endpoint(
    account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.check_pinterest_account_health(db, account_db_id, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.post(
    "/accounts/{account_db_id}/disconnect",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Disconnect Pinterest Account & Revoke OAuth Token",
)
@router.delete(
    "/accounts/{account_db_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Disconnect Pinterest Account & Revoke OAuth Token",
)
async def disconnect_pinterest_account_endpoint(
    account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    confirm: bool = Query(default=True),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.disconnect_pinterest_account(
        db, account_db_id, tenant_context, confirm=confirm
    )
    return StandardResponseEnvelope(data=data)


# ── Business & Branch Mappings ────────────────────────────────────────────────


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[PinterestMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map Pinterest Account to SocionAI Business / Branch",
)
async def create_pinterest_mapping_endpoint(
    dto: PinterestMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[PinterestMappingResponseDTO]:
    row = await service.create_pinterest_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=PinterestMappingResponseDTO.model_validate(row),
        meta={"idempotency_key": idempotency_key},
    )


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[PinterestMappingResponseDTO]],
    summary="List Pinterest Account-to-Business Mappings",
)
async def list_pinterest_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    pinterest_account_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[PinterestMappingResponseDTO]]:
    rows = await service.list_pinterest_mappings(
        db,
        tenant_context,
        business_id=business_id,
        pinterest_account_db_id=pinterest_account_db_id,
    )
    return StandardResponseEnvelope(
        data=[PinterestMappingResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.delete(
    "/mappings/{mapping_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Remove Pinterest Account-to-Business Mapping",
)
async def delete_pinterest_mapping_endpoint(
    mapping_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.delete_pinterest_mapping(db, mapping_id, tenant_context)
    return StandardResponseEnvelope(data=data)


# ── Board Management ──────────────────────────────────────────────────────────


@router.post(
    "/boards/sync",
    response_model=StandardResponseEnvelope[list[PinterestBoardResponseDTO]],
    summary="Sync Pinterest Boards from API for Connected Account",
)
async def sync_pinterest_boards_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pinterest_account_db_id: uuid.UUID = Query(...),
) -> StandardResponseEnvelope[list[PinterestBoardResponseDTO]]:
    rows = await service.sync_pinterest_boards(db, pinterest_account_db_id, tenant_context)
    return StandardResponseEnvelope(
        data=[PinterestBoardResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/boards",
    response_model=StandardResponseEnvelope[list[PinterestBoardResponseDTO]],
    summary="List Pinterest Boards (cached from last sync)",
)
async def list_pinterest_boards_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pinterest_account_db_id: uuid.UUID | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    privacy: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[PinterestBoardResponseDTO]]:
    rows = await service.list_pinterest_boards(
        db,
        tenant_context,
        pinterest_account_db_id=pinterest_account_db_id,
        business_id=business_id,
        privacy=privacy,
    )
    return StandardResponseEnvelope(
        data=[PinterestBoardResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/boards/{board_db_id}",
    response_model=StandardResponseEnvelope[PinterestBoardResponseDTO],
    summary="Get Pinterest Board Detail",
)
async def get_pinterest_board_endpoint(
    board_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestBoardResponseDTO]:
    row = await service.get_pinterest_board(db, board_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestBoardResponseDTO.model_validate(row))


@router.post(
    "/boards",
    response_model=StandardResponseEnvelope[PinterestBoardResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create a New Pinterest Board",
)
async def create_pinterest_board_endpoint(
    dto: PinterestBoardCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[PinterestBoardResponseDTO]:
    row = await service.create_pinterest_board(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=PinterestBoardResponseDTO.model_validate(row),
        meta={"idempotency_key": idempotency_key},
    )


@router.patch(
    "/boards/{board_db_id}",
    response_model=StandardResponseEnvelope[PinterestBoardResponseDTO],
    summary="Update Pinterest Board Metadata",
)
async def update_pinterest_board_endpoint(
    board_db_id: uuid.UUID,
    dto: PinterestBoardUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestBoardResponseDTO]:
    row = await service.update_pinterest_board(db, board_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=PinterestBoardResponseDTO.model_validate(row))


@router.get(
    "/boards/{board_db_id}/pins",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="List Remote & Local Pins Belonging to a Pinterest Board",
)
async def list_board_pins_endpoint(
    board_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.list_board_pins(db, board_db_id, tenant_context)
    return StandardResponseEnvelope(data=data)


# ── Media Upload (3-Step: Presign → S3 Upload → Complete) ─────────────────────


@router.get(
    "/media",
    response_model=StandardResponseEnvelope[list[PinterestMediaUploadResponseDTO]],
    summary="List Staged Pinterest Media Uploads (Internal s3_key redacted)",
)
async def list_pinterest_media_uploads_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pinterest_account_db_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[PinterestMediaUploadResponseDTO]]:
    rows = await service.list_pinterest_media_uploads(
        db,
        tenant_context,
        pinterest_account_db_id=pinterest_account_db_id,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[PinterestMediaUploadResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/media/presign",
    response_model=StandardResponseEnvelope[PinterestMediaPresignResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Step 1: Request Pinterest Media Upload Presign URL (Image or Video)",
)
async def presign_pinterest_media_upload_endpoint(
    dto: PinterestMediaPresignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[PinterestMediaPresignResponseDTO]:
    result = await service.presign_pinterest_media_upload(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=PinterestMediaPresignResponseDTO(**result),
        meta={"idempotency_key": idempotency_key},
    )


@router.post(
    "/media/{media_upload_id}/complete",
    response_model=StandardResponseEnvelope[PinterestMediaUploadResponseDTO],
    summary="Step 3: Complete Pinterest Media Upload & Trigger Video Registration (Video only)",
)
async def complete_pinterest_media_upload_endpoint(
    media_upload_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: PinterestMediaCompleteRequestDTO | None = None,
) -> StandardResponseEnvelope[PinterestMediaUploadResponseDTO]:
    row = await service.complete_pinterest_media_upload(
        db,
        media_upload_id,
        tenant_context,
        register_with_pinterest=dto.register_with_pinterest if dto else True,
    )
    return StandardResponseEnvelope(data=PinterestMediaUploadResponseDTO.model_validate(row))


@router.get(
    "/media/{media_upload_id}",
    response_model=StandardResponseEnvelope[PinterestMediaUploadResponseDTO],
    summary="Get Pinterest Media Upload Status & Processing Details",
)
async def get_pinterest_media_status_endpoint(
    media_upload_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestMediaUploadResponseDTO]:
    row = await service.get_pinterest_media_status(db, media_upload_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestMediaUploadResponseDTO.model_validate(row))


# ── Pin Management ────────────────────────────────────────────────────────────


@router.post(
    "/pins",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create a New Pinterest Pin (DRAFT, SCHEDULED, APPROVAL, or immediate publish)",
)
async def create_pinterest_pin_endpoint(
    dto: PinterestPinCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.create_pinterest_pin(
        db, dto, tenant_context, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(
        data=PinterestPinResponseDTO.model_validate(row),
        meta={"idempotency_key": idempotency_key},
    )


@router.get(
    "/pins",
    response_model=StandardResponseEnvelope[list[PinterestPinResponseDTO]],
    summary="List Pinterest Pins with Lifecycle Status Filter",
)
async def list_pinterest_pins_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pinterest_account_db_id: uuid.UUID | None = Query(default=None),
    board_db_id: uuid.UUID | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    lifecycle_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=250),
) -> StandardResponseEnvelope[list[PinterestPinResponseDTO]]:
    rows = await service.list_pinterest_pins(
        db,
        tenant_context,
        pinterest_account_db_id=pinterest_account_db_id,
        board_db_id=board_db_id,
        business_id=business_id,
        lifecycle_status=lifecycle_status,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[PinterestPinResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/pins/{pin_db_id}",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Get Pinterest Pin Detail",
)
async def get_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.get_pinterest_pin(db, pin_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.patch(
    "/pins/{pin_db_id}",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Update Pinterest Pin Metadata (title, description, link, alt_text)",
)
async def update_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    dto: PinterestPinUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.update_pinterest_pin(db, pin_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.post(
    "/pins/{pin_db_id}/submit",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Submit Pinterest Pin for Approval (DRAFT → PENDING_APPROVAL)",
)
async def submit_pin_for_approval_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.submit_pin_for_approval(db, pin_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.post(
    "/pins/{pin_db_id}/approve",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Approve Pinterest Pin (PENDING_APPROVAL → APPROVED / SCHEDULED)",
)
async def approve_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.approve_pinterest_pin(db, pin_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.post(
    "/pins/{pin_db_id}/schedule",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Schedule Pinterest Pin for Future Worker Publishing",
)
async def schedule_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    dto: PinterestPinScheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.schedule_pinterest_pin(db, pin_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.post(
    "/pins/{pin_db_id}/publish-now",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Publish Pinterest Pin Immediately",
)
async def publish_pinterest_pin_now_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.publish_pinterest_pin_now(db, pin_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.post(
    "/pins/{pin_db_id}/retry",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Retry Failed Pinterest Pin Publication",
)
async def retry_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.retry_pinterest_pin(db, pin_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.post(
    "/pins/{pin_db_id}/cancel",
    response_model=StandardResponseEnvelope[PinterestPinResponseDTO],
    summary="Cancel Scheduled/Draft Pinterest Pin (→ CANCELLED)",
)
async def cancel_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestPinResponseDTO]:
    row = await service.cancel_pinterest_pin(db, pin_db_id, tenant_context)
    return StandardResponseEnvelope(data=PinterestPinResponseDTO.model_validate(row))


@router.delete(
    "/pins/{pin_db_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Delete Pinterest Pin (requires confirm=true for published pins)",
)
async def delete_pinterest_pin_endpoint(
    pin_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    confirm: bool = Query(default=False),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.delete_pinterest_pin(db, pin_db_id, tenant_context, confirm=confirm)
    return StandardResponseEnvelope(data=data)


# ── Analytics & Reporting ─────────────────────────────────────────────────────


@router.post(
    "/analytics",
    response_model=StandardResponseEnvelope[PinterestAnalyticsQueryResultDTO],
    summary="Query Pinterest Analytics (Account, Pin, or Derived Board Rollup scope)",
)
async def query_pinterest_analytics_endpoint(
    dto: PinterestAnalyticsQueryRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PinterestAnalyticsQueryResultDTO]:
    result = await service.query_pinterest_analytics(db, dto, tenant_context)
    return StandardResponseEnvelope(data=PinterestAnalyticsQueryResultDTO(**result))


@router.get(
    "/analytics",
    response_model=StandardResponseEnvelope[list[PinterestAnalyticsRecordResponseDTO]],
    summary="List Cached Pinterest Analytics Records",
)
async def list_pinterest_analytics_records_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pinterest_account_db_id: uuid.UUID | None = Query(default=None),
    report_scope: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[PinterestAnalyticsRecordResponseDTO]]:
    rows = await service.list_pinterest_analytics_records(
        db,
        tenant_context,
        pinterest_account_db_id=pinterest_account_db_id,
        report_scope=report_scope,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[PinterestAnalyticsRecordResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


# ── Data Synchronization ──────────────────────────────────────────────────────


@router.post(
    "/sync",
    response_model=StandardResponseEnvelope[list[PinterestSyncLogResponseDTO]],
    summary="Trigger Manual Pinterest Data Synchronization",
)
async def sync_pinterest_data_endpoint(
    dto: PinterestSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PinterestSyncLogResponseDTO]]:
    logs = await service.sync_pinterest_data(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[PinterestSyncLogResponseDTO.model_validate(r) for r in logs],
        meta={"total": len(logs)},
    )


@router.get(
    "/sync/logs",
    response_model=StandardResponseEnvelope[list[PinterestSyncLogResponseDTO]],
    summary="List Pinterest Synchronization Audit Logs",
)
async def list_pinterest_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pinterest_account_db_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
) -> StandardResponseEnvelope[list[PinterestSyncLogResponseDTO]]:
    rows = await service.list_pinterest_sync_logs(
        db,
        tenant_context,
        pinterest_account_db_id=pinterest_account_db_id,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[PinterestSyncLogResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


# ── Unsupported Operations (Explicit 422 Guards) ──────────────────────────────


@router.post(
    "/unsupported/{operation}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Explicit guard for Pinterest API v5 unsupported operations",
)
async def pinterest_unsupported_operation_endpoint(
    operation: str,
    _dto: PinterestUnsupportedActionRequestDTO | None = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    raise_unsupported_pinterest_operation(operation)
    return StandardResponseEnvelope(data={"operation": operation, "status": "unsupported"})
