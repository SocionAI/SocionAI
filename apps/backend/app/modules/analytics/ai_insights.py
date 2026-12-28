"""
Grounded AI-Assisted BI Insights Service (Prompt 34).

Integrates with `app.modules.ai_engine.gateway.execute_text_with_failover` & `AiUsageRecord` FinOps
metering, obeys tenant admin opt-out (`AnalyticsSettings.ai_insights_enabled`), identifies reporting
periods and supporting metrics, separates verified observations from recommendations, and NEVER
modifies ad budgets or publishes content.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ValidationException
from app.core.tenancy import TenantContext
from app.modules.ai_engine.gateway import execute_text_with_failover
from app.modules.ai_engine.models import AiModality, AiUsageRecord
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.analytics.aggregator import get_or_create_analytics_settings
from app.modules.analytics.models import (
    AnalyticsAiInsight,
    AnalyticsAuditLog,
    AnalyticsSettings,
)
from app.modules.analytics.schemas import (
    AiInsightGenerateRequest,
    AnalyticsSettingsUpdate,
)
from app.modules.analytics.service import get_unified_dashboard


async def update_analytics_settings(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: AnalyticsSettingsUpdate,
) -> AnalyticsSettings:
    row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    if payload.ai_insights_enabled is not None:
        row.ai_insights_enabled = payload.ai_insights_enabled
    if payload.default_timezone is not None:
        from app.modules.analytics.date_utils import validate_timezone

        validate_timezone(payload.default_timezone)
        row.default_timezone = payload.default_timezone
    if payload.default_currency is not None:
        row.default_currency = payload.default_currency.upper()[:16]
    row.updated_by_user_id = ctx.user.id if ctx.user else None

    db.add(
        AnalyticsAuditLog(
            organization_id=ctx.organization.id,
            actor_user_id=(ctx.user.id if ctx.user else None),
            action="ANALYTICS_SETTINGS_UPDATED",
            resource_type="analytics_settings",
            resource_id=str(row.id),
            details_json={"ai_insights_enabled": row.ai_insights_enabled},
        )
    )
    await db.flush()
    return row


async def generate_ai_insight(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: AiInsightGenerateRequest,
) -> AnalyticsAiInsight:
    settings_row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    if not settings_row.ai_insights_enabled:
        raise PermissionDeniedException(
            "AI Insights have been disabled by your organization administrator."
        )

    dashboard = await get_unified_dashboard(
        db,
        ctx=ctx,
        preset=payload.preset,
        start_date=payload.start_date,
        end_date=payload.end_date,
        timezone_name=payload.timezone_name,
        business_id=payload.business_id,
        platforms=[payload.provider_key] if payload.provider_key else None,
        compare_previous=True,
    )

    available_cards = [
        {
            "metric_key": c.metric_key,
            "display_name": c.display_name,
            "value": c.value,
            "previous_value": c.previous_value,
            "change_percent": c.change_percent,
            "unit": c.unit,
        }
        for c in dashboard.cards
        if c.value is not None
    ]
    if not available_cards:
        raise ValidationException(
            "No synchronized analytics metrics exist for the selected reporting period."
        )

    # Prepare strict factual context for the AI gateway
    supporting_metrics: dict[str, Any] = {
        "reporting_period": f"{dashboard.start_date.isoformat()} to {dashboard.end_date.isoformat()}",
        "timezone": dashboard.timezone_name,
        "metrics": available_cards,
        "underperforming_channels": [
            p.provider_key
            for p in dashboard.platform_breakdown
            if p.availability_status.value in ("SYNC_FAILED", "PERMISSION_UNAVAILABLE")
            or (p.impressions is not None and (p.engagement or 0) == 0)
        ],
    }

    system_instructions = (
        "You are an enterprise BI analyst for SocionAI. Analyze ONLY the supplied verified metrics. "
        "Never invent numbers or claim unsupported causality. Explicitly cite the reporting period, "
        "separate verified metric observations from recommendations, and output JSON with keys: "
        "'summary' (string), 'observations' (array of {fact, metric_key, value, change_percent}), "
        "and 'recommendations' (array of {action, rationale, requires_human_review})."
    )
    user_prompt = (
        f"Reporting Period: {dashboard.start_date.isoformat()} to {dashboard.end_date.isoformat()} "
        f"({dashboard.timezone_name}). Verified telemetry JSON:\n"
        f"{json.dumps(supporting_metrics, default=str)}"
    )

    ai_req = AiGenerationRequest(
        model_key="",
        system_instructions=system_instructions,
        user_prompt=user_prompt,
        temperature=0.2,
        max_output_tokens=900,
        response_format="JSON",
        metadata={"module": "analytics", "organization_id": str(ctx.organization.id)},
    )
    ai_resp, _trail = await execute_text_with_failover(
        db,
        organization_id=ctx.organization.id,
        request=ai_req,
    )

    observations, recommendations, summary_text = _build_grounded_sections(
        ai_resp.structured_json,
        ai_resp.text,
        dashboard_start=dashboard.start_date,
        dashboard_end=dashboard.end_date,
        available_cards=available_cards,
        platform_breakdown=dashboard.platform_breakdown,
    )

    # Record AI FinOps token telemetry in unified AiUsageRecord ledger
    db.add(
        AiUsageRecord(
            organization_id=ctx.organization.id,
            business_id=payload.business_id,
            actor_user_id=(ctx.user.id if ctx.user else None),
            provider_key=ai_resp.provider_key,
            model_key=ai_resp.model_key,
            operation_type="ANALYTICS_INSIGHT",
            modality=AiModality.JSON.value,
            prompt_tokens=ai_resp.prompt_tokens,
            completion_tokens=ai_resp.completion_tokens,
            total_tokens=ai_resp.total_tokens,
            is_sandbox=ai_resp.is_sandbox,
            metadata_json={"period": f"{dashboard.start_date}:{dashboard.end_date}"},
        )
    )

    insight = AnalyticsAiInsight(
        organization_id=ctx.organization.id,
        business_id=payload.business_id,
        provider_key=payload.provider_key,
        period_start=dashboard.start_date,
        period_end=dashboard.end_date,
        summary_text=summary_text,
        observations_json=observations,
        recommendations_json=recommendations,
        supporting_metrics_json=supporting_metrics,
        ai_provider_key=ai_resp.provider_key,
        model_key=ai_resp.model_key,
        prompt_tokens=ai_resp.prompt_tokens,
        completion_tokens=ai_resp.completion_tokens,
        is_sandbox=ai_resp.is_sandbox,
        created_by_user_id=(ctx.user.id if ctx.user else None),
    )
    db.add(insight)
    db.add(
        AnalyticsAuditLog(
            organization_id=ctx.organization.id,
            actor_user_id=(ctx.user.id if ctx.user else None),
            action="BI_AI_INSIGHT_GENERATED",
            resource_type="analytics_ai_insight",
            details_json={
                "provider_key": ai_resp.provider_key,
                "tokens": ai_resp.total_tokens,
            },
        )
    )
    await db.flush()
    return insight


def _build_grounded_sections(
    structured: dict[str, Any] | None,
    raw_text: str,
    *,
    dashboard_start: date,
    dashboard_end: date,
    available_cards: list[dict[str, Any]],
    platform_breakdown: list[Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    period_str = f"{dashboard_start.isoformat()} to {dashboard_end.isoformat()}"
    observations: list[dict[str, Any]] = []
    recommendations: list[dict[str, Any]] = []

    # Build verified factual observations directly from computed metrics
    for card in available_cards[:8]:
        delta_txt = (
            f" ({card['change_percent']:+.1f}% vs prior period)"
            if card.get("change_percent") is not None
            else ""
        )
        observations.append(
            {
                "kind": "VERIFIED_FACT",
                "reporting_period": period_str,
                "metric_key": card["metric_key"],
                "value": card["value"],
                "change_percent": card.get("change_percent"),
                "fact": f"During {period_str}, {card['display_name']} measured {card['value']} {card['unit']}{delta_txt}.",
            }
        )

    # Identify underperforming or unhealthy channels factually
    low_eng = [
        p
        for p in platform_breakdown
        if p.impressions is not None and p.impressions > 0 and (p.engagement or 0) == 0
    ]
    sync_issues = [
        p
        for p in platform_breakdown
        if p.availability_status.value in ("SYNC_FAILED", "PERMISSION_UNAVAILABLE")
    ]

    for ch in low_eng[:3]:
        recommendations.append(
            {
                "kind": "RECOMMENDATION",
                "requires_human_review": True,
                "channel": ch.provider_key,
                "action": f"Review creative call-to-actions on {ch.display_name}, which recorded {ch.impressions} impressions with 0 engagements.",
                "rationale": f"Based on verified metrics in {period_str}; no automated publishing or spend changes performed.",
            }
        )
    for ch in sync_issues[:3]:
        recommendations.append(
            {
                "kind": "RECOMMENDATION",
                "requires_human_review": True,
                "channel": ch.provider_key,
                "action": f"Reconnect or re-authorize {ch.display_name} ({ch.availability_status.value}).",
                "rationale": f"Data collection for {ch.display_name} could not complete in {period_str}.",
            }
        )

    if structured and isinstance(structured.get("summary"), str) and structured["summary"].strip():
        summary_text = f"[{period_str}] {structured['summary'].strip()}"
    elif not raw_text.startswith("{") and raw_text.strip() and "sandbox" not in raw_text.lower():
        summary_text = f"[{period_str}] {raw_text.strip()[:500]}"
    else:
        top_metrics_str = ", ".join(
            f"{c['display_name']}: {c['value']}" for c in available_cards[:4]
        )
        summary_text = (
            f"Analytics summary for {period_str}: {top_metrics_str}. "
            f"All figures reflect verified synchronized provider data."
        )

    if not recommendations:
        recommendations.append(
            {
                "kind": "RECOMMENDATION",
                "requires_human_review": True,
                "channel": "all",
                "action": "Compare top-performing post formats in Content Performance before scheduling new drafts.",
                "rationale": f"Observed across {len(available_cards)} metrics in {period_str}.",
            }
        )

    return observations, recommendations, summary_text


async def list_ai_insights(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    limit: int = 20,
) -> list[AnalyticsAiInsight]:
    rows = (
        (
            await db.execute(
                select(AnalyticsAiInsight)
                .where(AnalyticsAiInsight.organization_id == ctx.organization.id)
                .order_by(desc(AnalyticsAiInsight.created_at))
                .limit(max(1, min(100, limit)))
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


_ = (Permission, datetime)
