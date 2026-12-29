"""
FastAPI Router for AI Content Generation & Creative Studio (/api/v1/ai/*).
Enforces RBAC permissions, multi-tenant RLS context, idempotency keys, and safe output envelopes
(never exposes API keys or confidential system prompts).
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import (
    TenantContext,
    require_permission,
    require_platform_admin,
    require_platform_permission,
)
from app.modules.ai_engine import rag_marketplace, service
from app.modules.ai_engine.schemas import (
    AiAdminModelUpdateRequestDTO,
    AiAdminProviderUpdateRequestDTO,
    AiAuditLogResponseDTO,
    AiBrandVoiceCreateRequestDTO,
    AiBrandVoiceResponseDTO,
    AiBrandVoiceUpdateRequestDTO,
    AiContentFolderCreateRequestDTO,
    AiContentFolderResponseDTO,
    AiContentFolderUpdateRequestDTO,
    AiContentJobResponseDTO,
    AiContentRefineRequestDTO,
    AiContentRestoreRequestDTO,
    AiContentUpdateRequestDTO,
    AiContentVersionResponseDTO,
    AiGenerateCopyRequestDTO,
    AiGenerateCopyResultDTO,
    AiGeneratedContentResponseDTO,
    AiGeneratedMediaResponseDTO,
    AiImageGenerateRequestDTO,
    AiImagePromptEnhanceRequestDTO,
    AiPromptCreateRequestDTO,
    AiPromptRollbackRequestDTO,
    AiPromptSummaryResponseDTO,
    AiPromptTestRequestDTO,
    AiPromptUpdateRequestDTO,
    AiPromptVersionResponseDTO,
    AiProviderConfigUpsertRequestDTO,
    AiProviderHealthTestResponseDTO,
    AiProviderResponseDTO,
    AiUsageSummaryResponseDTO,
    AiVideoGenerateRequestDTO,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/ai", tags=["AI Creative Studio"])


# ── Providers, Admin Overview & Health ────────────────────────────────────────


@router.get(
    "/providers",
    response_model=StandardResponseEnvelope[list[AiProviderResponseDTO]],
    summary="List Registered AI Providers, Capabilities & Tenant Config Status",
)
async def list_providers_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[AiProviderResponseDTO]]:
    rows = await service.list_providers_for_tenant(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=[AiProviderResponseDTO(**r) for r in rows])


@router.put(
    "/providers/{provider_key}",
    response_model=StandardResponseEnvelope[AiProviderResponseDTO],
    summary="Configure Encrypted AI Provider Key, Timeouts & Fallback Priority",
)
async def upsert_provider_config_endpoint(
    provider_key: str,
    dto: AiProviderConfigUpsertRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROVIDERS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiProviderResponseDTO]:
    row = await service.upsert_provider_config(
        db, tenant_context=tenant_context, provider_key=provider_key, dto=dto
    )
    return StandardResponseEnvelope(data=AiProviderResponseDTO(**row))


@router.post(
    "/providers/{provider_key}/test",
    response_model=StandardResponseEnvelope[AiProviderHealthTestResponseDTO],
    summary="Test AI Provider API Key & Endpoint Health",
)
async def test_provider_health_endpoint(
    provider_key: str,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROVIDERS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiProviderHealthTestResponseDTO]:
    res = await service.test_provider_health(
        db, tenant_context=tenant_context, provider_key=provider_key
    )
    return StandardResponseEnvelope(data=AiProviderHealthTestResponseDTO(**res))


@router.get(
    "/admin/overview",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Platform Admin Global AI Provider Catalog, Model Readiness & Aggregate Totals",
)
async def admin_ai_overview_endpoint(
    _: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_admin_ai_overview(db)
    return StandardResponseEnvelope(data=data)


@router.put(
    "/admin/providers/{provider_key}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Update Platform AI Provider Configuration, Priority, Timeouts & Vault Key (Admin)",
)
async def admin_update_provider_endpoint(
    provider_key: str,
    dto: AiAdminProviderUpdateRequestDTO,
    admin_user: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.AI_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.update_admin_provider_config(
        db,
        provider_key=provider_key,
        actor_user_id=admin_user.id,
        is_active=dto.is_active,
        default_priority=dto.default_priority,
        default_timeout_seconds=dto.default_timeout_seconds,
        default_rate_limit_rpm=dto.default_rate_limit_rpm,
        platform_api_key=dto.platform_api_key,
        clear_platform_api_key=dto.clear_platform_api_key,
        api_base_url=dto.api_base_url,
        metadata_json=dto.metadata_json,
    )
    return StandardResponseEnvelope(data=data)


@router.put(
    "/admin/models/{model_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Update Platform AI Model Activation & Modality Default (Admin)",
)
async def admin_update_model_endpoint(
    model_id: uuid.UUID,
    dto: AiAdminModelUpdateRequestDTO,
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.AI_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.update_admin_ai_model_config(
        db,
        model_id=model_id,
        is_active=dto.is_active,
        is_default_for_modality=dto.is_default_for_modality,
    )
    return StandardResponseEnvelope(data=data)


@router.post(
    "/admin/providers/{provider_key}/test",
    response_model=StandardResponseEnvelope[AiProviderHealthTestResponseDTO],
    summary="Test Platform AI Provider Connectivity (Admin)",
)
async def admin_test_provider_endpoint(
    provider_key: str,
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.AI_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiProviderHealthTestResponseDTO]:
    res = await service.test_admin_provider_health(db, provider_key=provider_key)
    return StandardResponseEnvelope(data=AiProviderHealthTestResponseDTO(**res))


# ── Brand Voices & Context Preview ────────────────────────────────────────────


@router.get(
    "/brand-voices",
    response_model=StandardResponseEnvelope[list[AiBrandVoiceResponseDTO]],
    summary="List Customer Brand Voice Profiles",
)
async def list_brand_voices_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[AiBrandVoiceResponseDTO]]:
    rows = await service.list_brand_voices(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=[AiBrandVoiceResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/brand-voices",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[AiBrandVoiceResponseDTO],
    summary="Create Customer Brand Voice Profile",
)
async def create_brand_voice_endpoint(
    dto: AiBrandVoiceCreateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiBrandVoiceResponseDTO]:
    row = await service.create_brand_voice(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=AiBrandVoiceResponseDTO.model_validate(row))


@router.patch(
    "/brand-voices/{voice_id}",
    response_model=StandardResponseEnvelope[AiBrandVoiceResponseDTO],
    summary="Update Customer Brand Voice Profile",
)
async def update_brand_voice_endpoint(
    voice_id: uuid.UUID,
    dto: AiBrandVoiceUpdateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiBrandVoiceResponseDTO]:
    row = await service.update_brand_voice(
        db, tenant_context=tenant_context, voice_id=voice_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiBrandVoiceResponseDTO.model_validate(row))


@router.delete(
    "/brand-voices/{voice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-Delete Brand Voice Profile",
)
async def delete_brand_voice_endpoint(
    voice_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await service.delete_brand_voice(db, tenant_context=tenant_context, voice_id=voice_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/businesses/{business_id}/brand-context",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Preview Assembled Customer Brand Context (Strictly Isolated from SocionAI Identity)",
)
async def preview_brand_context_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    location_id: uuid.UUID | None = Query(default=None),
    brand_voice_profile_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.preview_brand_context(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        location_id=location_id,
        brand_voice_profile_id=brand_voice_profile_id,
    )
    return StandardResponseEnvelope(data=data)


# ── Prompt Library & Version Control ──────────────────────────────────────────


@router.get(
    "/prompts",
    response_model=StandardResponseEnvelope[list[AiPromptSummaryResponseDTO]],
    summary="List Custom & Built-in Prompt Templates (Confidential System Prompts Redacted)",
)
async def list_prompts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    category: str | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[AiPromptSummaryResponseDTO]]:
    rows = await service.list_prompts(
        db,
        tenant_context=tenant_context,
        category=category,
        business_id=business_id,
        search=search,
    )
    return StandardResponseEnvelope(data=[AiPromptSummaryResponseDTO(**r) for r in rows])


@router.post(
    "/prompts",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[AiPromptSummaryResponseDTO],
    summary="Create Versioned Custom AI Prompt Template",
)
async def create_prompt_endpoint(
    dto: AiPromptCreateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiPromptSummaryResponseDTO]:
    row = await service.create_prompt(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=AiPromptSummaryResponseDTO(**row))


@router.patch(
    "/prompts/{prompt_id}",
    response_model=StandardResponseEnvelope[AiPromptSummaryResponseDTO],
    summary="Update Prompt Template (Appends New Immutable Version)",
)
async def update_prompt_endpoint(
    prompt_id: uuid.UUID,
    dto: AiPromptUpdateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiPromptSummaryResponseDTO]:
    row = await service.update_prompt(
        db, tenant_context=tenant_context, prompt_id=prompt_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiPromptSummaryResponseDTO(**row))


@router.get(
    "/prompts/{prompt_id}/versions",
    response_model=StandardResponseEnvelope[list[AiPromptVersionResponseDTO]],
    summary="List Version History for Custom Prompt Template",
)
async def list_prompt_versions_endpoint(
    prompt_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[AiPromptVersionResponseDTO]]:
    rows = await service.list_prompt_versions(
        db, tenant_context=tenant_context, prompt_id=prompt_id
    )
    return StandardResponseEnvelope(data=[AiPromptVersionResponseDTO(**r) for r in rows])


@router.post(
    "/prompts/{prompt_id}/rollback",
    response_model=StandardResponseEnvelope[AiPromptSummaryResponseDTO],
    summary="Roll Back Prompt Template Active Version",
)
async def rollback_prompt_endpoint(
    prompt_id: uuid.UUID,
    dto: AiPromptRollbackRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiPromptSummaryResponseDTO]:
    row = await service.rollback_prompt_version(
        db, tenant_context=tenant_context, prompt_id=prompt_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiPromptSummaryResponseDTO(**row))


@router.post(
    "/prompts/{prompt_id}/test",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Dry-Run Prompt Template Against Brand Context & Guardrails",
)
async def test_prompt_endpoint(
    prompt_id: uuid.UUID,
    dto: AiPromptTestRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.test_prompt_dry_run(
        db, tenant_context=tenant_context, prompt_id=prompt_id, dto=dto
    )
    return StandardResponseEnvelope(data=data)


@router.delete(
    "/prompts/{prompt_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-Delete Custom Prompt Template",
)
async def delete_prompt_endpoint(
    prompt_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_PROMPTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await service.delete_prompt(db, tenant_context=tenant_context, prompt_id=prompt_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── Generation (Social, Multi-Platform, Blog, SEO, WhatsApp Drafts, Video Scripts) ──


@router.post(
    "/generate/copy",
    response_model=StandardResponseEnvelope[AiGenerateCopyResultDTO],
    summary="Generate AI Social Posts, Blogs, SEO Copy, WhatsApp Drafts or Video Scripts",
)
async def generate_copy_endpoint(
    dto: AiGenerateCopyRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[AiGenerateCopyResultDTO]:
    res = await service.generate_copy(
        db, tenant_context=tenant_context, dto=dto, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(
        data=AiGenerateCopyResultDTO(
            job=AiContentJobResponseDTO.model_validate(res["job"]),
            items=[AiGeneratedContentResponseDTO.model_validate(i) for i in res["items"]],
            total_tokens=res["total_tokens"],
            estimated_cost_usd=res["estimated_cost_usd"],
            cost_configured=res["cost_configured"],
        )
    )


@router.get(
    "/jobs",
    response_model=StandardResponseEnvelope[list[AiContentJobResponseDTO]],
    summary="List Recent AI Generation Jobs",
)
async def list_jobs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=30, ge=1, le=100),
) -> StandardResponseEnvelope[list[AiContentJobResponseDTO]]:
    rows = await service.list_jobs(db, tenant_context=tenant_context, limit=limit)
    return StandardResponseEnvelope(data=[AiContentJobResponseDTO.model_validate(r) for r in rows])


@router.get(
    "/jobs/{job_id}",
    response_model=StandardResponseEnvelope[AiContentJobResponseDTO],
    summary="Get AI Generation Job Status & Failover Trail",
)
async def get_job_endpoint(
    job_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiContentJobResponseDTO]:
    row = await service.get_job(db, tenant_context=tenant_context, job_id=job_id)
    return StandardResponseEnvelope(data=AiContentJobResponseDTO.model_validate(row))


# ── Content Library, Improvement Actions & Version History ───────────────────


@router.get(
    "/contents",
    response_model=StandardResponseEnvelope[list[AiGeneratedContentResponseDTO]],
    summary="Search & Filter AI Content Library Drafts",
)
async def list_contents_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    folder_id: uuid.UUID | None = Query(default=None),
    content_type: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    is_favorite: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="newest"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[AiGeneratedContentResponseDTO]]:
    rows, total = await service.list_contents(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        location_id=location_id,
        folder_id=folder_id,
        content_type=content_type,
        platform=platform,
        status_filter=status_filter,
        is_favorite=is_favorite,
        search=search,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[AiGeneratedContentResponseDTO.model_validate(r) for r in rows],
        meta={"total": total, "limit": limit, "offset": offset},
    )


@router.patch(
    "/contents/{content_id}",
    response_model=StandardResponseEnvelope[AiGeneratedContentResponseDTO],
    summary="Update Draft Copy, Tags, Favorite Flag, Folder or Status",
)
async def update_content_endpoint(
    content_id: uuid.UUID,
    dto: AiContentUpdateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiGeneratedContentResponseDTO]:
    row = await service.update_content(
        db, tenant_context=tenant_context, content_id=content_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiGeneratedContentResponseDTO.model_validate(row))


@router.post(
    "/contents/{content_id}/refine",
    response_model=StandardResponseEnvelope[AiGeneratedContentResponseDTO],
    summary="Refine Draft (Rewrite, Shorten, Expand, Translate, Hashtags, SEO, CTA, Adapt Platform)",
)
async def refine_content_endpoint(
    content_id: uuid.UUID,
    dto: AiContentRefineRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiGeneratedContentResponseDTO]:
    row = await service.refine_content(
        db, tenant_context=tenant_context, content_id=content_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiGeneratedContentResponseDTO.model_validate(row))


@router.get(
    "/contents/{content_id}/versions",
    response_model=StandardResponseEnvelope[list[AiContentVersionResponseDTO]],
    summary="List Immutable Version History for Draft",
)
async def list_content_versions_endpoint(
    content_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[AiContentVersionResponseDTO]]:
    rows = await service.list_content_versions(
        db, tenant_context=tenant_context, content_id=content_id
    )
    return StandardResponseEnvelope(
        data=[AiContentVersionResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/contents/{content_id}/restore",
    response_model=StandardResponseEnvelope[AiGeneratedContentResponseDTO],
    summary="Restore Draft to Prior Immutable Version",
)
async def restore_content_version_endpoint(
    content_id: uuid.UUID,
    dto: AiContentRestoreRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiGeneratedContentResponseDTO]:
    row = await service.restore_content_version(
        db, tenant_context=tenant_context, content_id=content_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiGeneratedContentResponseDTO.model_validate(row))


@router.post(
    "/contents/{content_id}/duplicate",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[AiGeneratedContentResponseDTO],
    summary="Duplicate Saved Creative Studio Draft for Reuse",
)
async def duplicate_content_endpoint(
    content_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiGeneratedContentResponseDTO]:
    row = await service.duplicate_content(db, tenant_context=tenant_context, content_id=content_id)
    return StandardResponseEnvelope(data=AiGeneratedContentResponseDTO.model_validate(row))


@router.delete(
    "/contents/{content_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-Delete Creative Studio Draft",
)
async def delete_content_endpoint(
    content_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await service.delete_content(db, tenant_context=tenant_context, content_id=content_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── Folders ───────────────────────────────────────────────────────────────────


@router.get(
    "/folders",
    response_model=StandardResponseEnvelope[list[AiContentFolderResponseDTO]],
    summary="List Content Library Folders",
)
async def list_folders_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[AiContentFolderResponseDTO]]:
    rows = await service.list_folders(db, tenant_context=tenant_context, business_id=business_id)
    return StandardResponseEnvelope(
        data=[AiContentFolderResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/folders",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[AiContentFolderResponseDTO],
    summary="Create Content Library Folder",
)
async def create_folder_endpoint(
    dto: AiContentFolderCreateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiContentFolderResponseDTO]:
    row = await service.create_folder(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=AiContentFolderResponseDTO.model_validate(row))


@router.patch(
    "/folders/{folder_id}",
    response_model=StandardResponseEnvelope[AiContentFolderResponseDTO],
    summary="Update Content Library Folder",
)
async def update_folder_endpoint(
    folder_id: uuid.UUID,
    dto: AiContentFolderUpdateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiContentFolderResponseDTO]:
    row = await service.update_folder(
        db, tenant_context=tenant_context, folder_id=folder_id, dto=dto
    )
    return StandardResponseEnvelope(data=AiContentFolderResponseDTO.model_validate(row))


@router.delete(
    "/folders/{folder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-Delete Content Library Folder",
)
async def delete_folder_endpoint(
    folder_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await service.delete_folder(db, tenant_context=tenant_context, folder_id=folder_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── AI Image Studio & Video Capability Gate ───────────────────────────────────


@router.post(
    "/generate/image-prompt",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Enhance Visual Concept Using Customer Brand Palette & Format Preset",
)
async def enhance_image_prompt_endpoint(
    dto: AiImagePromptEnhanceRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_COPY.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.enhance_image_prompt(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=data)


@router.post(
    "/generate/image",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[list[AiGeneratedMediaResponseDTO]],
    summary="Generate Creative Image Assets Stored in Silo S3/MinIO with C2PA Provenance",
)
async def generate_images_endpoint(
    dto: AiImageGenerateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_MEDIA.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[list[AiGeneratedMediaResponseDTO]]:
    rows = await service.generate_images(
        db, tenant_context=tenant_context, dto=dto, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=[AiGeneratedMediaResponseDTO(**r) for r in rows])


@router.post(
    "/generate/video",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Submit AI Video Generation Request (Only When Supported Video Provider Configured)",
)
async def generate_video_endpoint(
    dto: AiVideoGenerateRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_GENERATE_MEDIA.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.generate_video(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


@router.get(
    "/media",
    response_model=StandardResponseEnvelope[list[AiGeneratedMediaResponseDTO]],
    summary="List Generated AI Images & Media Assets",
)
async def list_media_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    media_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[AiGeneratedMediaResponseDTO]]:
    rows = await service.list_media_assets(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        media_type=media_type,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(data=[AiGeneratedMediaResponseDTO(**r) for r in rows])


@router.post(
    "/media/{media_id}/save-to-brand-assets",
    response_model=StandardResponseEnvelope[AiGeneratedMediaResponseDTO],
    summary="Save Generated AI Image into Customer Business Brand Assets",
)
async def save_media_to_brand_assets_endpoint(
    media_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AiGeneratedMediaResponseDTO]:
    row = await service.save_media_to_brand_assets(
        db, tenant_context=tenant_context, media_id=media_id
    )
    return StandardResponseEnvelope(data=AiGeneratedMediaResponseDTO(**row))


@router.delete(
    "/media/{media_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-Delete Generated Media Asset",
)
async def delete_media_endpoint(
    media_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await service.delete_media_asset(db, tenant_context=tenant_context, media_id=media_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── AI FinOps Usage Dashboard & Audit Logs ────────────────────────────────────


@router.get(
    "/usage",
    response_model=StandardResponseEnvelope[AiUsageSummaryResponseDTO],
    summary="Get AI FinOps Token, Media & Verified-Cost Usage Summary",
)
async def get_usage_summary_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
) -> StandardResponseEnvelope[AiUsageSummaryResponseDTO]:
    data = await service.get_usage_summary(
        db, tenant_context=tenant_context, business_id=business_id, days=days
    )
    return StandardResponseEnvelope(data=AiUsageSummaryResponseDTO(**data))


@router.get(
    "/audit-logs",
    response_model=StandardResponseEnvelope[list[AiAuditLogResponseDTO]],
    summary="List Tenant AI Audit Logs",
)
async def list_audit_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[AiAuditLogResponseDTO]]:
    rows = await service.list_audit_logs(db, tenant_context=tenant_context, limit=limit)
    return StandardResponseEnvelope(data=[AiAuditLogResponseDTO.model_validate(r) for r in rows])


# ── Phase 2: RAG Knowledge Bases, Specialized AI Assistant & AI Marketplace ──


class KnowledgeBaseCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)


class DocumentIngestDTO(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    content_text: str = Field(min_length=10, max_length=100000)
    source_type: str = Field(default="TEXT", max_length=48)


class KnowledgeBaseQueryDTO(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=10)


class AssistantChatDTO(BaseModel):
    mode: str = Field(default="help", max_length=48)
    message: str = Field(min_length=1, max_length=4000)
    kb_id: uuid.UUID | None = None


@router.get(
    "/knowledge-bases",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Tenant RAG Knowledge Bases",
)
async def list_knowledge_bases_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = await rag_marketplace.list_knowledge_bases(db, tenant_context)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/knowledge-bases",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
    summary="Create Tenant RAG Knowledge Base",
)
async def create_knowledge_base_endpoint(
    dto: KnowledgeBaseCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = await rag_marketplace.create_knowledge_base(
        db, tenant_context, name=dto.name, description=dto.description
    )
    return StandardResponseEnvelope(data=row)


@router.get(
    "/knowledge-bases/{kb_id}/documents",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Documents in Knowledge Base",
)
async def list_kb_documents_endpoint(
    kb_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = await rag_marketplace.list_documents(db, tenant_context, kb_id=kb_id)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/knowledge-bases/{kb_id}/documents",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
    summary="Ingest & Vector-Chunk Document into Knowledge Base",
)
async def ingest_kb_document_endpoint(
    kb_id: uuid.UUID,
    dto: DocumentIngestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = await rag_marketplace.ingest_document(
        db,
        tenant_context,
        kb_id=kb_id,
        title=dto.title,
        content_text=dto.content_text,
        source_type=dto.source_type,
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/knowledge-bases/{kb_id}/query",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Query Knowledge Base via Cosine Vector Similarity",
)
async def query_kb_endpoint(
    kb_id: uuid.UUID,
    dto: KnowledgeBaseQueryDTO,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await rag_marketplace.query_knowledge_base(
        db, tenant_context, kb_id=kb_id, query=dto.query, top_k=dto.top_k
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/assistant/chat",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Run Specialized 7-Mode AI Assistant & Instant FAQ",
)
async def run_assistant_chat_endpoint(
    dto: AssistantChatDTO,
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await rag_marketplace.run_specialized_assistant(
        db, tenant_context, mode=dto.mode, message=dto.message, kb_id=dto.kb_id
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/marketplace",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List AI Marketplace Agents & Prompt Packs",
)
async def list_ai_marketplace_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_permission(Permission.AI_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = await rag_marketplace.list_marketplace(db, tenant_context)
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/marketplace/{item_id}/install",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Install AI Marketplace Item for Tenant",
)
async def install_ai_marketplace_endpoint(
    item_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await rag_marketplace.install_marketplace_item(db, tenant_context, item_id=item_id)
    return StandardResponseEnvelope(data=res)


@router.delete(
    "/marketplace/{item_id}/uninstall",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Uninstall AI Marketplace Item for Tenant",
)
async def uninstall_ai_marketplace_endpoint(
    item_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AI_LIBRARY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await rag_marketplace.uninstall_marketplace_item(db, tenant_context, item_id=item_id)
    return StandardResponseEnvelope(data=res)
