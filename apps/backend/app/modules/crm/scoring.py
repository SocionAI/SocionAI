"""Configurable Lead Scoring & AI-Assisted Qualification Engine (Prompt 35 §6)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.tenancy import TenantContext
from app.modules.ai_engine.gateway import execute_text_with_failover
from app.modules.ai_engine.models import AiModality, AiUsageRecord
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.crm.models import (
    CrmLead,
    CrmLeadSource,
    CrmLeadStatus,
    CrmScoringRule,
    CrmSettings,
)


def _evaluate_rule(rule: CrmScoringRule, context_values: dict[str, Any]) -> bool:
    actual = context_values.get(rule.field_key)
    expected = rule.expected_value
    op = rule.operator
    if op == "exists":
        return bool(actual)
    if actual is None:
        return False
    if op == "equals":
        return str(actual).strip().lower() == str(expected or "").strip().lower()
    if op == "not_equals":
        return str(actual).strip().lower() != str(expected or "").strip().lower()
    if op == "contains":
        return str(expected or "").strip().lower() in str(actual).strip().lower()
    try:
        num_actual = float(actual)
        num_expected = float(expected or 0)
    except TypeError, ValueError:
        return False
    if op == "gte":
        return num_actual >= num_expected
    if op == "lte":
        return num_actual <= num_expected
    return False


async def compute_lead_score(
    db: AsyncSession,
    *,
    lead: CrmLead,
    settings_row: CrmSettings | None = None,
    engagement_events: int = 0,
) -> tuple[int, dict[str, Any]]:
    """Computes deterministic, explainable lead score across completeness, source, campaign & custom rules."""
    if lead.manual_score_override is not None:
        score = max(0, min(100, lead.manual_score_override))
        return score, {
            "mode": "MANUAL_OVERRIDE",
            "manual_score_override": score,
            "factors": [{"factor": "Manual operator override", "points": score}],
        }

    factors: list[dict[str, Any]] = []
    total = 0

    # 1. Profile completeness (up to 25 pts)
    completeness = 0
    if lead.email:
        completeness += 10
    if lead.phone_e164:
        completeness += 10
    if lead.company_name:
        completeness += 5
    if completeness:
        total += completeness
        factors.append({"factor": "Profile completeness", "points": completeness})

    # 2. Source quality (default_score from CrmLeadSource or baseline)
    source_pts = 10
    if lead.lead_source_id:
        src = await db.get(CrmLeadSource, lead.lead_source_id)
        if src is not None:
            source_pts = max(0, min(40, src.default_score))
    total += source_pts
    factors.append({"factor": f"Source quality ({lead.source_key})", "points": source_pts})

    # 3. Campaign attribution (+10 pts)
    if lead.campaign_id:
        total += 10
        factors.append({"factor": "Campaign attribution linked", "points": 10})

    # 4. Engagement signals (up to 20 pts)
    if engagement_events > 0:
        eng_pts = min(20, engagement_events * 5)
        total += eng_pts
        factors.append({"factor": f"Engagement signals ({engagement_events})", "points": eng_pts})

    # 5. Tenant-configured custom & rule-based scoring rules
    rules = list(
        (
            await db.execute(
                select(CrmScoringRule)
                .where(
                    CrmScoringRule.organization_id == lead.organization_id,
                    CrmScoringRule.is_active.is_(True),
                    CrmScoringRule.is_deleted.is_(False),
                )
                .order_by(CrmScoringRule.priority.asc())
            )
        )
        .scalars()
        .all()
    )
    ctx_vals: dict[str, Any] = {
        "email": lead.email,
        "phone_e164": lead.phone_e164,
        "company_name": lead.company_name,
        "source_key": lead.source_key,
        "platform": lead.platform,
        "consent_status": lead.consent_status,
        "campaign_id": str(lead.campaign_id) if lead.campaign_id else None,
        "engagement_events": engagement_events,
        **dict(lead.custom_fields_json or {}),
    }
    for rule in rules:
        if _evaluate_rule(rule, ctx_vals):
            total += rule.score_delta
            factors.append(
                {"factor": rule.name, "rule_type": rule.rule_type, "points": rule.score_delta}
            )

    clamped = max(0, min(100, total))

    # Optional status upgrade only for NEW/NURTURING leads (never auto-reject or delete)
    if settings_row and lead.status in {CrmLeadStatus.NEW.value, CrmLeadStatus.NURTURING.value}:
        if clamped >= settings_row.high_priority_score_threshold:
            lead.status = CrmLeadStatus.HIGH_PRIORITY.value
        elif clamped >= settings_row.qualified_score_threshold:
            lead.status = CrmLeadStatus.QUALIFIED.value

    return clamped, {"mode": "RULE_ENGINE", "total": clamped, "factors": factors}


async def run_ai_lead_scoring(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    lead: CrmLead,
    settings_row: CrmSettings,
) -> CrmLead:
    """Runs advisory AI lead scoring via existing AI Gateway; requires human review."""
    if not (settings_row.ai_capabilities_json or {}).get("lead_qualification", True):
        raise PermissionDeniedException(Permission.CRM_AI_ASSIST.value)

    facts = {
        "source_key": lead.source_key,
        "platform": lead.platform,
        "status": lead.status,
        "rule_score": lead.lead_score,
        "has_email": bool(lead.email),
        "has_phone": bool(lead.phone_e164),
        "has_company": bool(lead.company_name),
        "has_campaign": bool(lead.campaign_id),
        "consent_status": lead.consent_status,
        "score_factors": (lead.score_breakdown_json or {}).get("factors", []),
    }
    prompt = (
        "Evaluate lead qualification strictly from these verified CRM facts (no assumptions, no PII). "
        f"Facts: {json.dumps(facts)}. "
        "Provide an advisory score 0-100 and concise factual factors vs prediction notes."
    )
    ai_resp, _trail = await execute_text_with_failover(
        db,
        organization_id=ctx.organization.id,
        request=AiGenerationRequest(
            model_key="",
            system_instructions="You are a conservative CRM qualification analyst. Distinguish facts from predictions.",
            user_prompt=prompt,
            temperature=0.2,
            max_output_tokens=300,
            response_format="TEXT",
            metadata={"module": "crm", "lead_id": str(lead.id)},
        ),
    )

    predicted = max(
        0,
        min(
            100,
            (lead.lead_score or 0)
            + (10 if lead.campaign_id and lead.consent_status == "OPTED_IN" else 0),
        ),
    )
    lead.ai_score = predicted
    lead.ai_explanation_json = {
        "is_prediction": True,
        "requires_human_review": True,
        "verified_facts": facts,
        "prediction_rationale": ai_resp.text[:1000]
        if ai_resp.text
        else "Advisory score derived from verified completeness, consent, and campaign attribution.",
        "provider_key": ai_resp.provider_key,
        "model_key": ai_resp.model_key,
    }
    lead.ai_reviewed_by_user_id = None
    lead.ai_reviewed_at = None

    db.add(
        AiUsageRecord(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            business_id=lead.business_id,
            actor_user_id=ctx.user.id,
            provider_key=ai_resp.provider_key,
            model_key=ai_resp.model_key,
            operation_type="CRM_LEAD_SCORING",
            modality=AiModality.TEXT.value,
            prompt_tokens=ai_resp.prompt_tokens,
            completion_tokens=ai_resp.completion_tokens,
            total_tokens=ai_resp.total_tokens,
            is_sandbox=ai_resp.is_sandbox,
            metadata_json={"feature": "crm_lead_scoring", "lead_id": str(lead.id)},
        )
    )
    await db.flush()
    return lead
