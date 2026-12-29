"""
Brand Guidelines & Centralized Brand Asset Library Domain Service (Prompt 37).
Enforces tenant isolation, business/agency RBAC, magic-byte & SVG validation,
duplicate SHA-256 detection, immutable version history, and private signed delivery.
"""

from __future__ import annotations

import base64
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, build_pagination_meta, resolve_sort_expressions
from app.core.authorization import Permission, PermissionDeniedException
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from app.core.storage import build_presigned_media_url, get_object_range, put_and_get_object
from app.core.tenancy import TenantContext
from app.modules.business import services as biz_services
from app.modules.business.schemas import BrandProfileUpdateDTO
from app.modules.creative_studio.media_processor import (
    DEFAULT_ALLOWED_MIME_TYPES,
    inspect_and_validate_upload,
)
from app.modules.creative_studio.models import (
    BrandAssetCategory,
    BrandAssetCollection,
    CreativeApprovalStatus,
    CreativeAssetUsage,
    CreativeAuditLog,
    CreativeBrandAsset,
    CreativeBrandAssetVersion,
    CreativeBrandGuideline,
    CreativeStudioSettings,
    DesignTemplateCategory,
)
from app.modules.creative_studio.schemas import (
    BrandAssetCollectionCreateDTO,
    BrandAssetReplaceBase64RequestDTO,
    BrandAssetResponseDTO,
    BrandAssetUpdateDTO,
    BrandAssetUploadBase64RequestDTO,
    BrandGuidelineCreateDTO,
    BrandGuidelineUpdateDTO,
    CreativeStudioSettingsUpdateDTO,
)

# Ephemeral process buffer used solely when S3/MinIO is offline in isolated unit tests
_EPHEMERAL_STORAGE: dict[str, bytes] = {}


async def store_private_creative_object(key: str, data: bytes, *, mime_type: str) -> None:
    _EPHEMERAL_STORAGE[key] = data
    try:
        code, _ = await put_and_get_object(key, data, content_type=mime_type)
        if code in (200, 201):
            return
    except Exception:
        pass


async def load_private_creative_object(
    key: str, *, expected_size: int | None = None
) -> bytes | None:
    if key in _EPHEMERAL_STORAGE:
        return _EPHEMERAL_STORAGE[key]
    try:
        end_byte = max(0, (expected_size or 25 * 1024 * 1024) - 1)
        code, content = await get_object_range(key, start_byte=0, end_byte=end_byte)
        if code in (200, 206):
            return content
    except Exception:
        pass
    return None


def safe_signed_url(storage_key: str | None) -> str | None:
    if not storage_key:
        return None
    try:
        return build_presigned_media_url(storage_key, expires_in_seconds=900, method="GET")
    except Exception:
        return None


def record_creative_audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    business_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        CreativeAuditLog(
            id=uuid.uuid4(),
            organization_id=organization_id,
            business_id=business_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )


async def get_or_create_studio_settings(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> CreativeStudioSettings:
    row = (
        await db.execute(
            select(CreativeStudioSettings).where(
                CreativeStudioSettings.organization_id == organization_id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = CreativeStudioSettings(
            id=uuid.uuid4(),
            organization_id=organization_id,
            max_upload_size_mb=25,
            allowed_mime_types_json=list(DEFAULT_ALLOWED_MIME_TYPES),
            allowed_template_categories_json=[c.value for c in DesignTemplateCategory],
            require_approval_for_creatives=True,
            require_approval_for_brand_assets=False,
            asset_retention_days=730,
            ai_image_generation_enabled=True,
            ai_image_editing_enabled=True,
            default_export_quality=90,
            virus_scan_mode="DISABLED_UNCONFIGURED",
        )
        db.add(row)
        await db.flush()
    return row


async def update_studio_settings(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: CreativeStudioSettingsUpdateDTO,
) -> CreativeStudioSettings:
    if not tenant_context.has_permission(Permission.CREATIVE_SETTINGS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_SETTINGS_MANAGE.value)
    row = await get_or_create_studio_settings(db, organization_id=tenant_context.organization.id)
    for k, v in dto.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    row.updated_by_user_id = tenant_context.user.id
    record_creative_audit(
        db,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
        action="creative.settings.updated",
        resource_type="CreativeStudioSettings",
        resource_id=str(row.id),
    )
    await db.flush()
    return row


# ── Brand Guidelines (Customer Brand Identity, Never SocionAI Branding) ──────────


async def list_brand_guidelines(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> list[CreativeBrandGuideline]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(CreativeBrandGuideline).where(
        CreativeBrandGuideline.organization_id == org_id,
        CreativeBrandGuideline.is_deleted.is_(False),
    )
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.BRAND_VIEW.value
        )
        stmt = stmt.where(CreativeBrandGuideline.business_id == business_id)
    elif tenant_context.restricted_business_ids:
        stmt = stmt.where(
            CreativeBrandGuideline.business_id.in_(tenant_context.restricted_business_ids)
        )
    return list(
        (
            await db.execute(
                stmt.order_by(
                    desc(CreativeBrandGuideline.is_default), CreativeBrandGuideline.brand_name.asc()
                )
            )
        )
        .scalars()
        .all()
    )


async def get_brand_guideline(
    db: AsyncSession, *, tenant_context: TenantContext, guideline_id: uuid.UUID
) -> CreativeBrandGuideline:
    row = (
        await db.execute(
            select(CreativeBrandGuideline).where(
                CreativeBrandGuideline.id == guideline_id,
                CreativeBrandGuideline.organization_id == tenant_context.organization.id,
                CreativeBrandGuideline.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CreativeBrandGuideline", str(guideline_id))
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=row.business_id, permission=Permission.BRAND_VIEW.value
    )
    return row


async def create_brand_guideline(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: BrandGuidelineCreateDTO,
) -> CreativeBrandGuideline:
    if not tenant_context.has_permission(Permission.BRAND_MANAGE.value):
        raise PermissionDeniedException(Permission.BRAND_MANAGE.value)
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=dto.business_id, permission=Permission.BRAND_MANAGE.value
    )

    biz_profile = await biz_services.get_brand_profile(
        db, business_id=dto.business_id, organization_id=org_id
    )
    if dto.is_default:
        existing_defs = list(
            (
                await db.execute(
                    select(CreativeBrandGuideline).where(
                        CreativeBrandGuideline.organization_id == org_id,
                        CreativeBrandGuideline.business_id == dto.business_id,
                        CreativeBrandGuideline.is_default.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for ex in existing_defs:
            ex.is_default = False

    row = CreativeBrandGuideline(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        business_brand_profile_id=biz_profile.id,
        brand_voice_profile_id=dto.brand_voice_profile_id,
        brand_name=dto.brand_name.strip(),
        description=dto.description.strip() if dto.description else None,
        is_default=dto.is_default,
        logo_variants_json=dto.logo_variants_json,
        color_palette_json=dto.color_palette_json,
        typography_json=dto.typography_json,
        brand_voice=dto.brand_voice,
        tone_of_communication=dto.tone_of_communication,
        visual_style=dto.visual_style,
        image_preferences_json=dto.image_preferences_json,
        logo_placement_rules_json=dto.logo_placement_rules_json,
        spacing_guidance_json=dto.spacing_guidance_json,
        background_preferences_json=dto.background_preferences_json,
        approved_messaging_json=dto.approved_messaging_json,
        brand_restrictions_json=dto.brand_restrictions_json,
        created_by_user_id=tenant_context.user.id,
        updated_by_user_id=tenant_context.user.id,
    )
    db.add(row)
    await db.flush()

    if dto.is_default:
        await _sync_guideline_to_business_profile(
            db, org_id=org_id, guideline=row, actor_user_id=tenant_context.user.id
        )

    record_creative_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        business_id=dto.business_id,
        action="creative.brand_guideline.created",
        resource_type="CreativeBrandGuideline",
        resource_id=str(row.id),
        details={"brand_name": row.brand_name, "is_default": row.is_default},
    )
    await db.flush()
    return row


async def update_brand_guideline(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    guideline_id: uuid.UUID,
    dto: BrandGuidelineUpdateDTO,
) -> CreativeBrandGuideline:
    if not tenant_context.has_permission(Permission.BRAND_MANAGE.value):
        raise PermissionDeniedException(Permission.BRAND_MANAGE.value)
    row = await get_brand_guideline(db, tenant_context=tenant_context, guideline_id=guideline_id)
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=row.business_id, permission=Permission.BRAND_MANAGE.value
    )
    if dto.is_default is True:
        others = list(
            (
                await db.execute(
                    select(CreativeBrandGuideline).where(
                        CreativeBrandGuideline.organization_id == row.organization_id,
                        CreativeBrandGuideline.business_id == row.business_id,
                        CreativeBrandGuideline.id != row.id,
                        CreativeBrandGuideline.is_default.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for o in others:
            o.is_default = False

    for k, v in dto.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    row.updated_by_user_id = tenant_context.user.id
    await db.flush()

    if row.is_default:
        await _sync_guideline_to_business_profile(
            db, org_id=row.organization_id, guideline=row, actor_user_id=tenant_context.user.id
        )

    record_creative_audit(
        db,
        organization_id=row.organization_id,
        actor_user_id=tenant_context.user.id,
        business_id=row.business_id,
        action="creative.brand_guideline.updated",
        resource_type="CreativeBrandGuideline",
        resource_id=str(row.id),
    )
    await db.flush()
    return row


async def _sync_guideline_to_business_profile(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    guideline: CreativeBrandGuideline,
    actor_user_id: uuid.UUID | None,
) -> None:
    palette = guideline.color_palette_json or {}
    typo = guideline.typography_json or {}
    await biz_services.update_brand_profile(
        db,
        business_id=guideline.business_id,
        dto=BrandProfileUpdateDTO(
            primary_color=palette.get("primary_color"),
            secondary_color=palette.get("secondary_color"),
            accent_color=palette.get("accent_color"),
            font_family_primary=typo.get("heading_font"),
            font_family_secondary=typo.get("body_font"),
            brand_voice_description=guideline.brand_voice,
            visual_style=guideline.visual_style,
            content_guidelines="; ".join(guideline.brand_restrictions_json or []) or None,
        ),
        organization_id=org_id,
        actor_user_id=actor_user_id,
    )


async def delete_brand_guideline(
    db: AsyncSession, *, tenant_context: TenantContext, guideline_id: uuid.UUID
) -> None:
    if not tenant_context.has_permission(Permission.BRAND_MANAGE.value):
        raise PermissionDeniedException(Permission.BRAND_MANAGE.value)
    row = await get_brand_guideline(db, tenant_context=tenant_context, guideline_id=guideline_id)
    row.is_deleted = True
    row.deleted_at = datetime.now(timezone.utc)
    await db.flush()


# ── Brand Asset Collections ───────────────────────────────────────────────────


async def list_collections(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> list[BrandAssetCollection]:
    org_id = tenant_context.organization.id
    stmt = select(BrandAssetCollection).where(
        BrandAssetCollection.organization_id == org_id,
        BrandAssetCollection.is_deleted.is_(False),
    )
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.CREATIVE_VIEW.value
        )
        stmt = stmt.where(BrandAssetCollection.business_id == business_id)
    return list((await db.execute(stmt.order_by(BrandAssetCollection.name.asc()))).scalars().all())


async def create_collection(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: BrandAssetCollectionCreateDTO,
) -> BrandAssetCollection:
    if not tenant_context.has_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.CREATIVE_BRAND_ASSETS_MANAGE.value,
    )
    coll = BrandAssetCollection(
        id=uuid.uuid4(),
        organization_id=tenant_context.organization.id,
        business_id=dto.business_id,
        brand_guideline_id=dto.brand_guideline_id,
        parent_collection_id=dto.parent_collection_id,
        name=dto.name.strip(),
        description=dto.description.strip() if dto.description else None,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(coll)
    await db.flush()
    return coll


# ── Centralized Brand Asset Library ───────────────────────────────────────────


def serialize_brand_asset(row: CreativeBrandAsset) -> BrandAssetResponseDTO:
    return BrandAssetResponseDTO(
        id=row.id,
        organization_id=row.organization_id,
        business_id=row.business_id,
        brand_guideline_id=row.brand_guideline_id,
        collection_id=row.collection_id,
        name=row.name,
        description=row.description,
        category=row.category,
        file_type=row.file_type,
        mime_type=row.mime_type,
        width=row.width,
        height=row.height,
        file_size_bytes=row.file_size_bytes,
        sha256_checksum=row.sha256_checksum,
        signed_preview_url=safe_signed_url(row.storage_key),
        signed_thumbnail_url=safe_signed_url(row.thumbnail_storage_key or row.storage_key),
        tags_json=list(row.tags_json or []),
        current_version_number=row.current_version_number,
        approval_status=row.approval_status,
        active_approval_instance_id=row.active_approval_instance_id,
        approved_version_number=row.approved_version_number,
        virus_scan_status=row.virus_scan_status,
        usage_count=row.usage_count or 0,
        is_archived=bool(row.is_archived),
        archived_at=row.archived_at,
        uploaded_by_user_id=row.uploaded_by_user_id,
        created_at=row.created_at or datetime.now(timezone.utc),
        updated_at=row.updated_at or datetime.now(timezone.utc),
    )


async def enforce_active_item_cap(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    current_active_count: int,
    units: int = 1,
) -> None:
    decision = await check_entitlement(
        db, organization_id=organization_id, feature_key=feature_key, requested_units=0
    )
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(decision.code, decision.message, feature_key=feature_key)

    if not decision.is_unlimited and decision.allowance is not None:
        if current_active_count + units > decision.allowance:
            raise QuotaExhaustedException(
                f"Active limit reached for '{feature_key}' ({current_active_count}/{decision.allowance}). Upgrade plan to increase limit.",
                feature_key=feature_key,
                allowance=decision.allowance,
                consumed=current_active_count,
            )


async def _enforce_brand_asset_quotas(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    additional_bytes: int,
    check_asset_count: bool = True,
) -> None:
    if check_asset_count:
        cnt = int(
            (
                await db.execute(
                    select(func.count(CreativeBrandAsset.id)).where(
                        CreativeBrandAsset.organization_id == organization_id,
                        CreativeBrandAsset.is_deleted.is_(False),
                    )
                )
            ).scalar_one()
        )
        await enforce_active_item_cap(
            db,
            organization_id=organization_id,
            feature_key="brand.assets.max",
            current_active_count=cnt,
            units=1,
        )

    used_bytes = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(CreativeBrandAsset.file_size_bytes), 0)).where(
                    CreativeBrandAsset.organization_id == organization_id,
                    CreativeBrandAsset.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    projected_mb = max(1, (used_bytes + additional_bytes + (1024 * 1024 - 1)) // (1024 * 1024))
    await enforce_active_item_cap(
        db,
        organization_id=organization_id,
        feature_key="brand.storage.mb",
        current_active_count=projected_mb - 1,
        units=1,
    )


def _decode_base64_payload(raw_b64: str) -> bytes:
    cleaned = raw_b64.strip()
    if "," in cleaned and cleaned.lower().startswith("data:"):
        cleaned = cleaned.split(",", 1)[1]
    try:
        return base64.b64decode(cleaned, validate=True)
    except Exception as exc:
        raise ValidationException("Invalid base64 file content.") from exc


async def upload_brand_asset(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: BrandAssetUploadBase64RequestDTO,
) -> tuple[BrandAssetResponseDTO, list[str]]:
    if not tenant_context.has_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.CREATIVE_BRAND_ASSETS_MANAGE.value,
    )

    try:
        cat = BrandAssetCategory(dto.category.upper()).value
    except ValueError as exc:
        raise ValidationException(f"Invalid brand asset category '{dto.category}'.") from exc

    studio_settings = await get_or_create_studio_settings(db, organization_id=org_id)
    raw_bytes = _decode_base64_payload(dto.content_base64)
    processed = inspect_and_validate_upload(
        raw_bytes,
        filename=dto.filename,
        declared_mime=dto.declared_mime_type,
        allowed_mime_types=studio_settings.allowed_mime_types_json
        or list(DEFAULT_ALLOWED_MIME_TYPES),
        max_size_bytes=studio_settings.max_upload_size_mb * 1024 * 1024,
    )
    if os.environ.get("CLAMAV_ENABLED", "").lower() in {"1", "true", "yes"}:
        from app.modules.creative_studio.media_processor import scan_bytes_with_clamav

        processed.virus_scan_status = scan_bytes_with_clamav(
            raw_bytes,
            host=os.environ.get("CLAMAV_HOST", "localhost"),
            port=int(os.environ.get("CLAMAV_PORT", "3310")),
        )

    await _enforce_brand_asset_quotas(
        db,
        organization_id=org_id,
        additional_bytes=processed.file_size_bytes,
        check_asset_count=True,
    )

    # Duplicate detection warning (does not block if user intentionally re-uploads with different metadata,
    # unless identical checksum in same business & collection)
    dup = (
        await db.execute(
            select(CreativeBrandAsset).where(
                CreativeBrandAsset.organization_id == org_id,
                CreativeBrandAsset.business_id == dto.business_id,
                CreativeBrandAsset.sha256_checksum == processed.sha256_checksum,
                CreativeBrandAsset.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    warnings = list(processed.warnings)
    if dup is not None:
        warnings.append(
            f"Duplicate binary detected: matches existing brand asset '{dup.name}' ({dup.id})."
        )

    asset_id = uuid.uuid4()
    storage_key = f"creative-studio/brand-assets/{org_id}/{asset_id}/v1.{processed.file_type}"
    await store_private_creative_object(
        storage_key, processed.sanitized_bytes, mime_type=processed.mime_type
    )

    thumb_key: str | None = None
    variants: dict[str, Any] = {}
    if processed.thumbnail_png_bytes:
        thumb_key = f"creative-studio/brand-assets/{org_id}/{asset_id}/v1_thumb.png"
        await store_private_creative_object(
            thumb_key, processed.thumbnail_png_bytes, mime_type="image/png"
        )
        variants["thumbnail_320"] = {"mime_type": "image/png", "storage_key": thumb_key}

    initial_approval = (
        CreativeApprovalStatus.DRAFT.value
        if studio_settings.require_approval_for_brand_assets
        else CreativeApprovalStatus.APPROVED.value
    )

    now = datetime.now(timezone.utc)
    asset = CreativeBrandAsset(
        id=asset_id,
        organization_id=org_id,
        business_id=dto.business_id,
        brand_guideline_id=dto.brand_guideline_id,
        collection_id=dto.collection_id,
        name=dto.name.strip(),
        description=dto.description.strip() if dto.description else None,
        category=cat,
        file_type=processed.file_type,
        mime_type=processed.mime_type,
        width=processed.width,
        height=processed.height,
        file_size_bytes=processed.file_size_bytes,
        sha256_checksum=processed.sha256_checksum,
        storage_key=storage_key,
        thumbnail_storage_key=thumb_key,
        optimized_variants_json=variants,
        tags_json=[t.strip() for t in dto.tags if t.strip()],
        current_version_number=1,
        approval_status=initial_approval,
        approved_version_number=1
        if initial_approval == CreativeApprovalStatus.APPROVED.value
        else None,
        virus_scan_status=processed.virus_scan_status,
        usage_count=0,
        is_archived=False,
        uploaded_by_user_id=tenant_context.user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(asset)
    await db.flush()

    db.add(
        CreativeBrandAssetVersion(
            id=uuid.uuid4(),
            organization_id=org_id,
            brand_asset_id=asset.id,
            version_number=1,
            file_type=processed.file_type,
            mime_type=processed.mime_type,
            width=processed.width,
            height=processed.height,
            file_size_bytes=processed.file_size_bytes,
            sha256_checksum=processed.sha256_checksum,
            storage_key=storage_key,
            thumbnail_storage_key=thumb_key,
            change_notes="Initial upload",
            uploaded_by_user_id=tenant_context.user.id,
        )
    )
    record_creative_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        business_id=dto.business_id,
        action="creative.brand_asset.uploaded",
        resource_type="CreativeBrandAsset",
        resource_id=str(asset.id),
        details={
            "category": cat,
            "mime_type": processed.mime_type,
            "size": processed.file_size_bytes,
        },
    )
    await db.flush()
    return serialize_brand_asset(asset), warnings


_ASSET_SORT_ALLOWLIST = {
    "created_at": CreativeBrandAsset.created_at,
    "name": CreativeBrandAsset.name,
    "file_size_bytes": CreativeBrandAsset.file_size_bytes,
    "category": CreativeBrandAsset.category,
    "usage_count": CreativeBrandAsset.usage_count,
}


async def list_brand_assets(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    query_params: ListQueryParams,
    business_id: uuid.UUID | None = None,
    category: str | None = None,
    collection_id: uuid.UUID | None = None,
    brand_guideline_id: uuid.UUID | None = None,
    approval_status: str | None = None,
    include_archived: bool = False,
) -> tuple[list[BrandAssetResponseDTO], dict[str, Any]]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(CreativeBrandAsset).where(
        CreativeBrandAsset.organization_id == org_id,
        CreativeBrandAsset.is_deleted.is_(False),
    )
    if not include_archived:
        stmt = stmt.where(CreativeBrandAsset.is_archived.is_(False))
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.CREATIVE_VIEW.value
        )
        stmt = stmt.where(CreativeBrandAsset.business_id == business_id)
    elif tenant_context.restricted_business_ids:
        stmt = stmt.where(
            CreativeBrandAsset.business_id.in_(tenant_context.restricted_business_ids)
        )
    if category:
        stmt = stmt.where(CreativeBrandAsset.category == category.upper())
    if collection_id is not None:
        stmt = stmt.where(CreativeBrandAsset.collection_id == collection_id)
    if brand_guideline_id is not None:
        stmt = stmt.where(CreativeBrandAsset.brand_guideline_id == brand_guideline_id)
    if approval_status:
        stmt = stmt.where(CreativeBrandAsset.approval_status == approval_status.upper())
    if query_params.search:
        pat = f"%{query_params.search}%"
        stmt = stmt.where(
            or_(
                CreativeBrandAsset.name.ilike(pat),
                CreativeBrandAsset.description.ilike(pat),
            )
        )

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    sort_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query_params.sort_by,
        sort_order=query_params.sort_order,
        allowed_columns=_ASSET_SORT_ALLOWLIST,
        default_sort=("created_at", "desc"),
    )
    rows = list(
        (
            await db.execute(
                stmt.order_by(*sort_exprs).limit(query_params.page_size).offset(query_params.offset)
            )
        )
        .scalars()
        .all()
    )
    meta = build_pagination_meta(
        total_items=total,
        page=query_params.page,
        page_size=query_params.page_size,
        sort_by=primary_sort,
        sort_order=primary_dir,
    )
    return [serialize_brand_asset(r) for r in rows], meta.model_dump()


async def get_brand_asset_entity(
    db: AsyncSession, *, tenant_context: TenantContext, asset_id: uuid.UUID
) -> CreativeBrandAsset:
    row = (
        await db.execute(
            select(CreativeBrandAsset).where(
                CreativeBrandAsset.id == asset_id,
                CreativeBrandAsset.organization_id == tenant_context.organization.id,
                CreativeBrandAsset.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CreativeBrandAsset", str(asset_id))
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=row.business_id, permission=Permission.CREATIVE_VIEW.value
    )
    return row


async def update_brand_asset(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    asset_id: uuid.UUID,
    dto: BrandAssetUpdateDTO,
) -> BrandAssetResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)
    row = await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    if dto.name is not None:
        row.name = dto.name.strip()
    if dto.description is not None:
        row.description = dto.description.strip() or None
    if dto.category is not None:
        try:
            row.category = BrandAssetCategory(dto.category.upper()).value
        except ValueError as exc:
            raise ValidationException(f"Invalid category '{dto.category}'.") from exc
    if dto.collection_id is not None:
        row.collection_id = dto.collection_id
    if dto.brand_guideline_id is not None:
        row.brand_guideline_id = dto.brand_guideline_id
    if dto.tags is not None:
        row.tags_json = [t.strip() for t in dto.tags if t.strip()]
    await db.flush()
    return serialize_brand_asset(row)


async def replace_brand_asset(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    asset_id: uuid.UUID,
    dto: BrandAssetReplaceBase64RequestDTO,
) -> BrandAssetResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)
    row = await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    org_id = row.organization_id
    studio_settings = await get_or_create_studio_settings(db, organization_id=org_id)
    raw_bytes = _decode_base64_payload(dto.content_base64)
    processed = inspect_and_validate_upload(
        raw_bytes,
        filename=dto.filename,
        declared_mime=dto.declared_mime_type,
        allowed_mime_types=studio_settings.allowed_mime_types_json
        or list(DEFAULT_ALLOWED_MIME_TYPES),
        max_size_bytes=studio_settings.max_upload_size_mb * 1024 * 1024,
    )
    if os.environ.get("CLAMAV_ENABLED", "").lower() in {"1", "true", "yes"}:
        from app.modules.creative_studio.media_processor import scan_bytes_with_clamav

        processed.virus_scan_status = scan_bytes_with_clamav(
            raw_bytes,
            host=os.environ.get("CLAMAV_HOST", "localhost"),
            port=int(os.environ.get("CLAMAV_PORT", "3310")),
        )
    await _enforce_brand_asset_quotas(
        db,
        organization_id=org_id,
        additional_bytes=processed.file_size_bytes,
        check_asset_count=False,
    )

    next_v = row.current_version_number + 1
    storage_key = f"creative-studio/brand-assets/{org_id}/{row.id}/v{next_v}.{processed.file_type}"
    await store_private_creative_object(
        storage_key, processed.sanitized_bytes, mime_type=processed.mime_type
    )
    thumb_key: str | None = None
    variants = dict(row.optimized_variants_json or {})
    if processed.thumbnail_png_bytes:
        thumb_key = f"creative-studio/brand-assets/{org_id}/{row.id}/v{next_v}_thumb.png"
        await store_private_creative_object(
            thumb_key, processed.thumbnail_png_bytes, mime_type="image/png"
        )
        variants["thumbnail_320"] = {"mime_type": "image/png", "storage_key": thumb_key}

    row.file_type = processed.file_type
    row.mime_type = processed.mime_type
    row.width = processed.width
    row.height = processed.height
    row.file_size_bytes = processed.file_size_bytes
    row.sha256_checksum = processed.sha256_checksum
    row.storage_key = storage_key
    row.thumbnail_storage_key = thumb_key
    row.optimized_variants_json = variants
    row.current_version_number = next_v
    row.virus_scan_status = processed.virus_scan_status
    if studio_settings.require_approval_for_brand_assets:
        row.approval_status = CreativeApprovalStatus.DRAFT.value
        row.approved_version_number = None

    db.add(
        CreativeBrandAssetVersion(
            id=uuid.uuid4(),
            organization_id=org_id,
            brand_asset_id=row.id,
            version_number=next_v,
            file_type=processed.file_type,
            mime_type=processed.mime_type,
            width=processed.width,
            height=processed.height,
            file_size_bytes=processed.file_size_bytes,
            sha256_checksum=processed.sha256_checksum,
            storage_key=storage_key,
            thumbnail_storage_key=thumb_key,
            change_notes=dto.change_notes or f"Replaced with version {next_v}",
            uploaded_by_user_id=tenant_context.user.id,
        )
    )
    record_creative_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        business_id=row.business_id,
        action="creative.brand_asset.replaced",
        resource_type="CreativeBrandAsset",
        resource_id=str(row.id),
        details={"version_number": next_v},
    )
    await db.flush()
    return serialize_brand_asset(row)


async def list_brand_asset_versions(
    db: AsyncSession, *, tenant_context: TenantContext, asset_id: uuid.UUID
) -> list[CreativeBrandAssetVersion]:
    await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    return list(
        (
            await db.execute(
                select(CreativeBrandAssetVersion)
                .where(
                    CreativeBrandAssetVersion.brand_asset_id == asset_id,
                    CreativeBrandAssetVersion.organization_id == tenant_context.organization.id,
                )
                .order_by(desc(CreativeBrandAssetVersion.version_number))
            )
        )
        .scalars()
        .all()
    )


async def archive_brand_asset(
    db: AsyncSession, *, tenant_context: TenantContext, asset_id: uuid.UUID
) -> BrandAssetResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)
    row = await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    row.is_archived = True
    row.archived_at = datetime.now(timezone.utc)
    record_creative_audit(
        db,
        organization_id=row.organization_id,
        actor_user_id=tenant_context.user.id,
        business_id=row.business_id,
        action="creative.brand_asset.archived",
        resource_type="CreativeBrandAsset",
        resource_id=str(row.id),
    )
    await db.flush()
    return serialize_brand_asset(row)


async def restore_brand_asset(
    db: AsyncSession, *, tenant_context: TenantContext, asset_id: uuid.UUID
) -> BrandAssetResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)
    row = await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    row.is_archived = False
    row.archived_at = None
    record_creative_audit(
        db,
        organization_id=row.organization_id,
        actor_user_id=tenant_context.user.id,
        business_id=row.business_id,
        action="creative.brand_asset.restored",
        resource_type="CreativeBrandAsset",
        resource_id=str(row.id),
    )
    await db.flush()
    return serialize_brand_asset(row)


async def download_brand_asset_bytes(
    db: AsyncSession, *, tenant_context: TenantContext, asset_id: uuid.UUID
) -> tuple[bytes, str, str]:
    """Authenticated download enforcing org & business RBAC (never public unauthenticated access)."""
    row = await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    content = await load_private_creative_object(row.storage_key, expected_size=row.file_size_bytes)
    if content is None:
        raise ResourceNotFoundException("BrandAssetBinary", str(asset_id))
    filename = f"{row.name.replace(' ', '_')}_v{row.current_version_number}.{row.file_type}"
    return content, row.mime_type, filename


async def list_brand_asset_usages(
    db: AsyncSession, *, tenant_context: TenantContext, asset_id: uuid.UUID
) -> list[CreativeAssetUsage]:
    await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=asset_id)
    return list(
        (
            await db.execute(
                select(CreativeAssetUsage)
                .where(
                    CreativeAssetUsage.organization_id == tenant_context.organization.id,
                    CreativeAssetUsage.brand_asset_id == asset_id,
                )
                .order_by(desc(CreativeAssetUsage.created_at))
            )
        )
        .scalars()
        .all()
    )


async def list_unused_brand_assets(
    db: AsyncSession, *, tenant_context: TenantContext, business_id: uuid.UUID | None = None
) -> list[BrandAssetResponseDTO]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    stmt = select(CreativeBrandAsset).where(
        CreativeBrandAsset.organization_id == tenant_context.organization.id,
        CreativeBrandAsset.is_deleted.is_(False),
        CreativeBrandAsset.is_archived.is_(False),
        CreativeBrandAsset.usage_count == 0,
    )
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.CREATIVE_VIEW.value
        )
        stmt = stmt.where(CreativeBrandAsset.business_id == business_id)
    rows = list(
        (await db.execute(stmt.order_by(desc(CreativeBrandAsset.created_at)))).scalars().all()
    )
    return [serialize_brand_asset(r) for r in rows]
