"""Idempotent SEO/SMO Automation Action Hooks for Marketing Automation Engine (Prompt 36 Section 16)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.events import domain_effect_recorded, record_domain_effect
from app.core.tenancy import TenantContext
from app.modules.seo.schemas import SeoAuditRunRequestDTO, SeoRecommendationUpdateDTO
from app.modules.seo.service_core import execute_website_audit, update_recommendation


async def automation_assign_seo_recommendation(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    recommendation_id: uuid.UUID,
    assigned_to_user_id: uuid.UUID,
    notes: str | None = None,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    if await domain_effect_recorded(
        db, organization_id=tenant_context.organization.id, operation_id=operation_id
    ):
        return {"status": "IDEMPOTENT_REPLAY", "recommendation_id": str(recommendation_id)}

    rec = await update_recommendation(
        db,
        ctx=tenant_context,
        recommendation_id=recommendation_id,
        payload=SeoRecommendationUpdateDTO(
            assigned_to_user_id=assigned_to_user_id,
            status="IN_PROGRESS",
            notes=notes,
        ),
    )
    record_domain_effect(
        db,
        organization_id=tenant_context.organization.id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"record_id": str(rec.id), "status": rec.status},
    )
    return {"status": "ASSIGNED", "recommendation_id": str(rec.id)}


async def automation_trigger_seo_audit(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    website_id: uuid.UUID,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    if await domain_effect_recorded(
        db, organization_id=tenant_context.organization.id, operation_id=operation_id
    ):
        return {"status": "IDEMPOTENT_REPLAY", "website_id": str(website_id)}

    job = await execute_website_audit(
        db,
        ctx=tenant_context,
        payload=SeoAuditRunRequestDTO(website_id=website_id, run_async=False),
        trigger_type="AUTOMATION",
    )
    record_domain_effect(
        db,
        organization_id=tenant_context.organization.id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"record_id": str(job.id), "status": job.status},
    )
    return {"status": job.status, "audit_job_id": str(job.id)}
