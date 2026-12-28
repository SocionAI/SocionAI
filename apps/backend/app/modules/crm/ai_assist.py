"""AI-Powered CRM Assistance via Existing AI Gateway with FinOps & Human Review (Prompt 35 §15)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext
from app.modules.ai_engine.gateway import execute_text_with_failover
from app.modules.ai_engine.models import AiModality, AiUsageRecord
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.crm.models import CrmActivity, CrmContact, CrmLead, CrmOpportunity
from app.modules.crm.schemas import CrmAiAssistRequestDTO, CrmAiAssistResponseDTO
from app.modules.crm.service import (
    ensure_crm_entitlement,
    get_or_create_crm_settings,
    record_crm_audit,
)


async def generate_crm_ai_assistance(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmAiAssistRequestDTO
) -> CrmAiAssistResponseDTO:
    if not ctx.has_permission(Permission.CRM_AI_ASSIST.value):
        raise PermissionDeniedException(Permission.CRM_AI_ASSIST.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.ai_assist.enabled")
    settings_row = await get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    if not (settings_row.ai_capabilities_json or {}).get(dto.capability, True):
        raise PermissionDeniedException(
            Permission.CRM_AI_ASSIST.value,
            details={
                "reason": f"CRM AI capability '{dto.capability}' is disabled by administrator."
            },
        )

    facts: dict[str, Any] = {"capability": dto.capability}
    business_id = None
    if dto.lead_id:
        lead = await db.get(CrmLead, dto.lead_id)
        if lead is None or lead.organization_id != ctx.organization.id or lead.is_deleted:
            raise ResourceNotFoundException("CrmLead", str(dto.lead_id))
        business_id = lead.business_id
        facts["lead"] = {
            "status": lead.status,
            "score": lead.lead_score,
            "source_key": lead.source_key,
            "platform": lead.platform,
            "consent_status": lead.consent_status,
            "company_name": lead.company_name,
        }
    if dto.contact_id:
        ct = await db.get(CrmContact, dto.contact_id)
        if ct is None or ct.organization_id != ctx.organization.id or ct.is_deleted:
            raise ResourceNotFoundException("CrmContact", str(dto.contact_id))
        business_id = business_id or ct.business_id
        acts = list(
            (
                await db.execute(
                    select(CrmActivity)
                    .where(
                        CrmActivity.organization_id == ctx.organization.id,
                        CrmActivity.contact_id == ct.id,
                    )
                    .limit(10)
                )
            )
            .scalars()
            .all()
        )
        facts["contact"] = {
            "lifecycle_stage": ct.lifecycle_stage_key,
            "customer_status": ct.customer_status,
            "consent_status": ct.consent_status,
            "tags": ct.tags_json,
            "recent_activities": [
                {"type": a.activity_type, "status": a.status, "title": a.title} for a in acts
            ],
        }
    if dto.opportunity_id:
        opp = await db.get(CrmOpportunity, dto.opportunity_id)
        if opp is None or opp.organization_id != ctx.organization.id or opp.is_deleted:
            raise ResourceNotFoundException("CrmOpportunity", str(dto.opportunity_id))
        business_id = business_id or opp.business_id
        facts["opportunity"] = {
            "title": opp.title,
            "amount_cents": opp.amount_cents,
            "currency": opp.currency,
            "probability": opp.probability,
            "status": opp.status,
        }

    if dto.context_notes:
        facts["operator_notes"] = dto.context_notes[:500]

    ai_req = AiGenerationRequest(
        model_key="",
        system_instructions=(
            "You are an enterprise CRM copilot for SocionAI. Use ONLY provided non-PII CRM facts. "
            "Never execute mutations or claim unverified customer attributes. Mark all suggestions for human review."
        ),
        user_prompt=f"Generate CRM assistance for {dto.capability} from verified context:\n{json.dumps(facts, default=str)}",
        temperature=0.2,
        max_output_tokens=600,
        response_format="TEXT",
        metadata={"module": "crm", "capability": dto.capability},
    )
    ai_resp, _trail = await execute_text_with_failover(
        db,
        organization_id=ctx.organization.id,
        request=ai_req,
    )

    db.add(
        AiUsageRecord(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            business_id=business_id,
            actor_user_id=ctx.user.id,
            provider_key=ai_resp.provider_key,
            model_key=ai_resp.model_key,
            operation_type=f"CRM_{dto.capability.upper()}",
            modality=AiModality.TEXT.value,
            prompt_tokens=ai_resp.prompt_tokens,
            completion_tokens=ai_resp.completion_tokens,
            total_tokens=ai_resp.total_tokens,
            is_sandbox=ai_resp.is_sandbox,
            metadata_json={"capability": dto.capability},
        )
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:ai_assist_generated",
        resource_type="crm_ai",
        details={
            "capability": dto.capability,
            "provider_key": ai_resp.provider_key,
            "tokens": ai_resp.total_tokens,
        },
    )
    await db.commit()

    draft_subject = "Follow-up on your inquiry" if dto.capability == "draft_email" else None
    draft_body = (
        ai_resp.text[:1500]
        if dto.capability in {"draft_email", "draft_whatsapp"} and ai_resp.text
        else (
            "Hello! Following up on your recent inquiry with our team. Please let us know a convenient time to connect."
            if dto.capability in {"draft_email", "draft_whatsapp"}
            else None
        )
    )
    factors = [f"Verified context keys: {', '.join(sorted(facts.keys()))}"]
    recommendations = [
        "Review drafted content and verify recipient opt-in consent before sending.",
        "Confirm next activity due date and owner assignment.",
    ]

    return CrmAiAssistResponseDTO(
        capability=dto.capability,
        summary=ai_resp.text[:1000]
        if ai_resp.text
        else f"Advisory {dto.capability.replace('_', ' ')} generated.",
        recommendations=recommendations,
        factors=factors,
        draft_subject=draft_subject,
        draft_body=draft_body,
        predicted_score=facts.get("lead", {}).get("score")
        if dto.capability == "lead_qualification"
        else None,
        requires_human_review=True,
        is_prediction=True,
        provider_key=ai_resp.provider_key,
        model_key=ai_resp.model_key,
        prompt_tokens=ai_resp.prompt_tokens,
        completion_tokens=ai_resp.completion_tokens,
    )
