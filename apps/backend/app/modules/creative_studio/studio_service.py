"""
Creative Studio Core Service: Design Templates, Visual Documents, Multi-Platform Adaptation,
AI Wizard & Recommendations, Capability-Gated Image Editing, Exports, Campaign/Calendar Links,
Approvals Invalidation, Creative Analytics & Usage Dashboard (Prompt 37).
"""

from __future__ import annotations

import base64
import copy
import hashlib
import uuid
from typing import Any

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, build_pagination_meta, resolve_sort_expressions
from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import (
    confirm_usage,
    release_reservation,
    reserve_quota,
)
from app.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from app.core.tenancy import TenantContext
from app.modules.ai_engine.brand_context import assemble_brand_context
from app.modules.ai_engine.gateway import (
    compute_verified_cost_usd,
    execute_image_operation_with_failover,
    execute_image_with_failover,
    execute_text_with_failover,
)
from app.modules.ai_engine.guardrails import sanitize_and_screen_user_input
from app.modules.ai_engine.models import (
    AiGeneratedMediaAsset,
    AiModality,
    AiModel,
    AiUsageRecord,
)
from app.modules.ai_engine.ports import (
    AiGenerationRequest,
    AiImageEditOperation,
    AiImageGenerationRequest,
    AiImageOperationRequest,
)
from app.modules.approvals.models import ApprovalInstance, ApprovalLifecycleStatus
from app.modules.billing.models import CustomerSubscription, PlanFeature, UsageAggregate
from app.modules.business import services as biz_services
from app.modules.campaigns.models import Campaign, CampaignAssetLink
from app.modules.creative_studio.brand_service import (
    enforce_active_item_cap,
    get_brand_asset_entity,
    get_brand_guideline,
    get_or_create_studio_settings,
    load_private_creative_object,
    record_creative_audit,
    safe_signed_url,
    store_private_creative_object,
)
from app.modules.creative_studio.exporters import render_creative_export
from app.modules.creative_studio.media_processor import compute_aspect_ratio_label
from app.modules.creative_studio.models import (
    CreativeApprovalStatus,
    CreativeAssetUsage,
    CreativeBrandAsset,
    CreativeCategory,
    CreativeDesignTemplate,
    CreativeDesignTemplateVersion,
    CreativeDocument,
    CreativeDocumentStatus,
    CreativeDocumentVersion,
    CreativeExport,
    CreativeProject,
    CreativeSystemTemplate,
    DesignTemplateCategory,
)
from app.modules.creative_studio.presets import (
    DEFAULT_SYSTEM_TEMPLATES,
    FORMAT_BY_KEY,
    adapt_canvas_to_format,
    build_default_canvas,
)
from app.modules.creative_studio.schemas import (
    AiCreativeRecommendationsRequestDTO,
    AiImageEditOperationRequestDTO,
    CreativeAttachCampaignRequestDTO,
    CreativeDocumentAdaptRequestDTO,
    CreativeDocumentCreateDTO,
    CreativeDocumentUpdateDTO,
    CreativeExportRequestDTO,
    CreativeExportResponseDTO,
    CreativeProjectCreateDTO,
    CreativeProjectUpdateDTO,
    CreativeScheduleLinkRequestDTO,
    CreativeWizardGenerateRequestDTO,
    DesignTemplateCreateDTO,
    DesignTemplateResponseDTO,
    DesignTemplateUpdateDTO,
)
from app.modules.publishing.models import (
    ContentSchedule,
    PublishingMediaAsset,
    PublishingMediaKind,
    PublishingMediaState,
)

# ── System Template Seeding & Template Gallery ────────────────────────────────


async def ensure_system_templates_seeded(db: AsyncSession) -> None:
    for spec in DEFAULT_SYSTEM_TEMPLATES:
        existing = (
            await db.execute(
                select(CreativeSystemTemplate).where(
                    CreativeSystemTemplate.template_key == spec["template_key"]
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                CreativeSystemTemplate(
                    id=uuid.uuid4(),
                    template_key=spec["template_key"],
                    name=spec["name"],
                    description=spec["description"],
                    category=spec["category"],
                    target_platform=spec["target_platform"],
                    format_preset=spec["format_preset"],
                    width=spec["width"],
                    height=spec["height"],
                    aspect_ratio=spec["aspect_ratio"],
                    tags_json=spec["tags_json"],
                    design_json=spec["design_json"],
                    version=1,
                    is_active=True,
                )
            )
    await db.flush()


async def list_design_templates(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    category: str | None = None,
    platform: str | None = None,
    brand_guideline_id: uuid.UUID | None = None,
    search: str | None = None,
    favorites_only: bool = False,
    include_system: bool = True,
) -> list[DesignTemplateResponseDTO]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    await ensure_system_templates_seeded(db)
    org_id = tenant_context.organization.id

    stmt = select(CreativeDesignTemplate).where(
        CreativeDesignTemplate.organization_id == org_id,
        CreativeDesignTemplate.is_deleted.is_(False),
    )
    if category:
        stmt = stmt.where(CreativeDesignTemplate.category == category.upper())
    if platform:
        stmt = stmt.where(CreativeDesignTemplate.target_platform == platform.lower())
    if brand_guideline_id is not None:
        stmt = stmt.where(CreativeDesignTemplate.brand_guideline_id == brand_guideline_id)
    if favorites_only:
        stmt = stmt.where(CreativeDesignTemplate.is_favorite.is_(True))
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                CreativeDesignTemplate.name.ilike(pat),
                CreativeDesignTemplate.description.ilike(pat),
            )
        )
    tenant_rows = list(
        (await db.execute(stmt.order_by(desc(CreativeDesignTemplate.created_at)))).scalars().all()
    )
    out: list[DesignTemplateResponseDTO] = [
        DesignTemplateResponseDTO(
            id=r.id,
            is_system=False,
            organization_id=r.organization_id,
            business_id=r.business_id,
            brand_guideline_id=r.brand_guideline_id,
            name=r.name,
            description=r.description,
            category=r.category,
            target_platform=r.target_platform,
            format_preset=r.format_preset,
            width=r.width,
            height=r.height,
            aspect_ratio=r.aspect_ratio,
            tags_json=list(r.tags_json or []),
            design_json=dict(r.design_json or {}),
            is_favorite=r.is_favorite,
            current_version_number=r.current_version_number,
            approval_status=r.approval_status,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in tenant_rows
    ]

    if include_system and not favorites_only and brand_guideline_id is None:
        sys_stmt = select(CreativeSystemTemplate).where(CreativeSystemTemplate.is_active.is_(True))
        if category:
            sys_stmt = sys_stmt.where(CreativeSystemTemplate.category == category.upper())
        if platform:
            sys_stmt = sys_stmt.where(CreativeSystemTemplate.target_platform == platform.lower())
        if search and search.strip():
            pat = f"%{search.strip()}%"
            sys_stmt = sys_stmt.where(
                or_(
                    CreativeSystemTemplate.name.ilike(pat),
                    CreativeSystemTemplate.description.ilike(pat),
                )
            )
        sys_rows = list(
            (await db.execute(sys_stmt.order_by(CreativeSystemTemplate.name.asc()))).scalars().all()
        )
        for sr in sys_rows:
            out.append(
                DesignTemplateResponseDTO(
                    id=sr.id,
                    is_system=True,
                    organization_id=None,
                    business_id=None,
                    brand_guideline_id=None,
                    name=sr.name,
                    description=sr.description,
                    category=sr.category,
                    target_platform=sr.target_platform,
                    format_preset=sr.format_preset,
                    width=sr.width,
                    height=sr.height,
                    aspect_ratio=sr.aspect_ratio,
                    tags_json=list(sr.tags_json or []),
                    design_json=dict(sr.design_json or {}),
                    is_favorite=False,
                    current_version_number=sr.version,
                    approval_status="APPROVED",
                    created_at=sr.created_at,
                    updated_at=sr.updated_at,
                )
            )
    return out


async def create_design_template(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: DesignTemplateCreateDTO,
    source_system_template_id: uuid.UUID | None = None,
    source_template_id: uuid.UUID | None = None,
) -> DesignTemplateResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_TEMPLATES_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_TEMPLATES_MANAGE.value)
    org_id = tenant_context.organization.id
    if dto.business_id is not None:
        await biz_services.authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.CREATIVE_TEMPLATES_MANAGE.value,
        )

    try:
        cat = DesignTemplateCategory(dto.category.upper()).value
    except ValueError as exc:
        raise ValidationException(f"Invalid design template category '{dto.category}'.") from exc

    active_count = int(
        (
            await db.execute(
                select(func.count(CreativeDesignTemplate.id)).where(
                    CreativeDesignTemplate.organization_id == org_id,
                    CreativeDesignTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    await enforce_active_item_cap(
        db,
        organization_id=org_id,
        feature_key="creative.templates.max",
        current_active_count=active_count,
        units=1,
    )

    canvas = dto.design_json or build_default_canvas(width=dto.width, height=dto.height)
    tpl = CreativeDesignTemplate(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        brand_guideline_id=dto.brand_guideline_id,
        source_system_template_id=source_system_template_id,
        source_template_id=source_template_id,
        name=dto.name.strip(),
        description=dto.description.strip() if dto.description else None,
        category=cat,
        target_platform=dto.target_platform.lower(),
        format_preset=dto.format_preset,
        width=dto.width,
        height=dto.height,
        aspect_ratio=dto.aspect_ratio or compute_aspect_ratio_label(dto.width, dto.height),
        tags_json=[t.strip() for t in dto.tags if t.strip()],
        design_json=canvas,
        current_version_number=1,
        approval_status=CreativeApprovalStatus.DRAFT.value,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(tpl)
    await db.flush()
    db.add(
        CreativeDesignTemplateVersion(
            id=uuid.uuid4(),
            organization_id=org_id,
            template_id=tpl.id,
            version_number=1,
            design_json=canvas,
            change_notes="Initial template version",
            created_by_user_id=tenant_context.user.id,
        )
    )
    record_creative_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        business_id=dto.business_id,
        action="creative.template.created",
        resource_type="CreativeDesignTemplate",
        resource_id=str(tpl.id),
    )
    await db.flush()
    return DesignTemplateResponseDTO(
        id=tpl.id,
        is_system=False,
        organization_id=tpl.organization_id,
        business_id=tpl.business_id,
        brand_guideline_id=tpl.brand_guideline_id,
        name=tpl.name,
        description=tpl.description,
        category=tpl.category,
        target_platform=tpl.target_platform,
        format_preset=tpl.format_preset,
        width=tpl.width,
        height=tpl.height,
        aspect_ratio=tpl.aspect_ratio,
        tags_json=list(tpl.tags_json or []),
        design_json=dict(tpl.design_json or {}),
        is_favorite=tpl.is_favorite,
        current_version_number=tpl.current_version_number,
        approval_status=tpl.approval_status,
        created_at=tpl.created_at,
        updated_at=tpl.updated_at,
    )


async def update_design_template(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    template_id: uuid.UUID,
    dto: DesignTemplateUpdateDTO,
) -> DesignTemplateResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_TEMPLATES_MANAGE.value):
        raise PermissionDeniedException(Permission.CREATIVE_TEMPLATES_MANAGE.value)
    tpl = (
        await db.execute(
            select(CreativeDesignTemplate).where(
                CreativeDesignTemplate.id == template_id,
                CreativeDesignTemplate.organization_id == tenant_context.organization.id,
                CreativeDesignTemplate.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if tpl is None:
        raise ResourceNotFoundException("CreativeDesignTemplate", str(template_id))

    if dto.name is not None:
        tpl.name = dto.name.strip()
    if dto.description is not None:
        tpl.description = dto.description.strip() or None
    if dto.category is not None:
        tpl.category = DesignTemplateCategory(dto.category.upper()).value
    if dto.target_platform is not None:
        tpl.target_platform = dto.target_platform.lower()
    if dto.tags is not None:
        tpl.tags_json = [t.strip() for t in dto.tags if t.strip()]
    if dto.is_favorite is not None:
        tpl.is_favorite = dto.is_favorite
    if dto.design_json is not None:
        tpl.design_json = dto.design_json
        next_v = tpl.current_version_number + 1
        tpl.current_version_number = next_v
        if tpl.approval_status == CreativeApprovalStatus.APPROVED.value:
            tpl.approval_status = CreativeApprovalStatus.DRAFT.value
            tpl.approved_version_number = None
        db.add(
            CreativeDesignTemplateVersion(
                id=uuid.uuid4(),
                organization_id=tpl.organization_id,
                template_id=tpl.id,
                version_number=next_v,
                design_json=dto.design_json,
                change_notes=dto.change_notes or f"Updated to version {next_v}",
                created_by_user_id=tenant_context.user.id,
            )
        )
    await db.flush()
    return DesignTemplateResponseDTO(
        id=tpl.id,
        is_system=False,
        organization_id=tpl.organization_id,
        business_id=tpl.business_id,
        brand_guideline_id=tpl.brand_guideline_id,
        name=tpl.name,
        description=tpl.description,
        category=tpl.category,
        target_platform=tpl.target_platform,
        format_preset=tpl.format_preset,
        width=tpl.width,
        height=tpl.height,
        aspect_ratio=tpl.aspect_ratio,
        tags_json=list(tpl.tags_json or []),
        design_json=dict(tpl.design_json or {}),
        is_favorite=tpl.is_favorite,
        current_version_number=tpl.current_version_number,
        approval_status=tpl.approval_status,
        created_at=tpl.created_at,
        updated_at=tpl.updated_at,
    )


async def duplicate_design_template(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    template_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
) -> DesignTemplateResponseDTO:
    """Duplicates either a global system template or a tenant's own template into a new tenant template."""
    await ensure_system_templates_seeded(db)
    org_id = tenant_context.organization.id
    tenant_tpl = (
        await db.execute(
            select(CreativeDesignTemplate).where(
                CreativeDesignTemplate.id == template_id,
                CreativeDesignTemplate.organization_id == org_id,
                CreativeDesignTemplate.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if tenant_tpl is not None:
        return await create_design_template(
            db,
            tenant_context=tenant_context,
            dto=DesignTemplateCreateDTO(
                business_id=business_id or tenant_tpl.business_id,
                brand_guideline_id=tenant_tpl.brand_guideline_id,
                name=f"{tenant_tpl.name} (Copy)",
                description=tenant_tpl.description,
                category=tenant_tpl.category,
                target_platform=tenant_tpl.target_platform,
                format_preset=tenant_tpl.format_preset,
                width=tenant_tpl.width,
                height=tenant_tpl.height,
                aspect_ratio=tenant_tpl.aspect_ratio,
                tags=list(tenant_tpl.tags_json or []),
                design_json=copy.deepcopy(tenant_tpl.design_json or {}),
            ),
            source_template_id=tenant_tpl.id,
        )

    sys_tpl = (
        await db.execute(
            select(CreativeSystemTemplate).where(
                CreativeSystemTemplate.id == template_id,
                CreativeSystemTemplate.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if sys_tpl is None:
        raise ResourceNotFoundException("CreativeDesignTemplate", str(template_id))
    return await create_design_template(
        db,
        tenant_context=tenant_context,
        dto=DesignTemplateCreateDTO(
            business_id=business_id,
            name=f"{sys_tpl.name} (Custom)",
            description=sys_tpl.description,
            category=sys_tpl.category,
            target_platform=sys_tpl.target_platform,
            format_preset=sys_tpl.format_preset,
            width=sys_tpl.width,
            height=sys_tpl.height,
            aspect_ratio=sys_tpl.aspect_ratio,
            tags=list(sys_tpl.tags_json or []),
            design_json=copy.deepcopy(sys_tpl.design_json or {}),
        ),
        source_system_template_id=sys_tpl.id,
    )


async def list_template_versions(
    db: AsyncSession, *, tenant_context: TenantContext, template_id: uuid.UUID
) -> list[CreativeDesignTemplateVersion]:
    tpl = (
        await db.execute(
            select(CreativeDesignTemplate).where(
                CreativeDesignTemplate.id == template_id,
                CreativeDesignTemplate.organization_id == tenant_context.organization.id,
                CreativeDesignTemplate.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if tpl is None:
        raise ResourceNotFoundException("CreativeDesignTemplate", str(template_id))
    return list(
        (
            await db.execute(
                select(CreativeDesignTemplateVersion)
                .where(
                    CreativeDesignTemplateVersion.template_id == template_id,
                    CreativeDesignTemplateVersion.organization_id == tenant_context.organization.id,
                )
                .order_by(desc(CreativeDesignTemplateVersion.version_number))
            )
        )
        .scalars()
        .all()
    )


# ── Creative Projects ─────────────────────────────────────────────────────────


async def create_project(
    db: AsyncSession, *, tenant_context: TenantContext, dto: CreativeProjectCreateDTO
) -> CreativeProject:
    if not tenant_context.has_permission(Permission.CREATIVE_CREATE.value):
        raise PermissionDeniedException(Permission.CREATIVE_CREATE.value)
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.CREATIVE_CREATE.value,
        location_id=dto.location_id,
    )
    active_count = int(
        (
            await db.execute(
                select(func.count(CreativeProject.id)).where(
                    CreativeProject.organization_id == org_id,
                    CreativeProject.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    await enforce_active_item_cap(
        db,
        organization_id=org_id,
        feature_key="creative.projects.max",
        current_active_count=active_count,
        units=1,
    )

    proj = CreativeProject(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        brand_guideline_id=dto.brand_guideline_id,
        campaign_id=dto.campaign_id,
        name=dto.name.strip(),
        description=dto.description.strip() if dto.description else None,
        objective=dto.objective.strip() if dto.objective else None,
        status="ACTIVE",
        tags_json=[t.strip() for t in dto.tags if t.strip()],
        created_by_user_id=tenant_context.user.id,
    )
    db.add(proj)
    await db.flush()
    record_creative_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        business_id=dto.business_id,
        action="creative.project.created",
        resource_type="CreativeProject",
        resource_id=str(proj.id),
    )
    return proj


async def list_projects(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    query_params: ListQueryParams,
    business_id: uuid.UUID | None = None,
) -> tuple[list[CreativeProject], dict[str, Any]]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(CreativeProject).where(
        CreativeProject.organization_id == org_id,
        CreativeProject.is_deleted.is_(False),
    )
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.CREATIVE_VIEW.value
        )
        stmt = stmt.where(CreativeProject.business_id == business_id)
    if query_params.search:
        pat = f"%{query_params.search}%"
        stmt = stmt.where(
            or_(CreativeProject.name.ilike(pat), CreativeProject.description.ilike(pat))
        )
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    sort_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query_params.sort_by,
        sort_order=query_params.sort_order,
        allowed_columns={"created_at": CreativeProject.created_at, "name": CreativeProject.name},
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
    return rows, meta.model_dump()


async def update_project(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    project_id: uuid.UUID,
    dto: CreativeProjectUpdateDTO,
) -> CreativeProject:
    if not tenant_context.has_permission(Permission.CREATIVE_EDIT.value):
        raise PermissionDeniedException(Permission.CREATIVE_EDIT.value)
    proj = (
        await db.execute(
            select(CreativeProject).where(
                CreativeProject.id == project_id,
                CreativeProject.organization_id == tenant_context.organization.id,
                CreativeProject.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if proj is None:
        raise ResourceNotFoundException("CreativeProject", str(project_id))
    for k, v in dto.model_dump(exclude_unset=True).items():
        if k == "tags" and v is not None:
            proj.tags_json = [t.strip() for t in v if t.strip()]
        else:
            setattr(proj, k, v)
    await db.flush()
    return proj


# ── Visual Design Documents, Versions & Multi-Platform Adaptation ─────────────


async def create_document(
    db: AsyncSession, *, tenant_context: TenantContext, dto: CreativeDocumentCreateDTO
) -> CreativeDocument:
    if not tenant_context.has_permission(Permission.CREATIVE_CREATE.value):
        raise PermissionDeniedException(Permission.CREATIVE_CREATE.value)
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.CREATIVE_CREATE.value,
        location_id=dto.location_id,
    )

    try:
        cat = CreativeCategory(dto.category.upper()).value
    except ValueError as exc:
        raise ValidationException(f"Invalid creative category '{dto.category}'.") from exc

    canvas = dto.canvas_json
    w, h = dto.width, dto.height
    ratio = dto.aspect_ratio
    fmt = dto.format_preset
    platform = dto.target_platform.lower()

    if canvas is None and dto.template_id is not None:
        tpl = (
            await db.execute(
                select(CreativeDesignTemplate).where(
                    CreativeDesignTemplate.id == dto.template_id,
                    CreativeDesignTemplate.organization_id == org_id,
                    CreativeDesignTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if tpl is None:
            raise ResourceNotFoundException("CreativeDesignTemplate", str(dto.template_id))
        canvas = copy.deepcopy(tpl.design_json)
        w, h = tpl.width, tpl.height
        ratio, fmt, platform = tpl.aspect_ratio, tpl.format_preset, tpl.target_platform
    elif canvas is None and dto.system_template_id is not None:
        await ensure_system_templates_seeded(db)
        stpl = (
            await db.execute(
                select(CreativeSystemTemplate).where(
                    CreativeSystemTemplate.id == dto.system_template_id,
                    CreativeSystemTemplate.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if stpl is None:
            raise ResourceNotFoundException("CreativeSystemTemplate", str(dto.system_template_id))
        canvas = copy.deepcopy(stpl.design_json)
        w, h = stpl.width, stpl.height
        ratio, fmt, platform = stpl.aspect_ratio, stpl.format_preset, stpl.target_platform

    if canvas is None:
        brand_ctx = await assemble_brand_context(
            db, tenant_context=tenant_context, business_id=dto.business_id
        )
        colors = brand_ctx.brand_colors or []
        canvas = build_default_canvas(
            width=w,
            height=h,
            headline=dto.title,
            primary_color=colors[0] if len(colors) > 0 else "#1E293B",
            accent_color=colors[1] if len(colors) > 1 else "#0F766E",
            surface_color="#F8FAFC",
        )

    doc = CreativeDocument(
        id=uuid.uuid4(),
        organization_id=org_id,
        project_id=dto.project_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        brand_guideline_id=dto.brand_guideline_id,
        template_id=dto.template_id,
        system_template_id=dto.system_template_id,
        title=dto.title.strip(),
        category=cat,
        target_platform=platform,
        format_preset=fmt,
        width=w,
        height=h,
        aspect_ratio=ratio or compute_aspect_ratio_label(w, h),
        canvas_json=canvas,
        tags_json=[t.strip() for t in dto.tags if t.strip()],
        status=CreativeDocumentStatus.DRAFT.value,
        approval_status=CreativeApprovalStatus.DRAFT.value,
        current_version_number=1,
        created_by_user_id=tenant_context.user.id,
        updated_by_user_id=tenant_context.user.id,
    )
    db.add(doc)
    await db.flush()
    db.add(
        CreativeDocumentVersion(
            id=uuid.uuid4(),
            organization_id=org_id,
            creative_document_id=doc.id,
            version_number=1,
            width=w,
            height=h,
            canvas_json=canvas,
            change_summary="Initial creative design",
            created_by_user_id=tenant_context.user.id,
        )
    )
    record_creative_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        business_id=dto.business_id,
        action="creative.document.created",
        resource_type="CreativeDocument",
        resource_id=str(doc.id),
    )
    await db.flush()
    return doc


async def get_document(
    db: AsyncSession, *, tenant_context: TenantContext, document_id: uuid.UUID
) -> CreativeDocument:
    row = (
        await db.execute(
            select(CreativeDocument).where(
                CreativeDocument.id == document_id,
                CreativeDocument.organization_id == tenant_context.organization.id,
                CreativeDocument.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CreativeDocument", str(document_id))
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=row.business_id, permission=Permission.CREATIVE_VIEW.value
    )
    return row


async def list_documents(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    query_params: ListQueryParams,
    business_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    platform: str | None = None,
    status_filter: str | None = None,
) -> tuple[list[CreativeDocument], dict[str, Any]]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(CreativeDocument).where(
        CreativeDocument.organization_id == org_id,
        CreativeDocument.is_deleted.is_(False),
    )
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.CREATIVE_VIEW.value
        )
        stmt = stmt.where(CreativeDocument.business_id == business_id)
    elif tenant_context.restricted_business_ids:
        stmt = stmt.where(CreativeDocument.business_id.in_(tenant_context.restricted_business_ids))
    if project_id is not None:
        stmt = stmt.where(CreativeDocument.project_id == project_id)
    if platform:
        stmt = stmt.where(CreativeDocument.target_platform == platform.lower())
    if status_filter:
        stmt = stmt.where(CreativeDocument.status == status_filter.upper())
    if query_params.search:
        pat = f"%{query_params.search}%"
        stmt = stmt.where(CreativeDocument.title.ilike(pat))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    sort_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query_params.sort_by,
        sort_order=query_params.sort_order,
        allowed_columns={
            "created_at": CreativeDocument.created_at,
            "updated_at": CreativeDocument.updated_at,
            "title": CreativeDocument.title,
            "status": CreativeDocument.status,
        },
        default_sort=("updated_at", "desc"),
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
    return rows, meta.model_dump()


async def update_document(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID,
    dto: CreativeDocumentUpdateDTO,
) -> CreativeDocument:
    if not tenant_context.has_permission(Permission.CREATIVE_EDIT.value):
        raise PermissionDeniedException(Permission.CREATIVE_EDIT.value)
    doc = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=doc.business_id, permission=Permission.CREATIVE_EDIT.value
    )

    was_approved = doc.approval_status == CreativeApprovalStatus.APPROVED.value
    if dto.title is not None:
        doc.title = dto.title.strip()
    if dto.category is not None:
        doc.category = CreativeCategory(dto.category.upper()).value
    if dto.target_platform is not None:
        doc.target_platform = dto.target_platform.lower()
    if dto.width is not None:
        doc.width = dto.width
    if dto.height is not None:
        doc.height = dto.height
    doc.aspect_ratio = compute_aspect_ratio_label(doc.width, doc.height)
    if dto.tags is not None:
        doc.tags_json = [t.strip() for t in dto.tags if t.strip()]
    if dto.needs_manual_review is not None:
        doc.needs_manual_review = dto.needs_manual_review

    content_changed = False
    if dto.canvas_json is not None:
        doc.canvas_json = dto.canvas_json
        content_changed = True
    if dto.width is not None or dto.height is not None or dto.title is not None:
        content_changed = True

    if content_changed:
        next_v = doc.current_version_number + 1
        doc.current_version_number = next_v
        db.add(
            CreativeDocumentVersion(
                id=uuid.uuid4(),
                organization_id=doc.organization_id,
                creative_document_id=doc.id,
                version_number=next_v,
                width=doc.width,
                height=doc.height,
                canvas_json=doc.canvas_json,
                change_summary=dto.change_summary or f"Edited creative (v{next_v})",
                created_by_user_id=tenant_context.user.id,
            )
        )
        # Rule: Changes to approved creatives must create a new version and re-enter draft/approval
        if was_approved or doc.approval_status == ApprovalLifecycleStatus.PENDING_APPROVAL.value:
            doc.approval_status = CreativeApprovalStatus.DRAFT.value
            doc.status = CreativeDocumentStatus.DRAFT.value
            doc.approved_version_number = None
            doc.active_approval_instance_id = None

    doc.updated_by_user_id = tenant_context.user.id
    record_creative_audit(
        db,
        organization_id=doc.organization_id,
        actor_user_id=tenant_context.user.id,
        business_id=doc.business_id,
        action="creative.document.updated",
        resource_type="CreativeDocument",
        resource_id=str(doc.id),
        details={
            "version": doc.current_version_number,
            "invalidated_approval": was_approved and content_changed,
        },
    )
    await db.flush()
    return doc


async def list_document_versions(
    db: AsyncSession, *, tenant_context: TenantContext, document_id: uuid.UUID
) -> list[CreativeDocumentVersion]:
    await get_document(db, tenant_context=tenant_context, document_id=document_id)
    return list(
        (
            await db.execute(
                select(CreativeDocumentVersion)
                .where(
                    CreativeDocumentVersion.creative_document_id == document_id,
                    CreativeDocumentVersion.organization_id == tenant_context.organization.id,
                )
                .order_by(desc(CreativeDocumentVersion.version_number))
            )
        )
        .scalars()
        .all()
    )


async def restore_document_version(
    db: AsyncSession, *, tenant_context: TenantContext, document_id: uuid.UUID, version_number: int
) -> CreativeDocument:
    if not tenant_context.has_permission(Permission.CREATIVE_EDIT.value):
        raise PermissionDeniedException(Permission.CREATIVE_EDIT.value)
    doc = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    target_v = (
        await db.execute(
            select(CreativeDocumentVersion).where(
                CreativeDocumentVersion.creative_document_id == document_id,
                CreativeDocumentVersion.organization_id == doc.organization_id,
                CreativeDocumentVersion.version_number == version_number,
            )
        )
    ).scalar_one_or_none()
    if target_v is None:
        raise ResourceNotFoundException("CreativeDocumentVersion", str(version_number))

    next_v = doc.current_version_number + 1
    doc.width = target_v.width
    doc.height = target_v.height
    doc.aspect_ratio = compute_aspect_ratio_label(target_v.width, target_v.height)
    doc.canvas_json = copy.deepcopy(target_v.canvas_json)
    doc.current_version_number = next_v
    doc.status = CreativeDocumentStatus.DRAFT.value
    doc.approval_status = CreativeApprovalStatus.DRAFT.value
    doc.approved_version_number = None
    doc.updated_by_user_id = tenant_context.user.id
    db.add(
        CreativeDocumentVersion(
            id=uuid.uuid4(),
            organization_id=doc.organization_id,
            creative_document_id=doc.id,
            version_number=next_v,
            width=doc.width,
            height=doc.height,
            canvas_json=doc.canvas_json,
            change_summary=f"Restored from version {version_number}",
            created_by_user_id=tenant_context.user.id,
        )
    )
    await db.flush()
    return doc


async def save_document_as_template(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID,
    name: str,
    category: str = "SOCIAL_POST",
) -> DesignTemplateResponseDTO:
    doc = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    return await create_design_template(
        db,
        tenant_context=tenant_context,
        dto=DesignTemplateCreateDTO(
            business_id=doc.business_id,
            brand_guideline_id=doc.brand_guideline_id,
            name=name,
            description=f"Saved from creative '{doc.title}'",
            category=category,
            target_platform=doc.target_platform,
            format_preset=doc.format_preset,
            width=doc.width,
            height=doc.height,
            aspect_ratio=doc.aspect_ratio,
            tags=list(doc.tags_json or []),
            design_json=copy.deepcopy(doc.canvas_json),
        ),
    )


async def adapt_document_multi_platform(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID,
    dto: CreativeDocumentAdaptRequestDTO,
) -> list[CreativeDocument]:
    if not tenant_context.has_permission(Permission.CREATIVE_CREATE.value):
        raise PermissionDeniedException(Permission.CREATIVE_CREATE.value)
    src = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    adapted_docs: list[CreativeDocument] = []
    for tgt in dto.targets:
        preset = FORMAT_BY_KEY.get(tgt.format_preset)
        tw = tgt.width or (int(preset["width"]) if preset else 1080)
        th = tgt.height or (int(preset["height"]) if preset else 1080)
        adapted_canvas, needs_review, warnings = adapt_canvas_to_format(
            src.canvas_json or {},
            target_width=tw,
            target_height=th,
            target_platform=tgt.target_platform,
        )
        child = CreativeDocument(
            id=uuid.uuid4(),
            organization_id=src.organization_id,
            project_id=src.project_id,
            business_id=src.business_id,
            location_id=src.location_id,
            brand_guideline_id=src.brand_guideline_id,
            parent_document_id=src.id,
            title=tgt.title or f"{src.title} ({tgt.target_platform.title()} {tw}x{th})",
            category=src.category,
            target_platform=tgt.target_platform.lower(),
            format_preset=tgt.format_preset,
            width=tw,
            height=th,
            aspect_ratio=compute_aspect_ratio_label(tw, th),
            canvas_json=adapted_canvas,
            tags_json=list(src.tags_json or []),
            needs_manual_review=needs_review,
            adaptation_warnings_json=warnings,
            status=CreativeDocumentStatus.DRAFT.value,
            approval_status=CreativeApprovalStatus.DRAFT.value,
            current_version_number=1,
            created_by_user_id=tenant_context.user.id,
            updated_by_user_id=tenant_context.user.id,
        )
        db.add(child)
        await db.flush()
        db.add(
            CreativeDocumentVersion(
                id=uuid.uuid4(),
                organization_id=src.organization_id,
                creative_document_id=child.id,
                version_number=1,
                width=tw,
                height=th,
                canvas_json=adapted_canvas,
                change_summary=f"Adapted from '{src.title}' ({src.width}x{src.height})",
                created_by_user_id=tenant_context.user.id,
            )
        )
        adapted_docs.append(child)

    record_creative_audit(
        db,
        organization_id=src.organization_id,
        actor_user_id=tenant_context.user.id,
        business_id=src.business_id,
        action="creative.document.adapted",
        resource_type="CreativeDocument",
        resource_id=str(src.id),
        details={"adapted_count": len(adapted_docs)},
    )
    await db.flush()
    return adapted_docs


# ── AI Creative Generation Wizard, Image Editing & Recommendations ────────────


async def wizard_generate_creative(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: CreativeWizardGenerateRequestDTO,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.CREATIVE_CREATE.value):
        raise PermissionDeniedException(Permission.CREATIVE_CREATE.value)
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.CREATIVE_CREATE.value,
        location_id=dto.location_id,
    )

    clean_brief = sanitize_and_screen_user_input(dto.brief, max_length=2500)
    brand_ctx = await assemble_brand_context(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
    )
    guideline = (
        await get_brand_guideline(
            db, tenant_context=tenant_context, guideline_id=dto.brand_guideline_id
        )
        if dto.brand_guideline_id
        else None
    )

    preset = FORMAT_BY_KEY.get(dto.format_preset)
    width = dto.custom_width or (int(preset["width"]) if preset else 1080)
    height = dto.custom_height or (int(preset["height"]) if preset else 1080)
    aspect_ratio = compute_aspect_ratio_label(width, height)

    # Resolve palette & typography strictly from customer brand (never SocionAI defaults)
    g_palette = (guideline.color_palette_json if guideline else {}) or {}
    g_typo = (guideline.typography_json if guideline else {}) or {}
    colors = brand_ctx.brand_colors or []
    primary_color = str(
        g_palette.get("primary_color") or (colors[0] if len(colors) > 0 else "#1E293B")
    )
    accent_color = str(
        g_palette.get("accent_color") or (colors[1] if len(colors) > 1 else "#0F766E")
    )
    surface_color = str(g_palette.get("surface_color") or "#F8FAFC")
    font_family = str(g_typo.get("heading_font") or "Inter, sans-serif")

    # Fetch selected brand assets (verified tenant ownership)
    selected_assets: list[CreativeBrandAsset] = []
    for ba_id in dto.selected_brand_asset_ids:
        selected_assets.append(
            await get_brand_asset_entity(db, tenant_context=tenant_context, asset_id=ba_id)
        )

    logo_url = None
    for ba in selected_assets:
        if "LOGO" in ba.category:
            logo_url = safe_signed_url(ba.storage_key)
            break

    # Generate structured design copy via AI Gateway with FinOps reservation
    text_res_obj = await reserve_quota(
        db,
        organization_id=org_id,
        feature_key="ai.tokens.monthly",
        units=450,
    )
    try:
        restrictions = (
            ", ".join(guideline.brand_restrictions_json)
            if guideline and guideline.brand_restrictions_json
            else ", ".join(brand_ctx.restricted_terminology)
        )
        req = AiGenerationRequest(
            model_key="",
            system_instructions=(
                f"Generate structured marketing creative design copy for '{brand_ctx.business_name}'. "
                f"Apply brand voice '{guideline.brand_voice if guideline else brand_ctx.voice_preset}'. "
                f"Respect brand restrictions: {restrictions or 'none'}. "
                "Return JSON with keys: headline, subheadline, cta, style_notes."
            ),
            user_prompt=(
                f"Platform: {dto.target_platform}\nCategory: {dto.creative_category}\n"
                f"Purpose: {dto.purpose}\nBrief: {clean_brief}\n"
                f"Dimensions: {width}x{height} ({aspect_ratio})"
            ),
            response_format="JSON",
            metadata={
                "business_name": brand_ctx.business_name,
                "platform": dto.target_platform,
                "topic": clean_brief[:120],
                "cta": dto.cta_override or "Learn More",
                "operation_type": "DESIGN_GENERATION",
            },
        )
        ai_text_res, _ = await execute_text_with_failover(db, organization_id=org_id, request=req)
        await confirm_usage(
            db,
            reservation_id=text_res_obj.id,
            actual_units=max(1, ai_text_res.total_tokens),
            actor_user_id=tenant_context.user.id,
            organization_id=org_id,
        )
        db.add(
            AiUsageRecord(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=dto.business_id,
                actor_user_id=tenant_context.user.id,
                reservation_id=text_res_obj.id,
                provider_key=ai_text_res.provider_key,
                model_key=ai_text_res.model_key,
                operation_type="CREATIVE_WIZARD_DESIGN",
                modality=AiModality.TEXT.value,
                prompt_tokens=ai_text_res.prompt_tokens,
                completion_tokens=ai_text_res.completion_tokens,
                total_tokens=ai_text_res.total_tokens,
                cost_configured=False,
                is_sandbox=ai_text_res.is_sandbox,
            )
        )
    except Exception:
        await release_reservation(db, reservation_id=text_res_obj.id, organization_id=org_id)
        raise

    structured = ai_text_res.structured_json or {}
    headline = dto.headline_override or str(structured.get("headline") or clean_brief[:80])
    subheadline = dto.body_override or str(structured.get("subheadline") or clean_brief[:180])
    cta_text = dto.cta_override or str(structured.get("cta") or "Learn More")

    generated_media: AiGeneratedMediaAsset | None = None
    generated_media_url: str | None = None
    studio_settings = await get_or_create_studio_settings(db, organization_id=org_id)
    if dto.generate_ai_background_image and studio_settings.ai_image_generation_enabled:
        img_res_obj = await reserve_quota(
            db,
            organization_id=org_id,
            feature_key="ai.images.monthly",
            units=1,
        )
        try:
            img_res, img_trail = await execute_image_with_failover(
                db,
                organization_id=org_id,
                request=AiImageGenerationRequest(
                    model_key=dto.model_key or "",
                    prompt=f"{clean_brief} — commercial backdrop for {brand_ctx.business_name}, {dto.design_style}",
                    aspect_ratio=aspect_ratio
                    if aspect_ratio in ("1:1", "4:5", "16:9", "9:16", "2:3")
                    else "1:1",
                    width=min(1344, max(512, width)),
                    height=min(1344, max(512, height)),
                    style_preset=dto.design_style,
                    num_variations=1,
                ),
                preferred_provider_key=dto.provider_key,
            )
            first_img = img_res.images[0]
            s_key = f"{get_settings().AI_DEFAULT_IMAGE_STORAGE_PREFIX.strip('/')}/{org_id}/{uuid.uuid4()}.png"
            if first_img.image_bytes:
                await store_private_creative_object(
                    s_key, first_img.image_bytes, mime_type=first_img.mime_type
                )
            generated_media = AiGeneratedMediaAsset(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=dto.business_id,
                location_id=dto.location_id,
                media_type="IMAGE",
                title=(dto.title or f"{brand_ctx.business_name} Creative Visual")[:255],
                category=dto.creative_category.upper(),
                format_preset=dto.format_preset,
                aspect_ratio=aspect_ratio,
                width=first_img.width,
                height=first_img.height,
                mime_type=first_img.mime_type,
                file_size_bytes=len(first_img.image_bytes),
                storage_key=s_key,
                original_prompt=clean_brief,
                enhanced_prompt=first_img.revised_prompt or clean_brief,
                style_preset=dto.design_style,
                provider_key=img_res.provider_key,
                model_key=img_res.model_key,
                is_sandbox_generated=img_res.is_sandbox,
                c2pa_provenance_json={
                    "standard": "C2PA-Provenance-Metadata-v1",
                    "is_ai_generated": True,
                    "provider_key": img_res.provider_key,
                    "model_key": img_res.model_key,
                    "sha256": hashlib.sha256(first_img.image_bytes).hexdigest(),
                    "is_sandbox": img_res.is_sandbox,
                },
                generation_metadata_json={"trail": img_trail},
                status="READY",
                created_by_user_id=tenant_context.user.id,
            )
            db.add(generated_media)
            await db.flush()
            generated_media_url = safe_signed_url(s_key)
            await confirm_usage(
                db,
                reservation_id=img_res_obj.id,
                actual_units=1,
                actor_user_id=tenant_context.user.id,
                organization_id=org_id,
            )
            db.add(
                AiUsageRecord(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    business_id=dto.business_id,
                    actor_user_id=tenant_context.user.id,
                    reservation_id=img_res_obj.id,
                    provider_key=img_res.provider_key,
                    model_key=img_res.model_key,
                    operation_type="CREATIVE_WIZARD_IMAGE",
                    modality=AiModality.IMAGE.value,
                    image_count=1,
                    cost_configured=False,
                    is_sandbox=img_res.is_sandbox,
                )
            )
        except Exception:
            await release_reservation(db, reservation_id=img_res_obj.id, organization_id=org_id)
            raise

    canvas = build_default_canvas(
        width=width,
        height=height,
        headline=headline,
        subheadline=subheadline,
        cta_text=cta_text,
        primary_color=primary_color,
        accent_color=accent_color,
        surface_color=surface_color,
        font_family=font_family,
        include_logo_slot=True,
        logo_url=logo_url,
    )
    if generated_media is not None:
        canvas["elements"].insert(
            0,
            {
                "id": f"el_{uuid.uuid4().hex[:8]}",
                "type": "image",
                "name": "AI Generated Visual",
                "label": "AI Visual",
                "ai_media_asset_id": str(generated_media.id),
                "asset_url": generated_media_url,
                "x": int(width * 0.52),
                "y": int(height * 0.18),
                "width": int(width * 0.40),
                "height": int(height * 0.54),
                "placeholder_color": "#E2E8F0",
                "opacity": 1.0,
                "z_index": 2,
                "visible": True,
                "locked": False,
            },
        )

    doc_title = dto.title or f"{brand_ctx.business_name} — {dto.target_platform.title()} Creative"
    doc = CreativeDocument(
        id=uuid.uuid4(),
        organization_id=org_id,
        project_id=dto.project_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        brand_guideline_id=dto.brand_guideline_id,
        ai_media_asset_id=generated_media.id if generated_media else None,
        title=doc_title[:240],
        category=CreativeCategory(dto.creative_category.upper()).value
        if dto.creative_category.upper() in {c.value for c in CreativeCategory}
        else CreativeCategory.SOCIAL_MEDIA_CREATIVE.value,
        target_platform=dto.target_platform.lower(),
        format_preset=dto.format_preset,
        width=width,
        height=height,
        aspect_ratio=aspect_ratio,
        canvas_json=canvas,
        status=CreativeDocumentStatus.DRAFT.value,
        approval_status=CreativeApprovalStatus.DRAFT.value,
        current_version_number=1,
        created_by_user_id=tenant_context.user.id,
        updated_by_user_id=tenant_context.user.id,
    )
    db.add(doc)
    await db.flush()
    db.add(
        CreativeDocumentVersion(
            id=uuid.uuid4(),
            organization_id=org_id,
            creative_document_id=doc.id,
            version_number=1,
            width=width,
            height=height,
            canvas_json=canvas,
            change_summary="Generated via AI Creative Wizard",
            created_by_user_id=tenant_context.user.id,
        )
    )
    for ba in selected_assets:
        ba.usage_count = int(ba.usage_count) + 1
        db.add(
            CreativeAssetUsage(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=dto.business_id,
                brand_asset_id=ba.id,
                creative_document_id=doc.id,
                usage_target_type="CREATIVE_DOCUMENT",
                usage_target_id=doc.id,
                usage_label=doc.title,
                platform=doc.target_platform,
                created_by_user_id=tenant_context.user.id,
            )
        )

    await db.flush()
    return {
        "document": doc,
        "generated_media_id": str(generated_media.id) if generated_media else None,
        "generated_media_url": generated_media_url,
        "ai_provider_key": ai_text_res.provider_key,
        "ai_model_key": ai_text_res.model_key,
        "is_sandbox": ai_text_res.is_sandbox,
    }


async def execute_ai_image_edit(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: AiImageEditOperationRequestDTO,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.AI_GENERATE_MEDIA.value):
        raise PermissionDeniedException(Permission.AI_GENERATE_MEDIA.value)
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.AI_GENERATE_MEDIA.value,
    )
    studio_settings = await get_or_create_studio_settings(db, organization_id=org_id)
    if not studio_settings.ai_image_editing_enabled:
        raise ValidationException("AI image editing is disabled by organization policy.")

    try:
        op_enum = AiImageEditOperation(dto.operation.upper())
    except ValueError as exc:
        raise ValidationException(f"Unsupported image edit operation '{dto.operation}'.") from exc

    source_bytes: bytes | None = None
    source_mime = "image/png"
    if dto.source_image_base64:
        cleaned = dto.source_image_base64.split(",", 1)[-1].strip()
        source_bytes = base64.b64decode(cleaned)
    elif dto.source_media_asset_id:
        media = (
            await db.execute(
                select(AiGeneratedMediaAsset).where(
                    AiGeneratedMediaAsset.id == dto.source_media_asset_id,
                    AiGeneratedMediaAsset.organization_id == org_id,
                    AiGeneratedMediaAsset.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if media is None:
            raise ResourceNotFoundException("AiGeneratedMediaAsset", str(dto.source_media_asset_id))
        source_bytes = await load_private_creative_object(
            media.storage_key, expected_size=media.file_size_bytes
        )
        source_mime = media.mime_type
    elif dto.source_brand_asset_id:
        ba = await get_brand_asset_entity(
            db, tenant_context=tenant_context, asset_id=dto.source_brand_asset_id
        )
        source_bytes = await load_private_creative_object(
            ba.storage_key, expected_size=ba.file_size_bytes
        )
        source_mime = ba.mime_type

    if not source_bytes:
        raise ValidationException(
            "A valid source image (base64, media_asset_id, or brand_asset_id) is required."
        )

    mask_bytes = (
        base64.b64decode(dto.mask_base64.split(",", 1)[-1].strip()) if dto.mask_base64 else None
    )

    reservation = await reserve_quota(
        db,
        organization_id=org_id,
        feature_key="creative.ai_edits.monthly",
        units=1,
    )
    try:
        res, trail = await execute_image_operation_with_failover(
            db,
            organization_id=org_id,
            request=AiImageOperationRequest(
                operation=op_enum,
                model_key=dto.model_key or "",
                source_image_bytes=source_bytes,
                source_mime_type=source_mime,
                mask_bytes=mask_bytes,
                prompt=dto.prompt,
                negative_prompt=dto.negative_prompt,
                aspect_ratio=dto.aspect_ratio,
                target_width=dto.target_width,
                target_height=dto.target_height,
                expand_left=dto.expand_left,
                expand_right=dto.expand_right,
                expand_up=dto.expand_up,
                expand_down=dto.expand_down,
            ),
            preferred_provider_key=dto.provider_key,
        )
        img_out = res.images[0]
        s_key = f"{get_settings().AI_DEFAULT_IMAGE_STORAGE_PREFIX.strip('/')}/{org_id}/{uuid.uuid4()}.png"
        if img_out.image_bytes:
            await store_private_creative_object(
                s_key, img_out.image_bytes, mime_type=img_out.mime_type
            )

        saved = AiGeneratedMediaAsset(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=dto.business_id,
            media_type="IMAGE",
            title=f"AI {op_enum.value.replace('_', ' ').title()}",
            category="CREATIVE_EDIT",
            format_preset="CUSTOM",
            aspect_ratio=img_out.aspect_ratio,
            width=img_out.width,
            height=img_out.height,
            mime_type=img_out.mime_type,
            file_size_bytes=len(img_out.image_bytes),
            storage_key=s_key,
            original_prompt=dto.prompt or op_enum.value,
            enhanced_prompt=img_out.revised_prompt,
            provider_key=res.provider_key,
            model_key=res.model_key,
            is_sandbox_generated=res.is_sandbox,
            c2pa_provenance_json={
                "standard": "C2PA-Provenance-Metadata-v1",
                "operation": op_enum.value,
                "provider_key": res.provider_key,
                "model_key": res.model_key,
                "is_sandbox": res.is_sandbox,
            },
            generation_metadata_json={"trail": trail},
            status="READY",
            created_by_user_id=tenant_context.user.id,
        )
        db.add(saved)
        await db.flush()
        await confirm_usage(
            db,
            reservation_id=reservation.id,
            actual_units=1,
            actor_user_id=tenant_context.user.id,
            organization_id=org_id,
        )
        model_rec = (
            await db.execute(
                select(AiModel).where(
                    AiModel.provider_key == res.provider_key, AiModel.model_key == res.model_key
                )
            )
        ).scalar_one_or_none()
        est_cost, c_cfg = compute_verified_cost_usd(model_rec, media_units=1)
        db.add(
            AiUsageRecord(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=dto.business_id,
                actor_user_id=tenant_context.user.id,
                reservation_id=reservation.id,
                provider_key=res.provider_key,
                model_key=res.model_key,
                operation_type=f"IMAGE_{op_enum.value}",
                modality=AiModality.IMAGE.value,
                image_count=1,
                estimated_cost_usd=est_cost,
                cost_configured=c_cfg,
                is_sandbox=res.is_sandbox,
            )
        )
        record_creative_audit(
            db,
            organization_id=org_id,
            actor_user_id=tenant_context.user.id,
            business_id=dto.business_id,
            action="creative.ai_image_edit",
            resource_type="AiGeneratedMediaAsset",
            resource_id=str(saved.id),
            details={"operation": op_enum.value, "provider": res.provider_key},
        )
        await db.flush()
        return {
            "media_asset_id": str(saved.id),
            "operation": op_enum.value,
            "provider_key": res.provider_key,
            "model_key": res.model_key,
            "width": saved.width,
            "height": saved.height,
            "signed_url": safe_signed_url(s_key),
            "is_sandbox": res.is_sandbox,
            "trail": trail,
        }
    except Exception:
        await release_reservation(db, reservation_id=reservation.id, organization_id=org_id)
        raise


async def generate_creative_recommendations(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: AiCreativeRecommendationsRequestDTO,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.AI_GENERATE_COPY.value):
        raise PermissionDeniedException(Permission.AI_GENERATE_COPY.value)
    org_id = tenant_context.organization.id
    clean_brief = sanitize_and_screen_user_input(dto.brief, max_length=2500)
    brand_ctx = await assemble_brand_context(
        db, tenant_context=tenant_context, business_id=dto.business_id
    )
    guideline = (
        await get_brand_guideline(
            db, tenant_context=tenant_context, guideline_id=dto.brand_guideline_id
        )
        if dto.brand_guideline_id
        else None
    )

    reservation = await reserve_quota(
        db,
        organization_id=org_id,
        feature_key="ai.tokens.monthly",
        units=400,
    )
    try:
        req = AiGenerationRequest(
            model_key="",
            system_instructions=(
                "You are a brand-governed creative director. Never publish automatically. "
                "Provide actionable creative recommendations grounded strictly in the customer brand profile. "
                "Return JSON with keys: improved_brief, visual_concepts, headlines, ctas, color_recommendations, "
                "improved_image_prompt, platform_recommendations, quality_checks, explanation."
            ),
            user_prompt=(
                f"{brand_ctx.to_prompt_block()}\n"
                f"Brand Restrictions: {guideline.brand_restrictions_json if guideline else []}\n"
                f"Target Platform: {dto.target_platform}\nCategory: {dto.creative_category}\n"
                f"Brief: {clean_brief}\nCurrent Headline: {dto.current_headline or ''}\n"
                f"Current CTA: {dto.current_cta or ''}"
            ),
            response_format="JSON",
            metadata={
                "business_name": brand_ctx.business_name,
                "platform": dto.target_platform,
                "topic": clean_brief[:120],
                "cta": dto.current_cta or "Learn More",
                "operation_type": "CREATIVE_RECOMMENDATIONS",
            },
        )
        res, _ = await execute_text_with_failover(
            db,
            organization_id=org_id,
            request=req,
            preferred_provider_key=dto.provider_key,
        )
        await confirm_usage(
            db,
            reservation_id=reservation.id,
            actual_units=max(1, res.total_tokens),
            actor_user_id=tenant_context.user.id,
            organization_id=org_id,
        )
        db.add(
            AiUsageRecord(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=dto.business_id,
                actor_user_id=tenant_context.user.id,
                reservation_id=reservation.id,
                provider_key=res.provider_key,
                model_key=res.model_key,
                operation_type="CREATIVE_RECOMMENDATIONS",
                modality=AiModality.TEXT.value,
                prompt_tokens=res.prompt_tokens,
                completion_tokens=res.completion_tokens,
                total_tokens=res.total_tokens,
                cost_configured=False,
                is_sandbox=res.is_sandbox,
            )
        )
        await db.flush()
    except Exception:
        await release_reservation(db, reservation_id=reservation.id, organization_id=org_id)
        raise

    data = res.structured_json or {}
    return {
        "improved_brief": str(data.get("improved_brief") or clean_brief),
        "visual_concepts": list(data.get("visual_concepts") or []),
        "headlines": list(data.get("headlines") or []),
        "ctas": list(data.get("ctas") or []),
        "color_recommendations": list(data.get("color_recommendations") or []),
        "improved_image_prompt": str(data.get("improved_image_prompt") or clean_brief),
        "platform_recommendations": list(data.get("platform_recommendations") or []),
        "quality_checks": list(data.get("quality_checks") or []),
        "explanation": str(
            data.get("explanation")
            or f"Recommendations aligned to {brand_ctx.business_name} guidelines."
        ),
        "provider_key": res.provider_key,
        "model_key": res.model_key,
        "is_sandbox": res.is_sandbox,
    }


# ── Exports, Campaign & Calendar Linking, Analytics & Usage ───────────────────


def _serialize_export(row: CreativeExport) -> CreativeExportResponseDTO:
    return CreativeExportResponseDTO(
        id=row.id,
        organization_id=row.organization_id,
        business_id=row.business_id,
        creative_document_id=row.creative_document_id,
        document_version_number=row.document_version_number,
        export_format=row.export_format,
        width=row.width,
        height=row.height,
        transparent_background=row.transparent_background,
        quality=row.quality,
        file_size_bytes=row.file_size_bytes,
        sha256_checksum=row.sha256_checksum,
        status=row.status,
        publishing_media_asset_id=row.publishing_media_asset_id,
        signed_download_url=safe_signed_url(row.storage_key),
        created_at=row.created_at,
    )


async def export_creative_document(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID,
    dto: CreativeExportRequestDTO,
    idempotency_key: str | None = None,
) -> CreativeExportResponseDTO:
    if not tenant_context.has_permission(Permission.CREATIVE_EXPORT.value):
        raise PermissionDeniedException(Permission.CREATIVE_EXPORT.value)
    doc = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    org_id = doc.organization_id

    if idempotency_key:
        existing = (
            await db.execute(
                select(CreativeExport).where(
                    CreativeExport.organization_id == org_id,
                    CreativeExport.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return _serialize_export(existing)

    tw = dto.width or doc.width
    th = dto.height or doc.height
    if dto.preserve_aspect_ratio and dto.width and not dto.height:
        th = max(64, int(round(dto.width * (doc.height / max(1, doc.width)))))
    elif dto.preserve_aspect_ratio and dto.height and not dto.width:
        tw = max(64, int(round(dto.height * (doc.width / max(1, doc.height)))))

    client_bytes = (
        base64.b64decode(dto.client_rendered_base64.split(",", 1)[-1].strip())
        if dto.client_rendered_base64
        else None
    )
    rendered = render_creative_export(
        doc.canvas_json or {},
        export_format=dto.export_format,
        target_width=tw,
        target_height=th,
        transparent_background=dto.transparent_background,
        client_rendered_bytes=client_bytes,
    )

    reservation = await reserve_quota(
        db,
        organization_id=org_id,
        feature_key="creative.exports.monthly",
        units=1,
    )
    try:
        exp_id = uuid.uuid4()
        ext = rendered.export_format.lower()
        storage_key = f"creative-studio/exports/{org_id}/{doc.id}/{exp_id}.{ext}"
        await store_private_creative_object(
            storage_key, rendered.content_bytes, mime_type=rendered.mime_type
        )

        pub_media_id: uuid.UUID | None = None
        if dto.stage_for_publishing and rendered.export_format in ("PNG", "JPEG", "WEBP"):
            pma = PublishingMediaAsset(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=doc.business_id,
                location_id=doc.location_id,
                uploaded_by_user_id=tenant_context.user.id,
                media_kind=PublishingMediaKind.IMAGE.value,
                filename=f"{doc.title[:80].replace(' ', '_')}.{ext}",
                mime_type=rendered.mime_type,
                byte_length=len(rendered.content_bytes),
                width=rendered.width,
                height=rendered.height,
                aspect_ratio=round(rendered.width / max(1, rendered.height), 4),
                s3_key=storage_key,
                media_ref_token=f"creative-exp-{exp_id}",
                upload_state=PublishingMediaState.READY.value,
                sha256_checksum=rendered.sha256_checksum,
                is_ai_generated=bool(doc.ai_media_asset_id),
                metadata_json={
                    "creative_document_id": str(doc.id),
                    "creative_export_id": str(exp_id),
                },
            )
            db.add(pma)
            await db.flush()
            pub_media_id = pma.id

        exp = CreativeExport(
            id=exp_id,
            organization_id=org_id,
            business_id=doc.business_id,
            creative_document_id=doc.id,
            document_version_number=doc.current_version_number,
            export_format=rendered.export_format,
            width=rendered.width,
            height=rendered.height,
            transparent_background=dto.transparent_background,
            quality=dto.quality,
            file_size_bytes=len(rendered.content_bytes),
            sha256_checksum=rendered.sha256_checksum,
            storage_key=storage_key,
            status="READY",
            publishing_media_asset_id=pub_media_id,
            idempotency_key=idempotency_key,
            exported_by_user_id=tenant_context.user.id,
        )
        db.add(exp)
        await confirm_usage(
            db,
            reservation_id=reservation.id,
            actual_units=1,
            actor_user_id=tenant_context.user.id,
            organization_id=org_id,
        )
        record_creative_audit(
            db,
            organization_id=org_id,
            actor_user_id=tenant_context.user.id,
            business_id=doc.business_id,
            action="creative.document.exported",
            resource_type="CreativeExport",
            resource_id=str(exp.id),
            details={"format": rendered.export_format, "size_bytes": exp.file_size_bytes},
        )
        await db.flush()
        return _serialize_export(exp)
    except Exception:
        await release_reservation(db, reservation_id=reservation.id, organization_id=org_id)
        raise


async def list_exports(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[CreativeExportResponseDTO]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    stmt = select(CreativeExport).where(
        CreativeExport.organization_id == tenant_context.organization.id
    )
    if document_id is not None:
        stmt = stmt.where(CreativeExport.creative_document_id == document_id)
    rows = list(
        (await db.execute(stmt.order_by(desc(CreativeExport.created_at)).limit(limit)))
        .scalars()
        .all()
    )
    return [_serialize_export(r) for r in rows]


async def download_export_bytes(
    db: AsyncSession, *, tenant_context: TenantContext, export_id: uuid.UUID
) -> tuple[bytes, str, str]:
    exp = (
        await db.execute(
            select(CreativeExport).where(
                CreativeExport.id == export_id,
                CreativeExport.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if exp is None:
        raise ResourceNotFoundException("CreativeExport", str(export_id))
    await biz_services.authorize_business_access(
        db, tenant_context, business_id=exp.business_id, permission=Permission.CREATIVE_VIEW.value
    )
    data = await load_private_creative_object(exp.storage_key, expected_size=exp.file_size_bytes)
    if data is None:
        raise ResourceNotFoundException("CreativeExportBinary", str(export_id))
    mime = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "WEBP": "image/webp",
        "SVG": "image/svg+xml",
        "PDF": "application/pdf",
    }.get(exp.export_format, "application/octet-stream")
    return (
        data,
        mime,
        f"creative_{exp.creative_document_id}_v{exp.document_version_number}.{exp.export_format.lower()}",
    )


async def attach_creative_to_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID,
    dto: CreativeAttachCampaignRequestDTO,
) -> CreativeAssetUsage:
    if not tenant_context.has_permission(Permission.CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.CAMPAIGNS_MANAGE.value)
    doc = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    campaign = (
        await db.execute(
            select(Campaign).where(
                Campaign.id == dto.campaign_id,
                Campaign.organization_id == doc.organization_id,
                Campaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if campaign is None:
        raise ResourceNotFoundException("Campaign", str(dto.campaign_id))

    link = CampaignAssetLink(
        id=uuid.uuid4(),
        organization_id=doc.organization_id,
        campaign_id=campaign.id,
        creative_project_id=doc.project_id,
        creative_document_id=doc.id,
        ai_content_id=doc.ai_content_id,
        ai_media_asset_id=doc.ai_media_asset_id,
        asset_kind="CREATIVE_DOCUMENT",
        title=doc.title,
        variant_label=dto.variant_label or doc.target_platform,
        metadata_json={
            "creative_export_id": str(dto.creative_export_id) if dto.creative_export_id else None
        },
    )
    db.add(link)
    usage = CreativeAssetUsage(
        id=uuid.uuid4(),
        organization_id=doc.organization_id,
        business_id=doc.business_id,
        creative_document_id=doc.id,
        creative_export_id=dto.creative_export_id,
        usage_target_type="CAMPAIGN",
        usage_target_id=campaign.id,
        usage_label=campaign.name,
        platform=doc.target_platform,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(usage)
    await db.flush()
    return usage


async def link_creative_to_schedule(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    document_id: uuid.UUID,
    dto: CreativeScheduleLinkRequestDTO,
) -> CreativeAssetUsage:
    if not tenant_context.has_permission(Permission.POSTS_SCHEDULE.value):
        raise PermissionDeniedException(Permission.POSTS_SCHEDULE.value)
    doc = await get_document(db, tenant_context=tenant_context, document_id=document_id)
    sched = (
        await db.execute(
            select(ContentSchedule).where(
                ContentSchedule.id == dto.content_schedule_id,
                ContentSchedule.organization_id == doc.organization_id,
                ContentSchedule.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if sched is None:
        raise ResourceNotFoundException("ContentSchedule", str(dto.content_schedule_id))
    sched.creative_document_id = doc.id
    if dto.creative_export_id is not None:
        exp = (
            await db.execute(
                select(CreativeExport).where(
                    CreativeExport.id == dto.creative_export_id,
                    CreativeExport.organization_id == doc.organization_id,
                )
            )
        ).scalar_one_or_none()
        if exp and exp.publishing_media_asset_id:
            existing_ids = list(sched.media_asset_ids_json or [])
            if str(exp.publishing_media_asset_id) not in existing_ids:
                existing_ids.append(str(exp.publishing_media_asset_id))
                sched.media_asset_ids_json = existing_ids

    usage = CreativeAssetUsage(
        id=uuid.uuid4(),
        organization_id=doc.organization_id,
        business_id=doc.business_id,
        creative_document_id=doc.id,
        creative_export_id=dto.creative_export_id,
        usage_target_type="CONTENT_SCHEDULE",
        usage_target_id=sched.id,
        usage_label=sched.title,
        platform=doc.target_platform,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(usage)
    await db.flush()
    return usage


async def list_document_usages(
    db: AsyncSession, *, tenant_context: TenantContext, document_id: uuid.UUID
) -> list[CreativeAssetUsage]:
    await get_document(db, tenant_context=tenant_context, document_id=document_id)
    return list(
        (
            await db.execute(
                select(CreativeAssetUsage)
                .where(
                    CreativeAssetUsage.organization_id == tenant_context.organization.id,
                    CreativeAssetUsage.creative_document_id == document_id,
                )
                .order_by(desc(CreativeAssetUsage.created_at))
            )
        )
        .scalars()
        .all()
    )


async def get_creative_analytics(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """
    Aggregates verified creative performance, variation comparison, asset reuse,
    and approval turnaround from real synced schedule/approval data. Never fabricates metrics.
    """
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    doc_stmt = select(CreativeDocument).where(
        CreativeDocument.organization_id == org_id,
        CreativeDocument.is_deleted.is_(False),
    )
    if business_id is not None:
        await biz_services.authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.ANALYTICS_VIEW.value
        )
        doc_stmt = doc_stmt.where(CreativeDocument.business_id == business_id)
    docs = list((await db.execute(doc_stmt)).scalars().all())
    doc_ids = [d.id for d in docs]

    # Linked ContentSchedules for observed performance metadata
    sched_rows = (
        list(
            (
                await db.execute(
                    select(ContentSchedule).where(
                        ContentSchedule.organization_id == org_id,
                        ContentSchedule.creative_document_id.in_(doc_ids),
                        ContentSchedule.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        if doc_ids
        else []
    )
    sched_by_doc: dict[uuid.UUID, list[ContentSchedule]] = {}
    for s in sched_rows:
        if s.creative_document_id:
            sched_by_doc.setdefault(s.creative_document_id, []).append(s)

    # Approval turnaround times from real ApprovalInstances
    app_rows = (
        list(
            (
                await db.execute(
                    select(ApprovalInstance).where(
                        ApprovalInstance.organization_id == org_id,
                        ApprovalInstance.target_type == "CREATIVE_DOCUMENT",
                        ApprovalInstance.channel_entity_id.in_(doc_ids),
                    )
                )
            )
            .scalars()
            .all()
        )
        if doc_ids
        else []
    )
    turnaround_seconds: list[float] = []
    for inst in app_rows:
        if inst.completed_at and inst.submitted_at:
            diff = (inst.completed_at - inst.submitted_at).total_seconds()
            if diff >= 0:
                turnaround_seconds.append(diff)

    creative_items: list[dict[str, Any]] = []
    for d in docs:
        linked_scheds = sched_by_doc.get(d.id, [])
        impressions: int | None = None
        reach: int | None = None
        engagement: int | None = None
        clicks: int | None = None
        conversions: int | None = None
        for s in linked_scheds:
            perf = (s.metadata_json or {}).get("performance") or {}
            if isinstance(perf, dict):
                if perf.get("impressions") is not None:
                    impressions = (impressions or 0) + int(perf["impressions"])
                if perf.get("reach") is not None:
                    reach = (reach or 0) + int(perf["reach"])
                if perf.get("engagement") is not None:
                    engagement = (engagement or 0) + int(perf["engagement"])
                if perf.get("clicks") is not None:
                    clicks = (clicks or 0) + int(perf["clicks"])
                if perf.get("conversions") is not None:
                    conversions = (conversions or 0) + int(perf["conversions"])
        creative_items.append(
            {
                "creative_document_id": str(d.id),
                "parent_document_id": str(d.parent_document_id) if d.parent_document_id else None,
                "title": d.title,
                "platform": d.target_platform,
                "approval_status": d.approval_status,
                "linked_schedules_count": len(linked_scheds),
                "impressions": impressions,
                "reach": reach,
                "engagement": engagement,
                "clicks": clicks,
                "conversions": conversions,
                "metrics_availability": "MEASURED" if impressions is not None else "UNAVAILABLE",
            }
        )

    total_assets = int(
        (
            await db.execute(
                select(func.count(CreativeBrandAsset.id)).where(
                    CreativeBrandAsset.organization_id == org_id,
                    CreativeBrandAsset.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    reused_assets = int(
        (
            await db.execute(
                select(func.count(CreativeBrandAsset.id)).where(
                    CreativeBrandAsset.organization_id == org_id,
                    CreativeBrandAsset.is_deleted.is_(False),
                    CreativeBrandAsset.usage_count > 0,
                )
            )
        ).scalar_one()
    )

    avg_turnaround = (
        round(sum(turnaround_seconds) / len(turnaround_seconds), 2) if turnaround_seconds else None
    )
    return {
        "total_creatives": len(docs),
        "approved_creatives": sum(
            1 for d in docs if d.approval_status == CreativeApprovalStatus.APPROVED.value
        ),
        "total_brand_assets": total_assets,
        "reused_brand_assets": reused_assets,
        "unused_brand_assets": max(0, total_assets - reused_assets),
        "avg_approval_turnaround_seconds": avg_turnaround,
        "limitations_note": "Metrics marked UNAVAILABLE reflect creatives not yet published or lacking synced platform insights; no engagement or conversion numbers are fabricated.",
        "creatives": creative_items,
    }


async def get_creative_usage_dashboard(
    db: AsyncSession, *, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.CREATIVE_VIEW.value):
        raise PermissionDeniedException(Permission.CREATIVE_VIEW.value)
    org_id = tenant_context.organization.id

    projects_count = int(
        (
            await db.execute(
                select(func.count(CreativeProject.id)).where(
                    CreativeProject.organization_id == org_id,
                    CreativeProject.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    templates_count = int(
        (
            await db.execute(
                select(func.count(CreativeDesignTemplate.id)).where(
                    CreativeDesignTemplate.organization_id == org_id,
                    CreativeDesignTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    assets_count = int(
        (
            await db.execute(
                select(func.count(CreativeBrandAsset.id)).where(
                    CreativeBrandAsset.organization_id == org_id,
                    CreativeBrandAsset.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    storage_bytes = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(CreativeBrandAsset.file_size_bytes), 0)).where(
                    CreativeBrandAsset.organization_id == org_id,
                    CreativeBrandAsset.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    exports_count = int(
        (
            await db.execute(
                select(func.count(CreativeExport.id)).where(
                    CreativeExport.organization_id == org_id
                )
            )
        ).scalar_one()
    )
    aggs = list(
        (await db.execute(select(UsageAggregate).where(UsageAggregate.organization_id == org_id)))
        .scalars()
        .all()
    )
    agg_map = {a.feature_key: int(a.units_consumed) for a in aggs}

    sub = (
        await db.execute(
            select(CustomerSubscription).where(
                CustomerSubscription.organization_id == org_id,
                CustomerSubscription.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    plan_allowances: dict[str, int | None] = {}
    if sub:
        pfs = list(
            (await db.execute(select(PlanFeature).where(PlanFeature.plan_id == sub.plan_id)))
            .scalars()
            .all()
        )
        for pf in pfs:
            plan_allowances[pf.feature_key] = None if pf.is_unlimited else pf.allowance

    return {
        "projects_count": projects_count,
        "templates_count": templates_count,
        "brand_assets_count": assets_count,
        "storage_used_bytes": storage_bytes,
        "storage_used_mb": round(storage_bytes / (1024 * 1024), 3),
        "exports_total": exports_count,
        "monthly_consumed": {
            "ai.images.monthly": agg_map.get("ai.images.monthly", 0),
            "creative.ai_edits.monthly": agg_map.get("creative.ai_edits.monthly", 0),
            "creative.exports.monthly": agg_map.get("creative.exports.monthly", 0),
        },
        "plan_allowances": {
            "creative.projects.max": plan_allowances.get("creative.projects.max"),
            "creative.templates.max": plan_allowances.get("creative.templates.max"),
            "creative.ai_edits.monthly": plan_allowances.get("creative.ai_edits.monthly"),
            "creative.exports.monthly": plan_allowances.get("creative.exports.monthly"),
            "brand.assets.max": plan_allowances.get("brand.assets.max"),
            "brand.storage.mb": plan_allowances.get("brand.storage.mb"),
        },
    }


async def admin_upsert_system_template(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    template_key: str,
    dto: DesignTemplateCreateDTO,
) -> CreativeSystemTemplate:
    existing = (
        await db.execute(
            select(CreativeSystemTemplate).where(
                CreativeSystemTemplate.template_key == template_key
            )
        )
    ).scalar_one_or_none()
    canvas = dto.design_json or build_default_canvas(width=dto.width, height=dto.height)
    if existing:
        existing.name = dto.name.strip()
        existing.description = dto.description
        existing.category = DesignTemplateCategory(dto.category.upper()).value
        existing.target_platform = dto.target_platform.lower()
        existing.format_preset = dto.format_preset
        existing.width = dto.width
        existing.height = dto.height
        existing.aspect_ratio = dto.aspect_ratio
        existing.tags_json = dto.tags
        existing.design_json = canvas
        existing.version += 1
        await db.flush()
        return existing

    created = CreativeSystemTemplate(
        id=uuid.uuid4(),
        template_key=template_key,
        name=dto.name.strip(),
        description=dto.description,
        category=DesignTemplateCategory(dto.category.upper()).value,
        target_platform=dto.target_platform.lower(),
        format_preset=dto.format_preset,
        width=dto.width,
        height=dto.height,
        aspect_ratio=dto.aspect_ratio,
        tags_json=dto.tags,
        design_json=canvas,
        version=1,
        is_active=True,
        created_by_user_id=actor_user_id,
    )
    db.add(created)
    await db.flush()
    return created
