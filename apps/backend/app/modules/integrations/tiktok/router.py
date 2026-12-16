"""FastAPI Router for TikTok Integration Endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.integrations.tiktok import service
from app.modules.integrations.tiktok.schemas import (
    TikTokAccountResponseDTO,
    TikTokMappingRequestDTO,
    TikTokMappingResponseDTO,
    TikTokVideoCreateRequestDTO,
    TikTokVideoResponseDTO,
)

router = APIRouter(prefix="/integrations/tiktok", tags=["Integrations - TikTok"])


@router.get("/accounts", response_model=dict)
async def list_accounts(
    db: AsyncSession = Depends(get_db_session),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
) -> dict:
    rows = await service.list_tiktok_accounts(db, tenant_context)
    return {
        "success": True,
        "data": [TikTokAccountResponseDTO.model_validate(r).model_dump(mode="json") for r in rows],
    }


@router.get("/mappings", response_model=dict)
async def list_mappings(
    business_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
) -> dict:
    rows = await service.list_tiktok_mappings(db, tenant_context, business_id=business_id)
    return {
        "success": True,
        "data": [TikTokMappingResponseDTO.model_validate(r).model_dump(mode="json") for r in rows],
    }


@router.post("/mappings", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_mapping(
    dto: TikTokMappingRequestDTO,
    db: AsyncSession = Depends(get_db_session),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
) -> dict:
    row = await service.map_tiktok_account_to_business(db, tenant_context, dto)
    return {
        "success": True,
        "data": TikTokMappingResponseDTO.model_validate(row).model_dump(mode="json"),
    }


@router.get("/videos", response_model=dict)
async def list_videos(
    business_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
) -> dict:
    rows = await service.list_tiktok_videos(db, tenant_context, business_id=business_id)
    return {
        "success": True,
        "data": [TikTokVideoResponseDTO.model_validate(r).model_dump(mode="json") for r in rows],
    }


@router.post("/videos", response_model=dict, status_code=status.HTTP_201_CREATED)
async def publish_video(
    dto: TikTokVideoCreateRequestDTO,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db_session),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
) -> dict:
    row = await service.create_tiktok_video(
        db, dto=dto, tenant_context=tenant_context, idempotency_key=idempotency_key
    )
    return {
        "success": True,
        "data": TikTokVideoResponseDTO.model_validate(row).model_dump(mode="json"),
    }


@router.post("/videos/{video_id}/cancel", response_model=dict)
async def cancel_video(
    video_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    tenant_context: TenantContext = Depends(get_current_tenant_context),
) -> dict:
    row = await service.cancel_tiktok_video(db, tenant_context, video_id=video_id)
    return {
        "success": True,
        "data": TikTokVideoResponseDTO.model_validate(row).model_dump(mode="json"),
    }
