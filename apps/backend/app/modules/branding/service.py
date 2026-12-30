"""Service layer for Centralised Brand Studio, Draft/Publish/Rollback & White-Label."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.branding.models import PlatformBrandConfig, TenantBrandOverride
from app.modules.branding.schemas import (
    DEFAULT_COMPONENT_STYLES,
    DEFAULT_PALETTE_TOKENS,
    DEFAULT_THIRD_PARTY_LICENSES,
    DEFAULT_TYPOGRAPHY_TOKENS,
    BrandConfigUpdateDTO,
    PublicBootstrapDTO,
    TenantBrandOverrideDTO,
)


def _default_config_dict() -> dict:
    return {
        "product_name": "SocionAI",
        "short_name": "Socion",
        "tagline": "Enterprise Agentic AI for Social Marketing & Revenue Growth",
        "description": (
            "Autonomous multi-agent social marketing, omnichannel CRM, cloud telephony, "
            "and revenue operations platform."
        ),
        "support_email": "support@socionai.example.com",
        "palette_tokens": dict(DEFAULT_PALETTE_TOKENS),
        "typography_tokens": dict(DEFAULT_TYPOGRAPHY_TOKENS),
        "component_styles": dict(DEFAULT_COMPONENT_STYLES),
        "navigation_schema": {},
        "third_party_licenses": list(DEFAULT_THIRD_PARTY_LICENSES),
    }


async def ensure_published_default(db: AsyncSession) -> PlatformBrandConfig:
    result = await db.execute(
        select(PlatformBrandConfig)
        .where(PlatformBrandConfig.status == "PUBLISHED")
        .order_by(desc(PlatformBrandConfig.version))
        .limit(1)
    )
    published = result.scalar_one_or_none()
    if published is not None:
        return published

    defaults = _default_config_dict()
    row = PlatformBrandConfig(
        version=1,
        status="PUBLISHED",
        published_at=datetime.now(timezone.utc),
        change_summary="Initial SocionAI commercial identity",
        **defaults,
    )
    db.add(row)
    await db.flush()
    return row


async def get_or_create_draft(db: AsyncSession) -> PlatformBrandConfig:
    result = await db.execute(
        select(PlatformBrandConfig)
        .where(PlatformBrandConfig.status == "DRAFT")
        .order_by(desc(PlatformBrandConfig.version))
        .limit(1)
    )
    draft = result.scalar_one_or_none()
    if draft is not None:
        return draft

    published = await ensure_published_default(db)
    draft = PlatformBrandConfig(
        version=published.version + 1,
        status="DRAFT",
        product_name=published.product_name,
        short_name=published.short_name,
        tagline=published.tagline,
        description=published.description,
        logo_light_url=published.logo_light_url,
        logo_dark_url=published.logo_dark_url,
        favicon_url=published.favicon_url,
        app_icon_url=published.app_icon_url,
        login_banner_url=published.login_banner_url,
        support_email=published.support_email,
        palette_tokens=dict(published.palette_tokens or DEFAULT_PALETTE_TOKENS),
        typography_tokens=dict(published.typography_tokens or DEFAULT_TYPOGRAPHY_TOKENS),
        component_styles=dict(published.component_styles or DEFAULT_COMPONENT_STYLES),
        navigation_schema=dict(published.navigation_schema or {}),
        third_party_licenses=list(published.third_party_licenses or DEFAULT_THIRD_PARTY_LICENSES),
        custom_css=published.custom_css,
        change_summary="Draft initialized from published version",
    )
    db.add(draft)
    await db.flush()
    return draft


async def update_draft(db: AsyncSession, payload: BrandConfigUpdateDTO) -> PlatformBrandConfig:
    draft = await get_or_create_draft(db)
    for field, val in payload.model_dump().items():
        setattr(draft, field, val)
    await db.flush()
    return draft


async def publish_draft(db: AsyncSession, *, actor_id: uuid.UUID) -> PlatformBrandConfig:
    draft = await get_or_create_draft(db)
    existing_published = await db.execute(
        select(PlatformBrandConfig).where(PlatformBrandConfig.status == "PUBLISHED")
    )
    for row in existing_published.scalars().all():
        row.status = "ARCHIVED"

    draft.status = "PUBLISHED"
    draft.published_at = datetime.now(timezone.utc)
    draft.published_by = actor_id
    await db.flush()
    return draft


async def list_versions(db: AsyncSession) -> list[PlatformBrandConfig]:
    result = await db.execute(
        select(PlatformBrandConfig).order_by(desc(PlatformBrandConfig.version)).limit(30)
    )
    return list(result.scalars().all())


async def rollback_to_version(
    db: AsyncSession, *, version: int, actor_id: uuid.UUID
) -> PlatformBrandConfig:
    target = (
        await db.execute(select(PlatformBrandConfig).where(PlatformBrandConfig.version == version))
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Brand configuration version {version} not found.",
        )

    existing_published = await db.execute(
        select(PlatformBrandConfig).where(PlatformBrandConfig.status == "PUBLISHED")
    )
    max_ver = max((r.version for r in await list_versions(db)), default=version)
    for row in existing_published.scalars().all():
        row.status = "ARCHIVED"

    restored = PlatformBrandConfig(
        version=max_ver + 1,
        status="PUBLISHED",
        product_name=target.product_name,
        short_name=target.short_name,
        tagline=target.tagline,
        description=target.description,
        logo_light_url=target.logo_light_url,
        logo_dark_url=target.logo_dark_url,
        favicon_url=target.favicon_url,
        app_icon_url=target.app_icon_url,
        login_banner_url=target.login_banner_url,
        support_email=target.support_email,
        palette_tokens=dict(target.palette_tokens or {}),
        typography_tokens=dict(target.typography_tokens or {}),
        component_styles=dict(target.component_styles or {}),
        navigation_schema=dict(target.navigation_schema or {}),
        third_party_licenses=list(target.third_party_licenses or []),
        custom_css=target.custom_css,
        published_at=datetime.now(timezone.utc),
        published_by=actor_id,
        change_summary=f"Rolled back to version {version}",
    )
    db.add(restored)
    await db.flush()
    return restored


async def get_public_bootstrap(
    db: AsyncSession,
    *,
    domain: str | None = None,
    tenant_id: uuid.UUID | None = None,
) -> PublicBootstrapDTO:
    published = await ensure_published_default(db)
    override: TenantBrandOverride | None = None
    if tenant_id is not None:
        override = (
            await db.execute(
                select(TenantBrandOverride).where(
                    TenantBrandOverride.tenant_id == tenant_id,
                    TenantBrandOverride.is_enabled.is_(True),
                )
            )
        ).scalar_one_or_none()
    elif domain:
        clean_domain = domain.split(":")[0].strip().lower()
        override = (
            await db.execute(
                select(TenantBrandOverride).where(
                    TenantBrandOverride.custom_domain == clean_domain,
                    TenantBrandOverride.is_enabled.is_(True),
                )
            )
        ).scalar_one_or_none()

    palette = dict(published.palette_tokens or DEFAULT_PALETTE_TOKENS)
    typo = dict(published.typography_tokens or DEFAULT_TYPOGRAPHY_TOKENS)
    nav = dict(published.navigation_schema or {})
    if override:
        palette.update(override.palette_tokens or {})
        typo.update(override.typography_tokens or {})
        nav.update(override.navigation_overrides or {})

    return PublicBootstrapDTO(
        product_name=(
            override.product_name if override and override.product_name else published.product_name
        ),
        short_name=(
            override.short_name if override and override.short_name else published.short_name
        ),
        tagline=(override.tagline if override and override.tagline else published.tagline),
        description=published.description,
        logo_light_url=(
            override.logo_light_url
            if override and override.logo_light_url
            else published.logo_light_url
        ),
        logo_dark_url=(
            override.logo_dark_url
            if override and override.logo_dark_url
            else published.logo_dark_url
        ),
        favicon_url=(
            override.favicon_url if override and override.favicon_url else published.favicon_url
        ),
        app_icon_url=published.app_icon_url,
        login_banner_url=published.login_banner_url,
        support_email=published.support_email,
        palette_tokens=palette,
        typography_tokens=typo,
        component_styles=dict(published.component_styles or DEFAULT_COMPONENT_STYLES),
        navigation_schema=nav,
        custom_css=published.custom_css,
        is_white_labeled=override is not None,
        resolved_tenant_id=override.tenant_id if override else None,
        brand_version=published.version,
    )


async def get_tenant_override(db: AsyncSession, *, tenant_id: uuid.UUID) -> TenantBrandOverrideDTO:
    row = (
        await db.execute(
            select(TenantBrandOverride).where(TenantBrandOverride.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if row is None:
        return TenantBrandOverrideDTO()
    return TenantBrandOverrideDTO(
        is_enabled=row.is_enabled,
        custom_domain=row.custom_domain,
        domain_verified=row.domain_verified,
        product_name=row.product_name,
        short_name=row.short_name,
        tagline=row.tagline,
        logo_light_url=row.logo_light_url,
        logo_dark_url=row.logo_dark_url,
        favicon_url=row.favicon_url,
        palette_tokens=dict(row.palette_tokens or {}),
        typography_tokens=dict(row.typography_tokens or {}),
        navigation_overrides=dict(row.navigation_overrides or {}),
    )


async def upsert_tenant_override(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: TenantBrandOverrideDTO
) -> TenantBrandOverrideDTO:
    row = (
        await db.execute(
            select(TenantBrandOverride).where(TenantBrandOverride.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if row is None:
        row = TenantBrandOverride(tenant_id=tenant_id)
        db.add(row)
    for k, v in payload.model_dump(exclude={"domain_verified"}).items():
        setattr(row, k, v)
    await db.flush()
    return await get_tenant_override(db, tenant_id=tenant_id)
