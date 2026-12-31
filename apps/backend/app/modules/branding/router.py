"""FastAPI Router for Public Bootstrap, Admin Brand Studio & Tenant White-Label."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context, require_platform_admin
from app.modules.branding import service
from app.modules.branding.schemas import (
    BrandConfigUpdateDTO,
    PlatformBrandConfigDTO,
    PublicBootstrapDTO,
    TenantBrandOverrideDTO,
)
from app.modules.identity.models import User
from app.modules.platform_ops.security_audit_service import record_security_event

router = APIRouter(tags=["Brand & White-Label"])


@router.get(
    "/public/bootstrap",
    response_model=StandardResponseEnvelope[PublicBootstrapDTO],
    summary="Resolve active platform or white-label tenant brand configuration",
)
async def public_bootstrap(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    host: Annotated[str | None, Header(alias="host")] = None,
    x_tenant_domain: Annotated[str | None, Header(alias="x-tenant-domain")] = None,
    tenant_id: Annotated[uuid.UUID | None, Query()] = None,
) -> StandardResponseEnvelope[PublicBootstrapDTO]:
    data = await service.get_public_bootstrap(
        db,
        domain=x_tenant_domain or host,
        tenant_id=tenant_id,
    )
    response.headers["Cache-Control"] = "no-cache, max-age=0, must-revalidate"
    response.headers["X-SocionAI-Brand-Version"] = str(data.brand_version)
    return StandardResponseEnvelope(success=True, data=data)


@router.get(
    "/platform/branding/draft",
    response_model=StandardResponseEnvelope[PlatformBrandConfigDTO],
    summary="Get current Admin Brand Studio draft",
)
async def get_brand_draft(
    _admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformBrandConfigDTO]:
    draft = await service.get_or_create_draft(db)
    return StandardResponseEnvelope(success=True, data=PlatformBrandConfigDTO.model_validate(draft))


@router.put(
    "/platform/branding/draft",
    response_model=StandardResponseEnvelope[PlatformBrandConfigDTO],
    summary="Save Admin Brand Studio draft",
)
async def update_brand_draft(
    payload: BrandConfigUpdateDTO,
    admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformBrandConfigDTO]:
    draft = await service.update_draft(db, payload)
    footer_scopes = (
        sorted(payload.navigation_schema.get("footer", {}).keys())
        if isinstance(payload.navigation_schema, dict)
        and isinstance(payload.navigation_schema.get("footer"), dict)
        else []
    )
    await record_security_event(
        db,
        environment_key=get_settings().ENVIRONMENT.upper(),
        event_type="BRANDING_DRAFT_UPDATED",
        severity="LOW",
        actor_user_id=admin.id,
        details_json={"version": draft.version, "footer_scopes": footer_scopes},
    )
    return StandardResponseEnvelope(success=True, data=PlatformBrandConfigDTO.model_validate(draft))


@router.post(
    "/platform/branding/publish",
    response_model=StandardResponseEnvelope[PlatformBrandConfigDTO],
    summary="Publish Admin Brand Studio draft live across all portals",
)
async def publish_brand_draft(
    admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformBrandConfigDTO]:
    published = await service.publish_draft(db, actor_id=admin.id)
    await record_security_event(
        db,
        environment_key=get_settings().ENVIRONMENT.upper(),
        event_type="BRANDING_PUBLISHED",
        severity="MEDIUM",
        actor_user_id=admin.id,
        details_json={"version": published.version},
    )
    return StandardResponseEnvelope(
        success=True, data=PlatformBrandConfigDTO.model_validate(published)
    )


@router.get(
    "/platform/branding/versions",
    response_model=StandardResponseEnvelope[list[PlatformBrandConfigDTO]],
    summary="List Admin Brand Studio version history",
)
async def list_brand_versions(
    _admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PlatformBrandConfigDTO]]:
    versions = await service.list_versions(db)
    return StandardResponseEnvelope(
        success=True,
        data=[PlatformBrandConfigDTO.model_validate(v) for v in versions],
    )


@router.post(
    "/platform/branding/rollback/{version}",
    response_model=StandardResponseEnvelope[PlatformBrandConfigDTO],
    summary="Rollback published brand configuration to a prior version",
)
async def rollback_brand_version(
    version: int,
    admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformBrandConfigDTO]:
    restored = await service.rollback_to_version(db, version=version, actor_id=admin.id)
    await record_security_event(
        db,
        environment_key=get_settings().ENVIRONMENT.upper(),
        event_type="BRANDING_ROLLBACK",
        severity="HIGH",
        actor_user_id=admin.id,
        details_json={"target_version": version, "restored_version": restored.version},
    )
    return StandardResponseEnvelope(
        success=True, data=PlatformBrandConfigDTO.model_validate(restored)
    )


@router.get(
    "/branding/tenant",
    response_model=StandardResponseEnvelope[TenantBrandOverrideDTO],
    summary="Get current organization white-label branding override",
)
async def get_tenant_branding(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TenantBrandOverrideDTO]:
    data = await service.get_tenant_override(db, tenant_id=ctx.organization.id)
    return StandardResponseEnvelope(success=True, data=data)


@router.put(
    "/branding/tenant",
    response_model=StandardResponseEnvelope[TenantBrandOverrideDTO],
    summary="Update organization white-label branding override",
)
async def update_tenant_branding(
    payload: TenantBrandOverrideDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TenantBrandOverrideDTO]:
    data = await service.upsert_tenant_override(db, tenant_id=ctx.organization.id, payload=payload)
    return StandardResponseEnvelope(success=True, data=data)
