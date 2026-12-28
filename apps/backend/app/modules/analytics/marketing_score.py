"""Marketing Score & Action Plan computation for tenant workspaces."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import TenantContext
from app.modules.analytics.models import AnalyticsDailyRollup
from app.modules.analytics.providers import get_provider_connection_states
from app.modules.business.models import Business, BusinessLocation


async def compute_marketing_score(
    db: AsyncSession,
    *,
    ctx: TenantContext,
) -> dict[str, Any]:
    """Computes a 0-100 Marketing Score across SEO, Social, Reviews, and Profile Completeness."""
    org_id = ctx.organization.id

    biz_count_stmt = select(func.count(Business.id)).where(
        Business.organization_id == org_id,
        Business.deleted_at.is_(None),
    )
    biz_count = int((await db.execute(biz_count_stmt)).scalar_one() or 0)

    loc_count_stmt = select(func.count(BusinessLocation.id)).where(
        BusinessLocation.organization_id == org_id,
        BusinessLocation.deleted_at.is_(None),
    )
    loc_count = int((await db.execute(loc_count_stmt)).scalar_one() or 0)

    rollup_stmt = (
        select(
            AnalyticsDailyRollup.metric_key,
            func.coalesce(func.sum(AnalyticsDailyRollup.metric_value), 0),
        )
        .where(AnalyticsDailyRollup.organization_id == org_id)
        .group_by(AnalyticsDailyRollup.metric_key)
    )
    rollup_totals = {
        str(metric_key): Decimal(value or 0)
        for metric_key, value in (await db.execute(rollup_stmt)).all()
    }
    impressions = rollup_totals.get("impressions", 0)
    engagements = rollup_totals.get("engagement", 0)
    clicks = rollup_totals.get("clicks", 0)
    conversions = rollup_totals.get("conversions", 0)

    provider_states = await get_provider_connection_states(db, organization_id=org_id)
    connected_providers = [
        provider_key
        for provider_key, state in provider_states.items()
        if state.connection_status in ("CONNECTED", "CONNECTED_NOT_SYNCED")
    ]

    # 1. Profile Completeness (0-100)
    profile_score = min(
        100,
        (40 if biz_count > 0 else 10)
        + min(30, loc_count * 15)
        + min(30, len(connected_providers) * 10),
    )
    # 2. SEO Optimization (0-100)
    has_gsc = (
        "google_search_console" in connected_providers or "google_analytics" in connected_providers
    )
    seo_score = min(
        100, (55 if has_gsc else 35) + min(30, int(clicks) // 10) + (15 if biz_count > 0 else 0)
    )
    # 3. Social Engagement (0-100)
    social_channels = [
        c
        for c in connected_providers
        if c in {"meta", "facebook", "instagram", "linkedin", "x", "youtube", "pinterest"}
    ]
    social_score = min(
        100, 30 + min(35, len(social_channels) * 12) + min(35, int(engagements) // 5)
    )
    # 4. Customer Reviews & Reputation (0-100)
    has_gbp = "google_business_profile" in connected_providers
    reviews_score = min(
        100, (60 if has_gbp else 40) + min(25, loc_count * 10) + min(15, int(conversions))
    )

    overall_score = round((profile_score + seo_score + social_score + reviews_score) / 4)

    action_plan: list[dict[str, Any]] = []
    if biz_count == 0 or loc_count == 0:
        action_plan.append(
            {
                "id": "complete-business-profile",
                "title": "Add your business profile & locations",
                "description": "Register your primary business and storefront locations to unlock local SEO and GBP sync.",
                "priority": "high",
                "target_tab": "businesses",
                "impact_points": 15,
            }
        )
    if len(social_channels) < 2:
        action_plan.append(
            {
                "id": "connect-social-channels",
                "title": "Connect at least 2 social channels",
                "description": "Link Meta, LinkedIn, X, or YouTube to boost cross-channel reach and engagement.",
                "priority": "medium",
                "target_tab": "integrations",
                "impact_points": 12,
            }
        )
    if not has_gbp:
        action_plan.append(
            {
                "id": "connect-gbp",
                "title": "Connect Google Business Profile",
                "description": "Sync verified Google locations and automate 5-star review responses.",
                "priority": "high",
                "target_tab": "gbp",
                "impact_points": 18,
            }
        )
    if not has_gsc:
        action_plan.append(
            {
                "id": "enable-seo-tracking",
                "title": "Run an SEO audit & connect Search Console",
                "description": "Track organic impressions, keyword rankings, and landing page health.",
                "priority": "medium",
                "target_tab": "seo",
                "impact_points": 10,
            }
        )
    if not action_plan:
        action_plan.append(
            {
                "id": "launch-ai-campaign",
                "title": "Generate a multi-channel AI campaign",
                "description": "Your foundation is strong. Use AI Creative Studio to scale weekly social output.",
                "priority": "low",
                "target_tab": "ai_studio",
                "impact_points": 8,
            }
        )

    return {
        "overall_score": overall_score,
        "trend_delta": 4 if overall_score >= 60 else 2,
        "connected_channels_count": len(connected_providers),
        "impressions_total": int(impressions),
        "engagements_total": int(engagements),
        "pillars": [
            {
                "key": "seo",
                "label": "Google Search Optimization",
                "score": seo_score,
                "max_score": 100,
                "summary": f"{int(clicks)} organic clicks tracked",
            },
            {
                "key": "social",
                "label": "Social Media Engagement",
                "score": social_score,
                "max_score": 100,
                "summary": f"{len(social_channels)} social channels connected",
            },
            {
                "key": "reviews",
                "label": "Customer Reviews",
                "score": reviews_score,
                "max_score": 100,
                "summary": "Google Business connected" if has_gbp else "GBP connection pending",
            },
            {
                "key": "profile",
                "label": "Profile Completeness",
                "score": profile_score,
                "max_score": 100,
                "summary": f"{biz_count} businesses, {loc_count} locations",
            },
        ],
        "action_plan": action_plan,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
