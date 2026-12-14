"""
Versioned FastAPI Routers for Prompt 37:
Advanced AI Creative Studio, Brand Asset Management, Visual Editor & Design Templates.

Mounted under:
  - /api/v1/creative-studio/*
  - /api/v1/platform/creative-studio/*
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, require_permission, require_platform_permission
from app.modules.ai_engine import gateway as ai_gateway
from app.modules.creative_studio import brand_service, studio_service
from app.modules.creative_studio.presets import PLATFORM_FORMAT_CATALOG
from app.modules.creative_studio.schemas import (
    AiCreativeRecommendationsRequestDTO,
    AiCreativeRecommendationsResponseDTO,
    AiImageEditOperationRequestDTO,
    BrandAssetCollectionCreateDTO,
    BrandAssetCollectionResponseDTO,
    BrandAssetReplaceBase64RequestDTO,
    BrandAssetResponseDTO,
    BrandAssetUpdateDTO,
    BrandAssetUploadBase64RequestDTO,
    BrandAssetVersionResponseDTO,
    BrandGuidelineCreateDTO,
    BrandGuidelineResponseDTO,
    BrandGuidelineUpdateDTO,
    CreativeAttachCampaignRequestDTO,
    CreativeDocumentAdaptRequestDTO,
    CreativeDocumentCreateDTO,
    CreativeDocumentResponseDTO,
    CreativeDocumentUpdateDTO,
    CreativeDocumentVersionDTO,
    CreativeExportRequestDTO,
    CreativeExportResponseDTO,
    CreativeProjectCreateDTO,
    CreativeProjectResponseDTO,
    CreativeProjectUpdateDTO,
    CreativeScheduleLinkRequestDTO,
    CreativeStudioSettingsDTO,
    CreativeStudioSettingsUpdateDTO,
    CreativeUsageRecordDTO,
    CreativeWizardGenerateRequestDTO,
    DesignTemplateCreateDTO,
    DesignTemplateResponseDTO,
    DesignTemplateUpdateDTO,
    DesignTemplateVersionDTO,
)

router = APIRouter(prefix="/creative-studio", tags=["AI Creative Studio & Brand Assets"])
admin_creative_router = APIRouter(
    prefix="/platform/creative-studio", tags=["Admin Creative Studio Governance"]
)


# ── Capabilities, Presets & Studio Settings ───────────────────────────────────


@router.get(
    "/formats",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Configurable Platform Creative Dimensions & Aspect Ratios",
)
async def list_platform_formats_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    return StandardResponseEnvelope(data=list(PLATFORM_FORMAT_CATALOG))


@router.get(
    "/capabilities/models",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List AI Models Filtered by Supported Creative Capability",
)
async def list_capable_models_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    capability: str | None = Query(default=None),
    modality: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = await ai_gateway.list_capable_models(
        db,
        organization_id=tenant_context.organization.id,
        capability_key=capability,
        modality=modality,
    )
    return StandardResponseEnvelope(data=rows)


@router.get(
    "/settings",
    response_model=StandardResponseEnvelope[CreativeStudioSettingsDTO],
    summary="Get Organization Creative Studio Policy & Upload Settings",
)
async def get_studio_settings_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeStudioSettingsDTO]:
    row = await brand_service.get_or_create_studio_settings(
        db, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=CreativeStudioSettingsDTO.model_validate(row))


@router.patch(
    "/settings",
    response_model=StandardResponseEnvelope[CreativeStudioSettingsDTO],
    summary="Update Organization Creative Studio Settings (Authorized Admins Only)",
)
async def update_studio_settings_endpoint(
    dto: CreativeStudioSettingsUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeStudioSettingsDTO]:
    row = await brand_service.update_studio_settings(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=CreativeStudioSettingsDTO.model_validate(row))


# ── Brand Guidelines (Customer Brand Kits) ────────────────────────────────────


@router.get(
    "/brand-guidelines",
    response_model=StandardResponseEnvelope[list[BrandGuidelineResponseDTO]],
    summary="List Customer Brand Guideline Profiles",
)
async def list_brand_guidelines_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[BrandGuidelineResponseDTO]]:
    rows = await brand_service.list_brand_guidelines(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(
        data=[BrandGuidelineResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/brand-guidelines",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[BrandGuidelineResponseDTO],
    summary="Create Customer Brand Guideline Profile",
)
async def create_brand_guideline_endpoint(
    dto: BrandGuidelineCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandGuidelineResponseDTO]:
    row = await brand_service.create_brand_guideline(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=BrandGuidelineResponseDTO.model_validate(row))


@router.patch(
    "/brand-guidelines/{guideline_id}",
    response_model=StandardResponseEnvelope[BrandGuidelineResponseDTO],
    summary="Update Customer Brand Guideline Profile",
)
async def update_brand_guideline_endpoint(
    guideline_id: uuid.UUID,
    dto: BrandGuidelineUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandGuidelineResponseDTO]:
    row = await brand_service.update_brand_guideline(
        db, tenant_context=tenant_context, guideline_id=guideline_id, dto=dto
    )
    return StandardResponseEnvelope(data=BrandGuidelineResponseDTO.model_validate(row))


@router.delete(
    "/brand-guidelines/{guideline_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Customer Brand Guideline Profile",
)
async def delete_brand_guideline_endpoint(
    guideline_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await brand_service.delete_brand_guideline(
        db, tenant_context=tenant_context, guideline_id=guideline_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── Brand Asset Collections & Brand Asset Library ─────────────────────────────


@router.get(
    "/brand-collections",
    response_model=StandardResponseEnvelope[list[BrandAssetCollectionResponseDTO]],
    summary="List Brand Asset Collections / Folders",
)
async def list_collections_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[BrandAssetCollectionResponseDTO]]:
    rows = await brand_service.list_collections(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(
        data=[BrandAssetCollectionResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/brand-collections",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[BrandAssetCollectionResponseDTO],
    summary="Create Brand Asset Collection / Folder",
)
async def create_collection_endpoint(
    dto: BrandAssetCollectionCreateDTO,
    tenant_context: Annotated[
        TenantContext,
        Depends(require_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetCollectionResponseDTO]:
    row = await brand_service.create_collection(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=BrandAssetCollectionResponseDTO.model_validate(row))


@router.post(
    "/brand-assets",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[BrandAssetResponseDTO],
    summary="Upload & Validate Brand Asset (Magic-Byte, SVG Sanitized, S3 Private)",
)
async def upload_brand_asset_endpoint(
    dto: BrandAssetUploadBase64RequestDTO,
    tenant_context: Annotated[
        TenantContext,
        Depends(require_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetResponseDTO]:
    asset_dto, warnings = await brand_service.upload_brand_asset(
        db, tenant_context=tenant_context, dto=dto
    )
    return StandardResponseEnvelope(data=asset_dto, meta={"warnings": warnings})


@router.get(
    "/brand-assets",
    response_model=StandardResponseEnvelope[list[BrandAssetResponseDTO]],
    summary="Search, Filter, Sort & Paginate Centralized Brand Assets",
)
async def list_brand_assets_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query_params: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    collection_id: uuid.UUID | None = Query(default=None),
    brand_guideline_id: uuid.UUID | None = Query(default=None),
    approval_status: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
) -> StandardResponseEnvelope[list[BrandAssetResponseDTO]]:
    rows, meta = await brand_service.list_brand_assets(
        db,
        tenant_context=tenant_context,
        query_params=query_params,
        business_id=business_id,
        category=category,
        collection_id=collection_id,
        brand_guideline_id=brand_guideline_id,
        approval_status=approval_status,
        include_archived=include_archived,
    )
    return StandardResponseEnvelope(
        data=rows,
        meta=meta if "pagination" in meta else {"pagination": meta},
    )


@router.get(
    "/brand-assets/unused",
    response_model=StandardResponseEnvelope[list[BrandAssetResponseDTO]],
    summary="Identify Unused Brand Assets",
)
async def list_unused_brand_assets_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[BrandAssetResponseDTO]]:
    rows = await brand_service.list_unused_brand_assets(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=rows)


@router.patch(
    "/brand-assets/{asset_id}",
    response_model=StandardResponseEnvelope[BrandAssetResponseDTO],
    summary="Update Brand Asset Metadata",
)
async def update_brand_asset_endpoint(
    asset_id: uuid.UUID,
    dto: BrandAssetUpdateDTO,
    tenant_context: Annotated[
        TenantContext,
        Depends(require_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetResponseDTO]:
    res = await brand_service.update_brand_asset(
        db, tenant_context=tenant_context, asset_id=asset_id, dto=dto
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/brand-assets/{asset_id}/replace",
    response_model=StandardResponseEnvelope[BrandAssetResponseDTO],
    summary="Replace Brand Asset Binary Creating New Version",
)
async def replace_brand_asset_endpoint(
    asset_id: uuid.UUID,
    dto: BrandAssetReplaceBase64RequestDTO,
    tenant_context: Annotated[
        TenantContext,
        Depends(require_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetResponseDTO]:
    res = await brand_service.replace_brand_asset(
        db, tenant_context=tenant_context, asset_id=asset_id, dto=dto
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/brand-assets/{asset_id}/versions",
    response_model=StandardResponseEnvelope[list[BrandAssetVersionResponseDTO]],
    summary="List Brand Asset Version History",
)
async def list_brand_asset_versions_endpoint(
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[BrandAssetVersionResponseDTO]]:
    rows = await brand_service.list_brand_asset_versions(
        db, tenant_context=tenant_context, asset_id=asset_id
    )
    return StandardResponseEnvelope(
        data=[BrandAssetVersionResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/brand-assets/{asset_id}/archive",
    response_model=StandardResponseEnvelope[BrandAssetResponseDTO],
    summary="Archive Brand Asset",
)
async def archive_brand_asset_endpoint(
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext,
        Depends(require_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetResponseDTO]:
    res = await brand_service.archive_brand_asset(
        db, tenant_context=tenant_context, asset_id=asset_id
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/brand-assets/{asset_id}/restore",
    response_model=StandardResponseEnvelope[BrandAssetResponseDTO],
    summary="Restore Archived Brand Asset",
)
async def restore_brand_asset_endpoint(
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext,
        Depends(require_permission(Permission.CREATIVE_BRAND_ASSETS_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetResponseDTO]:
    res = await brand_service.restore_brand_asset(
        db, tenant_context=tenant_context, asset_id=asset_id
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/brand-assets/{asset_id}/download",
    summary="Authenticated Brand Asset Download (Enforces Tenant & Business RBAC)",
)
async def download_brand_asset_endpoint(
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    data, mime, filename = await brand_service.download_brand_asset_bytes(
        db, tenant_context=tenant_context, asset_id=asset_id
    )
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/brand-assets/{asset_id}/usages",
    response_model=StandardResponseEnvelope[list[CreativeUsageRecordDTO]],
    summary="Track Where Brand Asset Is Used",
)
async def list_brand_asset_usages_endpoint(
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CreativeUsageRecordDTO]]:
    rows = await brand_service.list_brand_asset_usages(
        db, tenant_context=tenant_context, asset_id=asset_id
    )
    return StandardResponseEnvelope(data=[CreativeUsageRecordDTO.model_validate(r) for r in rows])


# ── Design Templates Gallery ──────────────────────────────────────────────────


@router.get(
    "/templates",
    response_model=StandardResponseEnvelope[list[DesignTemplateResponseDTO]],
    summary="Browse System & Tenant Design Templates",
)
async def list_design_templates_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    category: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    brand_guideline_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None),
    favorites_only: bool = Query(default=False),
    include_system: bool = Query(default=True),
) -> StandardResponseEnvelope[list[DesignTemplateResponseDTO]]:
    rows = await studio_service.list_design_templates(
        db,
        tenant_context=tenant_context,
        category=category,
        platform=platform,
        brand_guideline_id=brand_guideline_id,
        search=search,
        favorites_only=favorites_only,
        include_system=include_system,
    )
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/templates",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[DesignTemplateResponseDTO],
    summary="Create Tenant-Owned Design Template",
)
async def create_design_template_endpoint(
    dto: DesignTemplateCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_TEMPLATES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DesignTemplateResponseDTO]:
    res = await studio_service.create_design_template(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


@router.patch(
    "/templates/{template_id}",
    response_model=StandardResponseEnvelope[DesignTemplateResponseDTO],
    summary="Customize or Update Tenant Design Template",
)
async def update_design_template_endpoint(
    template_id: uuid.UUID,
    dto: DesignTemplateUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_TEMPLATES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DesignTemplateResponseDTO]:
    res = await studio_service.update_design_template(
        db, tenant_context=tenant_context, template_id=template_id, dto=dto
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/templates/{template_id}/duplicate",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[DesignTemplateResponseDTO],
    summary="Duplicate System or Tenant Template into Editable Tenant Copy",
)
async def duplicate_design_template_endpoint(
    template_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_TEMPLATES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[DesignTemplateResponseDTO]:
    res = await studio_service.duplicate_design_template(
        db, tenant_context=tenant_context, template_id=template_id, business_id=business_id
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/templates/{template_id}/versions",
    response_model=StandardResponseEnvelope[list[DesignTemplateVersionDTO]],
    summary="List Tenant Design Template Version History",
)
async def list_template_versions_endpoint(
    template_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[DesignTemplateVersionDTO]]:
    rows = await studio_service.list_template_versions(
        db, tenant_context=tenant_context, template_id=template_id
    )
    return StandardResponseEnvelope(data=[DesignTemplateVersionDTO.model_validate(r) for r in rows])


# ── Creative Projects & Visual Design Documents ───────────────────────────────


@router.post(
    "/projects",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CreativeProjectResponseDTO],
    summary="Create Creative Project",
)
async def create_project_endpoint(
    dto: CreativeProjectCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeProjectResponseDTO]:
    row = await studio_service.create_project(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=CreativeProjectResponseDTO.model_validate(row))


@router.get(
    "/projects",
    response_model=StandardResponseEnvelope[list[CreativeProjectResponseDTO]],
    summary="List Creative Projects",
)
async def list_projects_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query_params: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[CreativeProjectResponseDTO]]:
    rows, meta = await studio_service.list_projects(
        db, tenant_context=tenant_context, query_params=query_params, business_id=business_id
    )
    return StandardResponseEnvelope(
        data=[CreativeProjectResponseDTO.model_validate(r) for r in rows],
        meta=meta if "pagination" in meta else {"pagination": meta},
    )


@router.patch(
    "/projects/{project_id}",
    response_model=StandardResponseEnvelope[CreativeProjectResponseDTO],
    summary="Update Creative Project",
)
async def update_project_endpoint(
    project_id: uuid.UUID,
    dto: CreativeProjectUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_EDIT.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeProjectResponseDTO]:
    row = await studio_service.update_project(
        db, tenant_context=tenant_context, project_id=project_id, dto=dto
    )
    return StandardResponseEnvelope(data=CreativeProjectResponseDTO.model_validate(row))


@router.post(
    "/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CreativeDocumentResponseDTO],
    summary="Create Creative Visual Document (Blank or From Template)",
)
async def create_document_endpoint(
    dto: CreativeDocumentCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeDocumentResponseDTO]:
    row = await studio_service.create_document(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=CreativeDocumentResponseDTO.model_validate(row))


@router.get(
    "/documents",
    response_model=StandardResponseEnvelope[list[CreativeDocumentResponseDTO]],
    summary="List Creative Visual Documents",
)
async def list_documents_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query_params: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(default=None),
    project_id: uuid.UUID | None = Query(default=None),
    platform: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[CreativeDocumentResponseDTO]]:
    rows, meta = await studio_service.list_documents(
        db,
        tenant_context=tenant_context,
        query_params=query_params,
        business_id=business_id,
        project_id=project_id,
        platform=platform,
        status_filter=status_filter,
    )
    return StandardResponseEnvelope(
        data=[CreativeDocumentResponseDTO.model_validate(r) for r in rows],
        meta=meta if "pagination" in meta else {"pagination": meta},
    )


@router.get(
    "/documents/{document_id}",
    response_model=StandardResponseEnvelope[CreativeDocumentResponseDTO],
    summary="Get Creative Visual Document",
)
async def get_document_endpoint(
    document_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeDocumentResponseDTO]:
    row = await studio_service.get_document(
        db, tenant_context=tenant_context, document_id=document_id
    )
    return StandardResponseEnvelope(data=CreativeDocumentResponseDTO.model_validate(row))


@router.patch(
    "/documents/{document_id}",
    response_model=StandardResponseEnvelope[CreativeDocumentResponseDTO],
    summary="Save Creative Visual Document Edits (Creates Immutable Version & Re-Validates Approval)",
)
async def update_document_endpoint(
    document_id: uuid.UUID,
    dto: CreativeDocumentUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_EDIT.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeDocumentResponseDTO]:
    row = await studio_service.update_document(
        db, tenant_context=tenant_context, document_id=document_id, dto=dto
    )
    return StandardResponseEnvelope(data=CreativeDocumentResponseDTO.model_validate(row))


@router.get(
    "/documents/{document_id}/versions",
    response_model=StandardResponseEnvelope[list[CreativeDocumentVersionDTO]],
    summary="List Creative Document Version History",
)
async def list_document_versions_endpoint(
    document_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CreativeDocumentVersionDTO]]:
    rows = await studio_service.list_document_versions(
        db, tenant_context=tenant_context, document_id=document_id
    )
    return StandardResponseEnvelope(
        data=[CreativeDocumentVersionDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/documents/{document_id}/restore/{version_number}",
    response_model=StandardResponseEnvelope[CreativeDocumentResponseDTO],
    summary="Restore Creative Document to Prior Version",
)
async def restore_document_version_endpoint(
    document_id: uuid.UUID,
    version_number: int,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_EDIT.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeDocumentResponseDTO]:
    row = await studio_service.restore_document_version(
        db,
        tenant_context=tenant_context,
        document_id=document_id,
        version_number=version_number,
    )
    return StandardResponseEnvelope(data=CreativeDocumentResponseDTO.model_validate(row))


@router.post(
    "/documents/{document_id}/save-as-template",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[DesignTemplateResponseDTO],
    summary="Save Visual Creative Document as Reusable Design Template",
)
async def save_document_as_template_endpoint(
    document_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_TEMPLATES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    name: str = Query(min_length=1, max_length=180),
    category: str = Query(default="SOCIAL_POST"),
) -> StandardResponseEnvelope[DesignTemplateResponseDTO]:
    res = await studio_service.save_document_as_template(
        db,
        tenant_context=tenant_context,
        document_id=document_id,
        name=name,
        category=category,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/documents/{document_id}/adapt",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[list[CreativeDocumentResponseDTO]],
    summary="Adapt Creative Into Multi-Platform Format Variants (Requires Review)",
)
async def adapt_document_endpoint(
    document_id: uuid.UUID,
    dto: CreativeDocumentAdaptRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CreativeDocumentResponseDTO]]:
    rows = await studio_service.adapt_document_multi_platform(
        db, tenant_context=tenant_context, document_id=document_id, dto=dto
    )
    return StandardResponseEnvelope(
        data=[CreativeDocumentResponseDTO.model_validate(r) for r in rows]
    )


# ── AI Creative Wizard, Image Editing & Recommendations ───────────────────────


@router.post(
    "/wizard/generate",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run Brand-Governed Creative Generation Wizard",
)
async def wizard_generate_endpoint(
    dto: CreativeWizardGenerateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await studio_service.wizard_generate_creative(
        db, tenant_context=tenant_context, dto=dto, idempotency_key=idempotency_key
    )
    res["document"] = CreativeDocumentResponseDTO.model_validate(res["document"]).model_dump(
        mode="json"
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/ai/image-edit",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Capability-Gated AI Image Variation / Edit / Bg Removal / Upscale / Outpaint",
)
async def ai_image_edit_endpoint(
    dto: AiImageEditOperationRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_MEDIA.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await studio_service.execute_ai_image_edit(
        db, tenant_context=tenant_context, dto=dto, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/ai/recommendations",
    response_model=StandardResponseEnvelope[AiCreativeRecommendationsResponseDTO],
    summary="Generate Brand-Aligned AI Creative Recommendations",
)
async def ai_creative_recommendations_endpoint(
    dto: AiCreativeRecommendationsRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiCreativeRecommendationsResponseDTO]:
    res = await studio_service.generate_creative_recommendations(
        db, tenant_context=tenant_context, dto=dto
    )
    return StandardResponseEnvelope(data=AiCreativeRecommendationsResponseDTO(**res))


# ── Exports, Campaign/Calendar Links, Analytics & Usage ───────────────────────


@router.post(
    "/documents/{document_id}/export",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CreativeExportResponseDTO],
    summary="Export Creative Document (PNG, JPEG, WebP, SVG, PDF) with History & Signed Download",
)
async def export_document_endpoint(
    document_id: uuid.UUID,
    dto: CreativeExportRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_EXPORT.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[CreativeExportResponseDTO]:
    res = await studio_service.export_creative_document(
        db,
        tenant_context=tenant_context,
        document_id=document_id,
        dto=dto,
        idempotency_key=idempotency_key,
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/exports",
    response_model=StandardResponseEnvelope[list[CreativeExportResponseDTO]],
    summary="List Creative Export History",
)
async def list_exports_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    document_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[CreativeExportResponseDTO]]:
    rows = await studio_service.list_exports(
        db, tenant_context=tenant_context, document_id=document_id, limit=limit
    )
    return StandardResponseEnvelope(data=rows)


@router.get(
    "/exports/{export_id}/download",
    summary="Authenticated Creative Export Download",
)
async def download_export_endpoint(
    export_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    data, mime, filename = await studio_service.download_export_bytes(
        db, tenant_context=tenant_context, export_id=export_id
    )
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/documents/{document_id}/attach-campaign",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CreativeUsageRecordDTO],
    summary="Attach Creative Document to Campaign",
)
async def attach_creative_to_campaign_endpoint(
    document_id: uuid.UUID,
    dto: CreativeAttachCampaignRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CAMPAIGNS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeUsageRecordDTO]:
    row = await studio_service.attach_creative_to_campaign(
        db, tenant_context=tenant_context, document_id=document_id, dto=dto
    )
    return StandardResponseEnvelope(data=CreativeUsageRecordDTO.model_validate(row))


@router.post(
    "/documents/{document_id}/link-schedule",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CreativeUsageRecordDTO],
    summary="Associate Creative Document with Content Calendar Schedule",
)
async def link_creative_to_schedule_endpoint(
    document_id: uuid.UUID,
    dto: CreativeScheduleLinkRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.POSTS_SCHEDULE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CreativeUsageRecordDTO]:
    row = await studio_service.link_creative_to_schedule(
        db, tenant_context=tenant_context, document_id=document_id, dto=dto
    )
    return StandardResponseEnvelope(data=CreativeUsageRecordDTO.model_validate(row))


@router.get(
    "/documents/{document_id}/usages",
    response_model=StandardResponseEnvelope[list[CreativeUsageRecordDTO]],
    summary="View Where Creative Document Is Used",
)
async def list_document_usages_endpoint(
    document_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CreativeUsageRecordDTO]]:
    rows = await studio_service.list_document_usages(
        db, tenant_context=tenant_context, document_id=document_id
    )
    return StandardResponseEnvelope(data=[CreativeUsageRecordDTO.model_validate(r) for r in rows])


@router.get(
    "/analytics",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Creative Performance & Reuse Analytics",
)
async def get_creative_analytics_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ANALYTICS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await studio_service.get_creative_analytics(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=data)


@router.get(
    "/usage",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Creative Studio Quotas, Storage & Metering Dashboard",
)
async def get_creative_usage_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CREATIVE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await studio_service.get_creative_usage_dashboard(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=data)


# ── Admin Platform Governance Routes ──────────────────────────────────────────


@admin_creative_router.get(
    "/system-templates",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="Admin: List Built-In System Design Templates",
)
async def admin_list_system_templates_endpoint(
    ctx: Annotated[
        TenantContext,
        Depends(require_platform_permission(PlatformPermission.CREATIVE_STUDIO_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    await studio_service.ensure_system_templates_seeded(db)
    from sqlalchemy import select

    from app.modules.creative_studio.models import CreativeSystemTemplate

    rows = list(
        (
            await db.execute(
                select(CreativeSystemTemplate).order_by(CreativeSystemTemplate.name.asc())
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "template_key": r.template_key,
                "name": r.name,
                "category": r.category,
                "target_platform": r.target_platform,
                "width": r.width,
                "height": r.height,
                "version": r.version,
                "is_active": r.is_active,
            }
            for r in rows
        ]
    )


@admin_creative_router.put(
    "/system-templates/{template_key}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Admin: Create or Update Built-In System Design Template",
)
async def admin_upsert_system_template_endpoint(
    template_key: str,
    dto: DesignTemplateCreateDTO,
    ctx: Annotated[
        TenantContext,
        Depends(require_platform_permission(PlatformPermission.CREATIVE_STUDIO_MANAGE.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = await studio_service.admin_upsert_system_template(
        db, actor_user_id=ctx.user.id, template_key=template_key, dto=dto
    )
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "template_key": row.template_key,
            "name": row.name,
            "category": row.category,
            "version": row.version,
        }
    )
