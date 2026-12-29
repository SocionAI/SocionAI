"""
RESTful Endpoints for Google Business Profile (GBP) Integration.
Mounted under /api/v1/integrations/google-business-profile.
Reuses Prompt 17 OAuth/Vault/Webhook/Sync framework and enforces Tenant RLS + RBAC.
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
from app.modules.integrations.gbp import service
from app.modules.integrations.gbp.schemas import (
    GBPAccountResponseDTO,
    GBPDiscoverRequestDTO,
    GBPFieldDiffItemDTO,
    GBPLocationDiffResponseDTO,
    GBPLocationMappingResponseDTO,
    GBPLocationMapRequestDTO,
    GBPLocationResponseDTO,
    GBPMediaCreateRequestDTO,
    GBPMediaResponseDTO,
    GBPNotificationConfigRequestDTO,
    GBPNotificationConfigResponseDTO,
    GBPPostCreateRequestDTO,
    GBPPostResponseDTO,
    GBPPostUpdateRequestDTO,
    GBPProfileSyncRequestDTO,
    GBPProfileSyncResultDTO,
    GBPReviewReplyRequestDTO,
    GBPReviewResponseDTO,
    GBPReviewSyncRequestDTO,
    GBPStatusResponseDTO,
    GBPSyncLogResponseDTO,
)
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.schemas import ProviderCapabilityDTO

router = APIRouter(
    prefix="/integrations/google-business-profile",
    tags=["Google Business Profile (GBP)"],
)


# ── Status & Capability Matrix ────────────────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[GBPStatusResponseDTO],
    summary="Get Google Business Profile Integration Status & Summary",
)
async def get_gbp_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPStatusResponseDTO]:
    data = await service.get_gbp_status(db, tenant_context)
    return StandardResponseEnvelope(data=GBPStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified GBP API Capabilities & Unsupported Limitations",
)
async def list_gbp_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db,
        ProviderKey.GOOGLE_BUSINESS_PROFILE.value,
        include_unsupported=include_unsupported,
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── Account & Location Discovery & Mapping ────────────────────────────────────


@router.get(
    "/accounts",
    response_model=StandardResponseEnvelope[list[GBPAccountResponseDTO]],
    summary="List Discovered Google Business Accounts",
)
async def list_gbp_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[GBPAccountResponseDTO]]:
    accounts = await service.list_gbp_accounts(db, tenant_context, connection_id=connection_id)
    return StandardResponseEnvelope(
        data=[GBPAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.post(
    "/accounts/discover",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Discover Google Business Accounts & Locations from Google API / Sandbox",
)
async def discover_gbp_accounts_endpoint(
    dto: GBPDiscoverRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    accounts, locations = await service.discover_accounts_and_locations(
        db, connection_id=dto.connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data={
            "accounts": [
                GBPAccountResponseDTO.model_validate(a).model_dump(mode="json") for a in accounts
            ],
            "locations": [
                GBPLocationResponseDTO.model_validate(loc).model_dump(mode="json")
                for loc in locations
            ],
        },
        meta={"accounts_count": len(accounts), "locations_count": len(locations)},
    )


@router.post(
    "/locations/discover",
    response_model=StandardResponseEnvelope[list[GBPLocationResponseDTO]],
    summary="Discover & Refresh GBP Locations for Connection",
)
async def discover_gbp_locations_endpoint(
    dto: GBPDiscoverRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GBPLocationResponseDTO]]:
    _, locations = await service.discover_accounts_and_locations(
        db, connection_id=dto.connection_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[GBPLocationResponseDTO.model_validate(loc) for loc in locations],
        meta={"total": len(locations)},
    )


@router.get(
    "/locations",
    response_model=StandardResponseEnvelope[list[GBPLocationResponseDTO]],
    summary="List Discovered Google Business Locations",
)
async def list_gbp_locations_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    verified_only: bool | None = Query(default=None),
) -> StandardResponseEnvelope[list[GBPLocationResponseDTO]]:
    locations = await service.list_gbp_locations(
        db,
        tenant_context,
        connection_id=connection_id,
        business_id=business_id,
        verified_only=verified_only,
    )
    return StandardResponseEnvelope(data=locations, meta={"total": len(locations)})


@router.post(
    "/locations/{gbp_location_id}/map",
    response_model=StandardResponseEnvelope[GBPLocationMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map GBP Location to SocionAI Business & Optional Branch",
)
async def map_gbp_location_endpoint(
    gbp_location_id: uuid.UUID,
    dto: GBPLocationMapRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPLocationMappingResponseDTO]:
    mapping = await service.map_gbp_location(
        db, gbp_location_id=gbp_location_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GBPLocationMappingResponseDTO.model_validate(mapping))


@router.delete(
    "/locations/{gbp_location_id}/map",
    response_model=StandardResponseEnvelope[dict[str, int]],
    summary="Remove GBP Location to SocionAI Business/Branch Mapping",
)
async def unmap_gbp_location_endpoint(
    gbp_location_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, int]]:
    count = await service.unmap_gbp_location(
        db, gbp_location_id=gbp_location_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data={"unmapped_count": count})


# ── Business Info Comparison & Selective Bidirectional Sync ───────────────────


@router.get(
    "/locations/{gbp_location_id}/diff",
    response_model=StandardResponseEnvelope[GBPLocationDiffResponseDTO],
    summary="Inspect Field-Level Diff & Conflicts Between SocionAI and Google Location",
)
async def get_gbp_location_diff_endpoint(
    gbp_location_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPLocationDiffResponseDTO]:
    res = await service.get_location_diff(
        db, gbp_location_id=gbp_location_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=GBPLocationDiffResponseDTO(
            gbp_location_id=res["gbp_location_id"],
            business_id=res["business_id"],
            location_id=res["location_id"],
            is_verified=res["is_verified"],
            can_modify_info=res["can_modify_info"],
            diffs=[GBPFieldDiffItemDTO(**d) for d in res["diffs"]],
            conflict_count=res["conflict_count"],
            checked_at=res["checked_at"],
        )
    )


@router.post(
    "/locations/{gbp_location_id}/sync-info",
    response_model=StandardResponseEnvelope[GBPProfileSyncResultDTO],
    summary="Synchronize Business Information Between SocionAI and Google (Selective Fields)",
)
async def sync_gbp_location_info_endpoint(
    gbp_location_id: uuid.UUID,
    dto: GBPProfileSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPProfileSyncResultDTO]:
    res = await service.sync_location_profile(
        db, gbp_location_id=gbp_location_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GBPProfileSyncResultDTO(**res))


# ── Reviews & Replies Endpoints ───────────────────────────────────────────────


@router.post(
    "/reviews/sync",
    response_model=StandardResponseEnvelope[list[GBPReviewResponseDTO]],
    summary="Synchronize Customer Reviews for GBP Location(s)",
)
async def sync_gbp_reviews_endpoint(
    dto: GBPReviewSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GBPReviewResponseDTO]]:
    reviews = await service.sync_reviews(
        db,
        tenant_context=tenant_context,
        connection_id=dto.connection_id,
        gbp_location_id=dto.gbp_location_id,
    )
    return StandardResponseEnvelope(
        data=[GBPReviewResponseDTO.model_validate(r) for r in reviews],
        meta={"total": len(reviews)},
    )


@router.get(
    "/reviews",
    response_model=StandardResponseEnvelope[list[GBPReviewResponseDTO]],
    summary="List Synchronized GBP Customer Reviews",
)
async def list_gbp_reviews_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    gbp_location_id: uuid.UUID | None = Query(default=None),
    star_rating: str | None = Query(default=None),
    unreplied_only: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[GBPReviewResponseDTO]]:
    reviews = await service.list_reviews(
        db,
        tenant_context=tenant_context,
        gbp_location_id=gbp_location_id,
        star_rating=star_rating,
        unreplied_only=unreplied_only,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[GBPReviewResponseDTO.model_validate(r) for r in reviews],
        meta={"total": len(reviews), "limit": limit, "offset": offset},
    )


@router.put(
    "/reviews/{review_id}/reply",
    response_model=StandardResponseEnvelope[GBPReviewResponseDTO],
    summary="Create or Update Owner Reply to Customer Review",
)
async def reply_gbp_review_endpoint(
    review_id: uuid.UUID,
    dto: GBPReviewReplyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPReviewResponseDTO]:
    review = await service.reply_to_review(
        db, review_id=review_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GBPReviewResponseDTO.model_validate(review))


@router.delete(
    "/reviews/{review_id}/reply",
    response_model=StandardResponseEnvelope[GBPReviewResponseDTO],
    summary="Delete Owner Reply from Customer Review",
)
async def delete_gbp_review_reply_endpoint(
    review_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPReviewResponseDTO]:
    review = await service.delete_review_reply(
        db, review_id=review_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=GBPReviewResponseDTO.model_validate(review))


@router.delete(
    "/reviews/{review_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Unsupported: Google Does Not Allow Deleting Customer Reviews",
)
async def delete_customer_review_unsupported_endpoint(
    review_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    _ = tenant_context
    service.reject_unsupported_review_deletion(review_id)
    return StandardResponseEnvelope(data={})


# ── Local Posts & Scheduling Endpoints ────────────────────────────────────────


@router.post(
    "/posts/sync",
    response_model=StandardResponseEnvelope[list[GBPPostResponseDTO]],
    summary="Synchronize Existing Local Posts from Google Business Profile",
)
async def sync_gbp_posts_endpoint(
    gbp_location_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[GBPPostResponseDTO]]:
    posts = await service.sync_local_posts(
        db, tenant_context=tenant_context, gbp_location_id=gbp_location_id
    )
    return StandardResponseEnvelope(
        data=[GBPPostResponseDTO.model_validate(p) for p in posts],
        meta={"total": len(posts)},
    )


@router.get(
    "/posts",
    response_model=StandardResponseEnvelope[list[GBPPostResponseDTO]],
    summary="List GBP Local Posts (Draft, Scheduled, Published, Failed)",
)
async def list_gbp_posts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    gbp_location_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[GBPPostResponseDTO]]:
    posts = await service.list_posts(
        db,
        tenant_context=tenant_context,
        gbp_location_id=gbp_location_id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[GBPPostResponseDTO.model_validate(p) for p in posts],
        meta={"total": len(posts), "limit": limit, "offset": offset},
    )


@router.post(
    "/posts",
    response_model=StandardResponseEnvelope[GBPPostResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create, Schedule, or Publish GBP Local Post",
)
async def create_gbp_post_endpoint(
    dto: GBPPostCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[GBPPostResponseDTO]:
    post = await service.create_post(
        db, dto=dto, tenant_context=tenant_context, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=GBPPostResponseDTO.model_validate(post))


@router.patch(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[GBPPostResponseDTO],
    summary="Update Draft, Scheduled, or Published GBP Local Post",
)
async def update_gbp_post_endpoint(
    post_id: uuid.UUID,
    dto: GBPPostUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPPostResponseDTO]:
    post = await service.update_post(db, post_id=post_id, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=GBPPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/publish-now",
    response_model=StandardResponseEnvelope[GBPPostResponseDTO],
    summary="Publish Draft or Scheduled GBP Local Post Immediately",
)
async def publish_gbp_post_now_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPPostResponseDTO]:
    post = await service.publish_post_now(db, post_id=post_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=GBPPostResponseDTO.model_validate(post))


@router.delete(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[GBPPostResponseDTO],
    summary="Delete Draft, Scheduled, or Remote Published GBP Local Post",
)
async def delete_gbp_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPPostResponseDTO]:
    post = await service.delete_post(db, post_id=post_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=GBPPostResponseDTO.model_validate(post))


# ── Media, Pub/Sub Notifications & Sync History ──────────────────────────────


@router.get(
    "/media",
    response_model=StandardResponseEnvelope[list[GBPMediaResponseDTO]],
    summary="List GBP Location Media Items",
)
async def list_gbp_media_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    gbp_location_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[GBPMediaResponseDTO]]:
    items = await service.list_media(
        db,
        tenant_context=tenant_context,
        gbp_location_id=gbp_location_id,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[GBPMediaResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items), "limit": limit, "offset": offset},
    )


@router.post(
    "/media",
    response_model=StandardResponseEnvelope[GBPMediaResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Attach Photo/Media to Verified GBP Location",
)
async def create_gbp_media_endpoint(
    dto: GBPMediaCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPMediaResponseDTO]:
    item = await service.create_media(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=GBPMediaResponseDTO.model_validate(item))


@router.post(
    "/notifications/configure",
    response_model=StandardResponseEnvelope[GBPNotificationConfigResponseDTO],
    summary="Configure Google Cloud Pub/Sub Notification Settings for GBP Account",
)
async def configure_gbp_notifications_endpoint(
    dto: GBPNotificationConfigRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[GBPNotificationConfigResponseDTO]:
    res = await service.configure_pubsub_notifications(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=GBPNotificationConfigResponseDTO(**res))


@router.get(
    "/sync-logs",
    response_model=StandardResponseEnvelope[list[GBPSyncLogResponseDTO]],
    summary="List GBP Synchronization & Conflict Logs",
)
async def list_gbp_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
    gbp_location_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[GBPSyncLogResponseDTO]]:
    logs = await service.list_sync_logs(
        db,
        tenant_context=tenant_context,
        connection_id=connection_id,
        gbp_location_id=gbp_location_id,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[GBPSyncLogResponseDTO.model_validate(log_row) for log_row in logs],
        meta={"total": len(logs)},
    )
