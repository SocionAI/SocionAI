"""
Consolidated Analytics & Business Intelligence Core Service (Prompt 34).

Provides:
  - Unified multi-channel marketing dashboard with strict Availability Status semantics
  - 10 Platform-specific reusable reports matching verified provider capabilities
  - Campaign performance, budget vs actual spend, UTM attribution & ROI analysis
  - Content performance, timing analysis & human-gated reuse candidates (no auto-republish)
  - Agency client portfolio & multi-location comparisons with strict delegation bounds
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, build_pagination_meta
from app.core.authorization import (
    Permission,
    PermissionDeniedException,
    business_role_has_permission,
    role_has_permission,
)
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext
from app.modules.analytics.aggregator import (
    get_cached_payload,
    get_or_create_analytics_settings,
    run_analytics_sync,
    set_cached_payload,
)
from app.modules.analytics.catalog import (
    METRIC_SPEC_BY_KEY,
    PLATFORM_CAPABILITY_MATRIX,
    PLATFORM_DISPLAY_NAMES,
    SUPPORTED_PLATFORMS,
    ensure_catalog_seeded,
)
from app.modules.analytics.date_utils import ResolvedDateWindow, resolve_date_window
from app.modules.analytics.models import AnalyticsDailyRollup, AnalyticsSyncRun
from app.modules.analytics.providers import (
    ProviderConnectionState,
    get_provider_connection_states,
    normalize_provider_key,
)
from app.modules.analytics.schemas import (
    AgencyClientPerformanceDTO,
    AgencyMultiLocationResponse,
    CampaignAnalyticsItemDTO,
    CampaignAnalyticsResponse,
    ContentPerformanceItemDTO,
    ContentPerformanceResponse,
    FreshnessInfoDTO,
    MetricAvailabilityStatus,
    MetricCardDTO,
    MultiLocationComparisonDTO,
    PlatformBreakdownDTO,
    PlatformReportResponse,
    TimeSeriesPointDTO,
    UnifiedDashboardResponse,
)
from app.modules.business.models import Business, BusinessLocation
from app.modules.campaigns.models import (
    Campaign,
    CampaignMetricSnapshot,
    CampaignUtmConfig,
)
from app.modules.integrations.gbp.models import (
    GoogleBusinessLocationMapping,
    GoogleBusinessReview,
)
from app.modules.integrations.google_ads.models import GoogleAdsPerformanceRecord
from app.modules.integrations.google_analytics.models import GoogleAnalyticsMetricRecord
from app.modules.integrations.pinterest.models import PinterestAnalyticsRecord
from app.modules.integrations.whatsapp.models import WhatsAppAnalyticsRecord
from app.modules.integrations.youtube.models import YouTubeAnalyticsRecord
from app.modules.publishing.models import ContentSchedule, PublishingLifecycleStatus
from app.modules.tenancy.models import AgencyClientRelationship, RelationshipStatus


def _ctx_has_perm(ctx: TenantContext, perm: Permission) -> bool:
    return role_has_permission(ctx.role, perm) or business_role_has_permission(
        getattr(ctx, "business_role", None), perm
    )


def _pct_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None:
        return None
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / abs(previous)) * 100.0, 2)


async def _ensure_rollups_populated(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    window: ResolvedDateWindow,
    provider_key: str | None = None,
) -> None:
    """
    If connected providers have no rollup rows yet in this window and no AnalyticsSyncRun
    has run cleanly for the range, perform an incremental rollup collection from local
    provider snapshots so dashboards immediately reflect connected accounts.
    """
    existing_run = (
        await db.execute(
            select(AnalyticsSyncRun.id)
            .where(
                AnalyticsSyncRun.organization_id == organization_id,
                AnalyticsSyncRun.period_start <= window.start_date,
                AnalyticsSyncRun.period_end >= window.end_date,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing_run is not None:
        return

    existing_rollup = (
        await db.execute(
            select(AnalyticsDailyRollup.id)
            .where(
                AnalyticsDailyRollup.organization_id == organization_id,
                AnalyticsDailyRollup.rollup_date >= window.start_date,
                AnalyticsDailyRollup.rollup_date <= window.end_date,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing_rollup is not None:
        return

    states = await get_provider_connection_states(db, organization_id=organization_id)
    has_active_conn = any(
        st.connection_count > 0
        and st.availability_status
        not in (
            MetricAvailabilityStatus.NOT_CONNECTED,
            MetricAvailabilityStatus.NOT_SYNCHRONIZED,
            MetricAvailabilityStatus.PERMISSION_UNAVAILABLE,
        )
        for st in states.values()
    )
    if has_active_conn:
        await run_analytics_sync(
            db,
            organization_id=organization_id,
            start_date=window.prev_start_date,
            end_date=window.end_date,
            timezone_name=window.timezone_name,
            provider_key=provider_key,
        )


def _aggregate_rollup_metric(
    rows: list[AnalyticsDailyRollup],
    *,
    metric_key: str,
    agg_type: str,
    provider_states: dict[str, ProviderConnectionState],
    platforms_filter: list[str] | None = None,
    can_view_ads: bool = True,
    can_view_financial: bool = True,
) -> tuple[float | None, MetricAvailabilityStatus, str | None, str | None, bool]:
    """
    Compute aggregate metric value + strict availability status without fabricating zeros.
    Returns: (value, availability_status, status_reason, currency_code, mixed_currencies)
    """
    spec = METRIC_SPEC_BY_KEY.get(metric_key)
    if spec:
        if spec.is_advertising and not can_view_ads:
            return (
                None,
                MetricAvailabilityStatus.PERMISSION_UNAVAILABLE,
                "Requires analytics:ads_view permission.",
                None,
                False,
            )
        if spec.is_financial and not can_view_financial:
            return (
                None,
                MetricAvailabilityStatus.PERMISSION_UNAVAILABLE,
                "Requires analytics:financial_view permission.",
                None,
                False,
            )

    eligible_providers = set(spec.supported_providers) if spec else set(SUPPORTED_PLATFORMS)
    if platforms_filter:
        eligible_providers &= set(platforms_filter)

    if not eligible_providers:
        return (
            None,
            MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER,
            "Selected platform filter does not support this metric.",
            None,
            False,
        )

    matching = [
        r
        for r in rows
        if r.metric_key == metric_key
        and (not platforms_filter or r.provider_key in platforms_filter)
    ]

    if matching:
        currencies = {r.currency_code for r in matching if r.currency_code}
        if spec and spec.is_financial and len(currencies) > 1:
            return (
                None,
                MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER,
                f"Mixed currencies detected ({', '.join(sorted(currencies))}); filter by single account.",
                None,
                True,
            )
        ccy = next(iter(currencies), None)

        if agg_type == "LAST":
            latest_by_scope: dict[str, tuple[date, Decimal]] = {}
            for r in matching:
                prev_entry = latest_by_scope.get(r.scope_key)
                if prev_entry is None or r.rollup_date >= prev_entry[0]:
                    latest_by_scope[r.scope_key] = (r.rollup_date, Decimal(r.metric_value))
            total_val = float(sum(v for _, v in latest_by_scope.values()))
        elif agg_type == "AVG":
            nums = [Decimal(r.numerator_value) for r in matching if r.numerator_value is not None]
            dens = [
                Decimal(r.denominator_value) for r in matching if r.denominator_value is not None
            ]
            if nums and dens and sum(dens) > 0:
                total_val = round(float(sum(nums) / sum(dens)), 2)
            else:
                vals = [Decimal(r.metric_value) for r in matching]
                total_val = round(float(sum(vals) / len(vals)), 2)
        else:
            total_val = round(float(sum(Decimal(r.metric_value) for r in matching)), 4)

        status_val = (
            MetricAvailabilityStatus.ACTUAL_ZERO
            if total_val == 0.0
            else MetricAvailabilityStatus.AVAILABLE
        )
        return total_val, status_val, None, ccy, False

    # No matching rows: classify why based on eligible provider states
    relevant_states = [provider_states[p] for p in eligible_providers if p in provider_states]
    connected_states = [
        s
        for s in relevant_states
        if s.availability_status != MetricAvailabilityStatus.NOT_CONNECTED
    ]
    if not connected_states:
        return (
            None,
            MetricAvailabilityStatus.NOT_CONNECTED,
            f"Connect {', '.join(PLATFORM_DISPLAY_NAMES[p] for p in sorted(eligible_providers)[:3])} to unlock.",
            None,
            False,
        )
    if all(
        s.availability_status == MetricAvailabilityStatus.PERMISSION_UNAVAILABLE
        for s in connected_states
    ):
        return (
            None,
            MetricAvailabilityStatus.PERMISSION_UNAVAILABLE,
            connected_states[0].last_error or "Required OAuth scopes or API permissions missing.",
            None,
            False,
        )
    if all(s.availability_status == MetricAvailabilityStatus.SYNC_FAILED for s in connected_states):
        return (
            None,
            MetricAvailabilityStatus.SYNC_FAILED,
            connected_states[0].last_error or "Latest analytics synchronization failed.",
            None,
            False,
        )
    if any(
        s.availability_status == MetricAvailabilityStatus.NOT_SYNCHRONIZED for s in connected_states
    ):
        return (
            None,
            MetricAvailabilityStatus.NOT_SYNCHRONIZED,
            "Account connected; awaiting initial analytics sync.",
            None,
            False,
        )
    return (
        None,
        MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER,
        "Provider returned no records for the requested metric and period.",
        None,
        False,
    )


async def get_unified_dashboard(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str | None = None,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    platforms: list[str] | None = None,
    campaign_id: uuid.UUID | None = None,
    content_type: str | None = None,
    compare_previous: bool = True,
) -> UnifiedDashboardResponse:
    """Build centralized unified BI dashboard across all connected channels."""
    await ensure_catalog_seeded(db)
    settings_row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    resolved_tz = timezone_name or settings_row.default_timezone or "UTC"
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=resolved_tz,
    )

    norm_platforms = [
        normalize_provider_key(p)
        for p in (platforms or [])
        if normalize_provider_key(p) in SUPPORTED_PLATFORMS
    ] or None

    can_view_ads = _ctx_has_perm(ctx, Permission.ANALYTICS_ADS_VIEW)
    can_view_financial = _ctx_has_perm(ctx, Permission.ANALYTICS_FINANCIAL_VIEW)

    cache_key = (
        f"analytics:cache:{ctx.organization.id}:unified:{window.preset}:{window.start_date}:"
        f"{window.end_date}:{window.timezone_name}:{business_id}:{location_id}:"
        f"{','.join(norm_platforms or [])}:{campaign_id}:{content_type}:{compare_previous}:"
        f"{int(can_view_ads)}:{int(can_view_financial)}"
    )
    cached = await get_cached_payload(cache_key)
    if cached:
        return UnifiedDashboardResponse.model_validate(cached)

    await _ensure_rollups_populated(db, organization_id=ctx.organization.id, window=window)

    states = await get_provider_connection_states(
        db,
        organization_id=ctx.organization.id,
        business_id=business_id,
        location_id=location_id,
    )

    rollup_stmt = select(AnalyticsDailyRollup).where(
        AnalyticsDailyRollup.organization_id == ctx.organization.id,
        AnalyticsDailyRollup.rollup_date >= window.prev_start_date,
        AnalyticsDailyRollup.rollup_date <= window.end_date,
    )
    if business_id is not None:
        rollup_stmt = rollup_stmt.where(AnalyticsDailyRollup.business_id == business_id)
    if location_id is not None:
        rollup_stmt = rollup_stmt.where(AnalyticsDailyRollup.location_id == location_id)
    if norm_platforms:
        rollup_stmt = rollup_stmt.where(AnalyticsDailyRollup.provider_key.in_(norm_platforms))

    all_rollups = list((await db.execute(rollup_stmt)).scalars().all())
    cur_rows = [r for r in all_rollups if r.rollup_date >= window.start_date]
    prev_rows = [r for r in all_rollups if r.rollup_date <= window.prev_end_date]

    # Auxiliary summaries from native modules (publishing, GBP reviews, campaigns)
    pub_summary = await _build_publishing_summary(
        db,
        organization_id=ctx.organization.id,
        window=window,
        business_id=business_id,
        content_type=content_type,
    )
    review_summary = await _build_review_summary(
        db,
        organization_id=ctx.organization.id,
        window=window,
        business_id=business_id,
    )
    campaign_summary = await _build_campaign_summary_block(
        db,
        organization_id=ctx.organization.id,
        window=window,
        campaign_id=campaign_id,
    )

    # Core unified KPI cards
    cards: list[MetricCardDTO] = []
    mixed_currencies = False
    detected_currencies: set[str] = set()

    primary_card_keys = [
        "impressions",
        "reach",
        "engagement",
        "engagement_rate",
        "followers",
        "followers_gained",
        "profile_views",
        "sessions",
        "clicks",
        "leads",
        "conversions",
        "conversion_rate",
        "average_review_rating",
        "spend",
        "cpc",
        "cpl",
        "roas",
    ]

    computed_cur: dict[str, float | None] = {}
    computed_prev: dict[str, float | None] = {}
    card_statuses: dict[str, tuple[MetricAvailabilityStatus, str | None, str | None]] = {}

    for mkey in (
        "impressions",
        "reach",
        "engagement",
        "followers",
        "followers_gained",
        "profile_views",
        "sessions",
        "clicks",
        "conversions",
        "average_review_rating",
        "spend",
        "conversion_value",
    ):
        spec = METRIC_SPEC_BY_KEY[mkey]
        val, st, reason, ccy, is_mixed = _aggregate_rollup_metric(
            cur_rows,
            metric_key=mkey,
            agg_type=spec.aggregation_type,
            provider_states=states,
            platforms_filter=norm_platforms,
            can_view_ads=can_view_ads,
            can_view_financial=can_view_financial,
        )
        if is_mixed:
            mixed_currencies = True
        if ccy:
            detected_currencies.add(ccy)
        computed_cur[mkey] = val
        card_statuses[mkey] = (st, reason, ccy)

        if compare_previous:
            p_val, _, _, _, _ = _aggregate_rollup_metric(
                prev_rows,
                metric_key=mkey,
                agg_type=spec.aggregation_type,
                provider_states=states,
                platforms_filter=norm_platforms,
                can_view_ads=can_view_ads,
                can_view_financial=can_view_financial,
            )
            computed_prev[mkey] = p_val
        else:
            computed_prev[mkey] = None

    # Leads from campaign snapshots if rollup leads not populated directly
    leads_val, leads_st, leads_reason, _, _ = _aggregate_rollup_metric(
        cur_rows,
        metric_key="leads",
        agg_type="SUM",
        provider_states=states,
        platforms_filter=norm_platforms,
        can_view_ads=can_view_ads,
        can_view_financial=can_view_financial,
    )
    if leads_val is None and campaign_summary["total_leads"] is not None:
        leads_val = float(campaign_summary["total_leads"])
        leads_st = (
            MetricAvailabilityStatus.ACTUAL_ZERO
            if leads_val == 0
            else MetricAvailabilityStatus.AVAILABLE
        )
        leads_reason = None
    computed_cur["leads"] = leads_val
    computed_prev["leads"] = (
        float(campaign_summary["prev_leads"])
        if compare_previous and campaign_summary["prev_leads"] is not None
        else None
    )
    card_statuses["leads"] = (leads_st, leads_reason, None)

    # Derived ratio metrics (never fabricated / never div-by-zero)
    _compute_derived_ratios(
        computed_cur=computed_cur,
        computed_prev=computed_prev,
        card_statuses=card_statuses,
        can_view_ads=can_view_ads,
        can_view_financial=can_view_financial,
        mixed_currencies=mixed_currencies,
        primary_currency=next(iter(detected_currencies), None),
    )

    for mkey in primary_card_keys:
        spec = METRIC_SPEC_BY_KEY[mkey]
        st, reason, ccy = card_statuses[mkey]
        cur_v = computed_cur.get(mkey)
        prv_v = computed_prev.get(mkey)
        cards.append(
            MetricCardDTO(
                metric_key=mkey,
                display_name=spec.display_name,
                category=spec.category,
                unit=spec.unit,
                value=cur_v,
                previous_value=prv_v,
                change_percent=_pct_change(cur_v, prv_v) if compare_previous else None,
                currency_code=ccy,
                availability_status=st,
                status_reason=reason,
                supported_providers=list(spec.supported_providers),
            )
        )

    # Daily time-series aligned over local dates
    time_series = _build_time_series(
        cur_rows=cur_rows,
        prev_rows=prev_rows,
        window=window,
        compare_previous=compare_previous,
        can_view_ads=can_view_ads,
        can_view_financial=can_view_financial,
    )

    # Per-platform breakdown & freshness
    platform_breakdown: list[PlatformBreakdownDTO] = []
    freshness: list[FreshnessInfoDTO] = []
    for pkey in SUPPORTED_PLATFORMS:
        st = states.get(
            pkey,
            ProviderConnectionState(
                provider_key=pkey,
                display_name=PLATFORM_DISPLAY_NAMES[pkey],
                connection_status="DISCONNECTED",
                availability_status=MetricAvailabilityStatus.NOT_CONNECTED,
            ),
        )
        freshness.append(
            FreshnessInfoDTO(
                provider_key=pkey,
                display_name=st.display_name,
                connection_status=st.connection_status,
                availability_status=st.availability_status,
                last_synced_at=st.last_synced_at,
                freshness_lag_seconds=st.freshness_lag_seconds,
                last_error=st.last_error,
                unsupported_notes=st.unsupported_notes,
            )
        )
        p_rows = [r for r in cur_rows if r.provider_key == pkey]

        def _pval(
            mk: str,
            agg: str = "SUM",
            *,
            _rows: list[AnalyticsDailyRollup] = p_rows,
            _pkey: str = pkey,
            _st: ProviderConnectionState = st,
        ) -> float | None:
            v, _, _, _, _ = _aggregate_rollup_metric(
                _rows,
                metric_key=mk,
                agg_type=agg,
                provider_states={_pkey: _st},
                platforms_filter=[_pkey],
                can_view_ads=can_view_ads,
                can_view_financial=can_view_financial,
            )
            return v

        p_ccy = next((r.currency_code for r in p_rows if r.currency_code), None)
        platform_breakdown.append(
            PlatformBreakdownDTO(
                provider_key=pkey,
                display_name=st.display_name,
                availability_status=st.availability_status,
                connection_count=st.connection_count,
                impressions=_pval("impressions"),
                reach=_pval("reach"),
                engagement=_pval("engagement"),
                followers=_pval("followers", "LAST"),
                clicks=_pval("clicks") or _pval("website_clicks"),
                conversions=_pval("conversions"),
                spend=_pval("spend"),
                currency_code=p_ccy,
                last_synced_at=st.last_synced_at,
            )
        )

    response = UnifiedDashboardResponse(
        organization_id=ctx.organization.id,
        business_id=business_id,
        location_id=location_id,
        preset=window.preset,
        timezone_name=window.timezone_name,
        start_date=window.start_date,
        end_date=window.end_date,
        prev_start_date=window.prev_start_date,
        prev_end_date=window.prev_end_date,
        currency_code=next(iter(detected_currencies), settings_row.default_currency)
        if not mixed_currencies
        else None,
        mixed_currencies_detected=mixed_currencies,
        ai_insights_enabled=settings_row.ai_insights_enabled,
        cards=cards,
        time_series=time_series,
        platform_breakdown=platform_breakdown,
        freshness=freshness,
        publishing_summary=pub_summary,
        review_summary=review_summary,
        campaign_summary=campaign_summary,
    )
    await set_cached_payload(cache_key, response.model_dump(mode="json"))
    return response


def _compute_derived_ratios(
    *,
    computed_cur: dict[str, float | None],
    computed_prev: dict[str, float | None],
    card_statuses: dict[str, tuple[MetricAvailabilityStatus, str | None, str | None]],
    can_view_ads: bool,
    can_view_financial: bool,
    mixed_currencies: bool,
    primary_currency: str | None,
) -> None:
    def _ratio(num: float | None, den: float | None, scale: float = 1.0) -> float | None:
        if num is None or den is None or den <= 0:
            return None
        return round((num / den) * scale, 4)

    # engagement_rate
    er = _ratio(computed_cur.get("engagement"), computed_cur.get("impressions"), 100.0)
    computed_cur["engagement_rate"] = er
    computed_prev["engagement_rate"] = _ratio(
        computed_prev.get("engagement"), computed_prev.get("impressions"), 100.0
    )
    card_statuses["engagement_rate"] = (
        MetricAvailabilityStatus.AVAILABLE if er is not None else card_statuses["impressions"][0],
        None if er is not None else "Requires both engagements and impressions.",
        None,
    )

    # conversion_rate
    conv_den = computed_cur.get("clicks") or computed_cur.get("sessions")
    prev_den = computed_prev.get("clicks") or computed_prev.get("sessions")
    cr = _ratio(computed_cur.get("conversions"), conv_den, 100.0)
    computed_cur["conversion_rate"] = cr
    computed_prev["conversion_rate"] = _ratio(computed_prev.get("conversions"), prev_den, 100.0)
    card_statuses["conversion_rate"] = (
        MetricAvailabilityStatus.AVAILABLE if cr is not None else card_statuses["conversions"][0],
        None if cr is not None else "Requires conversions and clicks/sessions.",
        None,
    )

    # Financial / Advertising derived KPIs
    for rkey in ("cpc", "cpl", "roas"):
        if not can_view_ads:
            computed_cur[rkey] = None
            computed_prev[rkey] = None
            card_statuses[rkey] = (
                MetricAvailabilityStatus.PERMISSION_UNAVAILABLE,
                "Requires analytics:ads_view permission.",
                None,
            )
        elif not can_view_financial:
            computed_cur[rkey] = None
            computed_prev[rkey] = None
            card_statuses[rkey] = (
                MetricAvailabilityStatus.PERMISSION_UNAVAILABLE,
                "Requires analytics:financial_view permission.",
                None,
            )
        elif mixed_currencies:
            computed_cur[rkey] = None
            computed_prev[rkey] = None
            card_statuses[rkey] = (
                MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER,
                "Mixed currencies detected across spend sources.",
                None,
            )

    if can_view_ads and can_view_financial and not mixed_currencies:
        cpc = _ratio(computed_cur.get("spend"), computed_cur.get("clicks"), 1.0)
        computed_cur["cpc"] = cpc
        computed_prev["cpc"] = _ratio(computed_prev.get("spend"), computed_prev.get("clicks"), 1.0)
        card_statuses["cpc"] = (
            MetricAvailabilityStatus.AVAILABLE if cpc is not None else card_statuses["spend"][0],
            None if cpc is not None else "Requires verified ad spend and clicks.",
            primary_currency,
        )

        cpl = _ratio(computed_cur.get("spend"), computed_cur.get("leads"), 1.0)
        computed_cur["cpl"] = cpl
        computed_prev["cpl"] = _ratio(computed_prev.get("spend"), computed_prev.get("leads"), 1.0)
        card_statuses["cpl"] = (
            MetricAvailabilityStatus.AVAILABLE if cpl is not None else card_statuses["leads"][0],
            None if cpl is not None else "Requires verified spend and attributed leads.",
            primary_currency,
        )

        # ROAS strictly requires conversion_value > 0
        cv = computed_cur.get("conversion_value")
        sp = computed_cur.get("spend")
        roas = (
            round(cv / sp, 4) if (cv is not None and cv > 0 and sp is not None and sp > 0) else None
        )
        computed_cur["roas"] = roas
        p_cv = computed_prev.get("conversion_value")
        p_sp = computed_prev.get("spend")
        computed_prev["roas"] = (
            round(p_cv / p_sp, 4)
            if (p_cv is not None and p_cv > 0 and p_sp is not None and p_sp > 0)
            else None
        )
        card_statuses["roas"] = (
            MetricAvailabilityStatus.AVAILABLE
            if roas is not None
            else MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER,
            None
            if roas is not None
            else "ROAS requires configured conversion value data and positive ad spend.",
            None,
        )


def _build_time_series(
    *,
    cur_rows: list[AnalyticsDailyRollup],
    prev_rows: list[AnalyticsDailyRollup],
    window: ResolvedDateWindow,
    compare_previous: bool,
    can_view_ads: bool,
    can_view_financial: bool,
) -> list[TimeSeriesPointDTO]:
    cur_by_day: dict[date, dict[str, float]] = {}
    for r in cur_rows:
        spec = METRIC_SPEC_BY_KEY.get(r.metric_key)
        if spec and (
            (spec.is_advertising and not can_view_ads)
            or (spec.is_financial and not can_view_financial)
        ):
            continue
        bucket = cur_by_day.setdefault(r.rollup_date, {})
        bucket[r.metric_key] = round(bucket.get(r.metric_key, 0.0) + float(r.metric_value), 4)

    prev_by_offset: dict[int, dict[str, float]] = {}
    if compare_previous:
        for r in prev_rows:
            spec = METRIC_SPEC_BY_KEY.get(r.metric_key)
            if spec and (
                (spec.is_advertising and not can_view_ads)
                or (spec.is_financial and not can_view_financial)
            ):
                continue
            offset = (r.rollup_date - window.prev_start_date).days
            bucket = prev_by_offset.setdefault(offset, {})
            bucket[r.metric_key] = round(bucket.get(r.metric_key, 0.0) + float(r.metric_value), 4)

    points: list[TimeSeriesPointDTO] = []
    for idx in range(window.days_count):
        cur_day = window.start_date.fromordinal(window.start_date.toordinal() + idx)
        points.append(
            TimeSeriesPointDTO(
                date_key=cur_day,
                label=cur_day.strftime("%b %d"),
                metrics=cur_by_day.get(cur_day, {}),
                previous_metrics=prev_by_offset.get(idx, {}) if compare_previous else {},
            )
        )
    return points


async def _build_publishing_summary(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    window: ResolvedDateWindow,
    business_id: uuid.UUID | None = None,
    content_type: str | None = None,
) -> dict[str, Any]:
    stmt = select(ContentSchedule).where(
        ContentSchedule.organization_id == organization_id,
        ContentSchedule.deleted_at.is_(None),
    )
    if business_id is not None:
        stmt = stmt.where(ContentSchedule.business_id == business_id)
    if content_type:
        stmt = stmt.where(ContentSchedule.content_type == content_type)
    schedules = (await db.execute(stmt)).scalars().all()
    in_window = [
        s
        for s in schedules
        if window.start_utc <= (s.scheduled_at_utc or s.created_at) <= window.end_utc
    ]
    published = sum(
        1 for s in in_window if s.aggregate_status == PublishingLifecycleStatus.PUBLISHED.value
    )
    scheduled = sum(
        1 for s in in_window if s.aggregate_status == PublishingLifecycleStatus.SCHEDULED.value
    )
    failed = sum(
        1 for s in in_window if s.aggregate_status == PublishingLifecycleStatus.FAILED.value
    )
    return {
        "total_posts": len(in_window),
        "published_posts": published,
        "scheduled_posts": scheduled,
        "failed_posts": failed,
        "completion_rate_pct": round((published / len(in_window)) * 100.0, 2)
        if in_window
        else None,
    }


async def _build_review_summary(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    window: ResolvedDateWindow,
    business_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    stmt = select(GoogleBusinessReview).where(
        GoogleBusinessReview.organization_id == organization_id
    )
    if business_id is not None:
        loc_ids = (
            (
                await db.execute(
                    select(GoogleBusinessLocationMapping.gbp_location_id).where(
                        GoogleBusinessLocationMapping.organization_id == organization_id,
                        GoogleBusinessLocationMapping.business_id == business_id,
                        GoogleBusinessLocationMapping.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        if not loc_ids:
            return {"reviews_count": 0, "average_rating": None, "reply_rate_pct": None}
        stmt = stmt.where(GoogleBusinessReview.gbp_location_id.in_(loc_ids))
    revs = (await db.execute(stmt)).scalars().all()
    in_win = [
        r
        for r in revs
        if window.start_date <= (r.review_created_at or r.created_at).date() <= window.end_date
    ]
    if not in_win:
        return {"reviews_count": 0, "average_rating": None, "reply_rate_pct": None}
    avg = round(sum(int(r.numeric_rating) for r in in_win) / len(in_win), 2)
    replied = sum(1 for r in in_win if r.has_reply)
    return {
        "reviews_count": len(in_win),
        "average_rating": avg,
        "reply_rate_pct": round((replied / len(in_win)) * 100.0, 2),
    }


async def _build_campaign_summary_block(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    window: ResolvedDateWindow,
    campaign_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    stmt = select(CampaignMetricSnapshot).where(
        CampaignMetricSnapshot.organization_id == organization_id,
        CampaignMetricSnapshot.metric_date >= window.prev_start_date,
        CampaignMetricSnapshot.metric_date <= window.end_date,
    )
    if campaign_id is not None:
        stmt = stmt.where(CampaignMetricSnapshot.campaign_id == campaign_id)
    snaps = (await db.execute(stmt)).scalars().all()
    cur = [s for s in snaps if s.metric_date >= window.start_date]
    prv = [s for s in snaps if s.metric_date <= window.prev_end_date]

    active_campaigns = (
        (
            await db.execute(
                select(Campaign.id).where(
                    Campaign.organization_id == organization_id,
                    Campaign.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )

    return {
        "total_campaigns": len(active_campaigns),
        "total_leads": sum(int(s.leads or 0) for s in cur) if cur else None,
        "prev_leads": sum(int(s.leads or 0) for s in prv) if prv else None,
        "total_conversions": sum(int(s.conversions or 0) for s in cur) if cur else None,
        "total_spend_cents": sum(int(s.spend_cents or 0) for s in cur) if cur else None,
    }


async def get_platform_report(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    provider_key: str,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str | None = None,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
) -> PlatformReportResponse:
    """Return a platform-specific BI report strictly constrained to verified provider capabilities."""
    norm_key = normalize_provider_key(provider_key)
    if norm_key not in PLATFORM_CAPABILITY_MATRIX:
        raise ResourceNotFoundException(f"Unknown analytics platform '{provider_key}'.")

    await ensure_catalog_seeded(db)
    settings_row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name or settings_row.default_timezone or "UTC",
    )
    await _ensure_rollups_populated(
        db, organization_id=ctx.organization.id, window=window, provider_key=norm_key
    )

    states = await get_provider_connection_states(
        db,
        organization_id=ctx.organization.id,
        business_id=business_id,
        location_id=location_id,
    )
    st = states.get(
        norm_key,
        ProviderConnectionState(
            provider_key=norm_key,
            display_name=PLATFORM_DISPLAY_NAMES[norm_key],
            connection_status="DISCONNECTED",
            availability_status=MetricAvailabilityStatus.NOT_CONNECTED,
        ),
    )
    cap = PLATFORM_CAPABILITY_MATRIX[norm_key]

    can_view_ads = _ctx_has_perm(ctx, Permission.ANALYTICS_ADS_VIEW)
    can_view_financial = _ctx_has_perm(ctx, Permission.ANALYTICS_FINANCIAL_VIEW)

    stmt = select(AnalyticsDailyRollup).where(
        AnalyticsDailyRollup.organization_id == ctx.organization.id,
        AnalyticsDailyRollup.provider_key == norm_key,
        AnalyticsDailyRollup.rollup_date >= window.prev_start_date,
        AnalyticsDailyRollup.rollup_date <= window.end_date,
    )
    if business_id is not None:
        stmt = stmt.where(AnalyticsDailyRollup.business_id == business_id)
    if location_id is not None:
        stmt = stmt.where(AnalyticsDailyRollup.location_id == location_id)
    all_rows = list((await db.execute(stmt)).scalars().all())
    cur_rows = [r for r in all_rows if r.rollup_date >= window.start_date]
    prev_rows = [r for r in all_rows if r.rollup_date <= window.prev_end_date]

    cards: list[MetricCardDTO] = []
    supported_metrics: list[str] = list(cap["supported_metrics"])
    computed_map: dict[str, float | None] = {}
    for mkey in supported_metrics:
        spec = METRIC_SPEC_BY_KEY.get(mkey)
        if spec is None:
            continue
        cur_v, avail_st, reason, ccy, _ = _aggregate_rollup_metric(
            cur_rows,
            metric_key=mkey,
            agg_type=spec.aggregation_type,
            provider_states={norm_key: st},
            platforms_filter=[norm_key],
            can_view_ads=can_view_ads,
            can_view_financial=can_view_financial,
        )
        prv_v, _, _, _, _ = _aggregate_rollup_metric(
            prev_rows,
            metric_key=mkey,
            agg_type=spec.aggregation_type,
            provider_states={norm_key: st},
            platforms_filter=[norm_key],
            can_view_ads=can_view_ads,
            can_view_financial=can_view_financial,
        )
        computed_map[mkey] = cur_v
        cards.append(
            MetricCardDTO(
                metric_key=mkey,
                display_name=spec.display_name,
                category=spec.category,
                unit=spec.unit,
                value=cur_v,
                previous_value=prv_v,
                change_percent=_pct_change(cur_v, prv_v),
                currency_code=ccy,
                availability_status=avail_st,
                status_reason=reason,
                supported_providers=list(spec.supported_providers),
            )
        )

    time_series = _build_time_series(
        cur_rows=cur_rows,
        prev_rows=prev_rows,
        window=window,
        compare_previous=True,
        can_view_ads=can_view_ads,
        can_view_financial=can_view_financial,
    )

    breakdown_rows, top_items = await _build_platform_specific_details(
        db,
        organization_id=ctx.organization.id,
        provider_key=norm_key,
        window=window,
        cur_rows=cur_rows,
    )

    return PlatformReportResponse(
        provider_key=norm_key,
        display_name=st.display_name,
        preset=window.preset,
        timezone_name=window.timezone_name,
        start_date=window.start_date,
        end_date=window.end_date,
        availability_status=st.availability_status,
        status_reason=st.last_error,
        supported_metrics=supported_metrics,
        unsupported_notes=st.unsupported_notes,
        freshness=FreshnessInfoDTO(
            provider_key=norm_key,
            display_name=st.display_name,
            connection_status=st.connection_status,
            availability_status=st.availability_status,
            last_synced_at=st.last_synced_at,
            freshness_lag_seconds=st.freshness_lag_seconds,
            last_error=st.last_error,
            unsupported_notes=st.unsupported_notes,
        ),
        cards=cards,
        time_series=time_series,
        breakdown_rows=breakdown_rows,
        top_items=top_items,
    )


async def _build_platform_specific_details(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    provider_key: str,
    window: ResolvedDateWindow,
    cur_rows: list[AnalyticsDailyRollup],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    breakdown: list[dict[str, Any]] = []
    top_items: list[dict[str, Any]] = []

    if provider_key == "gbp":
        loc_map: dict[str, dict[str, Any]] = {}
        kw_map: dict[str, int] = {}
        for r in cur_rows:
            title = str((r.dimensions_json or {}).get("location_title") or r.external_account_id)
            bucket = loc_map.setdefault(
                r.external_account_id,
                {
                    "location": title,
                    "impressions": 0,
                    "calls": 0,
                    "website_clicks": 0,
                    "directions": 0,
                },
            )
            if r.metric_key in ("impressions", "calls", "website_clicks"):
                bucket[r.metric_key] += int(r.metric_value)
            elif r.metric_key == "direction_requests":
                bucket["directions"] += int(r.metric_value)
            for kw in (r.dimensions_json or {}).get("search_keywords") or []:
                k_txt = str(kw.get("keyword") or "")
                if k_txt:
                    kw_map[k_txt] = max(kw_map.get(k_txt, 0), int(kw.get("impressions") or 0))
        breakdown = list(loc_map.values())
        top_items = [
            {"search_keyword": k, "impressions": v}
            for k, v in sorted(kw_map.items(), key=lambda x: x[1], reverse=True)[:10]
        ]

    elif provider_key == "youtube":
        yt_rows = (
            (
                await db.execute(
                    select(YouTubeAnalyticsRecord)
                    .where(
                        YouTubeAnalyticsRecord.organization_id == organization_id,
                        YouTubeAnalyticsRecord.period_start >= window.start_utc,
                        YouTubeAnalyticsRecord.period_start <= window.end_utc,
                    )
                    .order_by(desc(YouTubeAnalyticsRecord.views))
                    .limit(20)
                )
            )
            .scalars()
            .all()
        )
        top_items = [
            {
                "video_id": r.youtube_video_id or r.dimension_value or "channel",
                "scope": r.report_scope,
                "views": r.views,
                "watch_time_minutes": r.estimated_minutes_watched,
                "avg_view_duration_sec": r.average_view_duration,
                "avg_view_percentage": r.average_view_percentage,
                "likes": r.likes,
                "comments": r.comments,
            }
            for r in yt_rows
        ]

    elif provider_key == "pinterest":
        pin_rows = (
            (
                await db.execute(
                    select(PinterestAnalyticsRecord)
                    .where(
                        PinterestAnalyticsRecord.organization_id == organization_id,
                        PinterestAnalyticsRecord.period_start >= window.start_utc,
                        PinterestAnalyticsRecord.period_start <= window.end_utc,
                    )
                    .order_by(desc(PinterestAnalyticsRecord.impressions))
                    .limit(20)
                )
            )
            .scalars()
            .all()
        )
        top_items = [
            {
                "pin_id": r.pinterest_pin_id or r.report_scope,
                "impressions": r.impressions,
                "saves": r.saves,
                "pin_clicks": r.pin_clicks,
                "outbound_clicks": r.outbound_clicks,
                "engagement": r.engagement,
            }
            for r in pin_rows
        ]

    elif provider_key == "whatsapp":
        wa_rows = (
            (
                await db.execute(
                    select(WhatsAppAnalyticsRecord).where(
                        WhatsAppAnalyticsRecord.organization_id == organization_id,
                        WhatsAppAnalyticsRecord.period_start >= window.start_utc,
                        WhatsAppAnalyticsRecord.period_start <= window.end_utc,
                    )
                )
            )
            .scalars()
            .all()
        )
        by_cat: dict[str, dict[str, Any]] = {}
        for r in wa_rows:
            cat = r.pricing_category or r.country_code or "GENERAL"
            b = by_cat.setdefault(
                cat, {"category": cat, "sent": 0, "delivered": 0, "read": 0, "failed": 0}
            )
            b["sent"] += int(r.sent_count or 0)
            b["delivered"] += int(r.delivered_count or 0)
            b["read"] += int(r.read_count or 0)
            b["failed"] += int(r.failed_count or 0)
        breakdown = list(by_cat.values())

    elif provider_key == "google_ads":
        ads_rows = (
            (
                await db.execute(
                    select(GoogleAdsPerformanceRecord).where(
                        GoogleAdsPerformanceRecord.organization_id == organization_id,
                        GoogleAdsPerformanceRecord.date_key >= window.start_date.isoformat(),
                        GoogleAdsPerformanceRecord.date_key <= window.end_date.isoformat(),
                    )
                )
            )
            .scalars()
            .all()
        )
        by_camp: dict[str, dict[str, Any]] = {}
        for r in ads_rows:
            name = r.entity_name or r.external_entity_id
            b = by_camp.setdefault(
                name,
                {
                    "campaign": name,
                    "currency": r.currency_code,
                    "impressions": 0,
                    "clicks": 0,
                    "spend": 0.0,
                    "conversions": 0.0,
                    "conversion_value": 0.0,
                },
            )
            b["impressions"] += int(r.impressions or 0)
            b["clicks"] += int(r.clicks or 0)
            b["spend"] = round(b["spend"] + float(r.cost_micros or 0) / 1_000_000.0, 2)
            b["conversions"] = round(b["conversions"] + float(r.conversions or 0), 2)
            b["conversion_value"] = round(
                b["conversion_value"] + float(r.conversions_value or 0), 2
            )
        for item in by_camp.values():
            item["ctr_pct"] = (
                round((item["clicks"] / item["impressions"]) * 100.0, 2)
                if item["impressions"] > 0
                else None
            )
            item["cpc"] = round(item["spend"] / item["clicks"], 2) if item["clicks"] > 0 else None
            item["cpa"] = (
                round(item["spend"] / item["conversions"], 2) if item["conversions"] > 0 else None
            )
            item["roas"] = (
                round(item["conversion_value"] / item["spend"], 2)
                if item["conversion_value"] > 0 and item["spend"] > 0
                else None
            )
        breakdown = list(by_camp.values())

    elif provider_key == "google_analytics":
        ga_rows = (
            (
                await db.execute(
                    select(GoogleAnalyticsMetricRecord).where(
                        GoogleAnalyticsMetricRecord.organization_id == organization_id,
                        GoogleAnalyticsMetricRecord.is_realtime.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        src_buckets: dict[str, dict[str, Any]] = {}
        for r in ga_rows:
            r_date = r.reporting_period_start.date()
            if r_date < window.start_date or r_date > window.end_date:
                continue
            dims = r.dimensions_json or {}
            source = str(
                dims.get("sessionSourceMedium")
                or dims.get("landingPage")
                or dims.get("campaignName")
                or r.report_category
            )
            b = src_buckets.setdefault(
                source, {"dimension": source, "sessions": 0.0, "users": 0.0, "conversions": 0.0}
            )
            mlow = (r.metric_name or "").lower()
            if mlow == "sessions":
                b["sessions"] += float(r.metric_value or 0)
            elif mlow in ("totalusers", "activeusers"):
                b["users"] += float(r.metric_value or 0)
            elif mlow in ("conversions", "keyevents"):
                b["conversions"] += float(r.metric_value or 0)
        breakdown = list(src_buckets.values())

    else:
        # Generic scope breakdown from daily rollups
        by_scope: dict[str, dict[str, Any]] = {}
        for r in cur_rows:
            b = by_scope.setdefault(r.external_account_id, {"account": r.external_account_id})
            b[r.metric_key] = round(float(b.get(r.metric_key, 0.0)) + float(r.metric_value), 2)
        breakdown = list(by_scope.values())

    return breakdown, top_items


async def get_campaign_analytics(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str | None = None,
    business_id: uuid.UUID | None = None,
    campaign_id: uuid.UUID | None = None,
    query: ListQueryParams | None = None,
) -> tuple[CampaignAnalyticsResponse, dict[str, Any]]:
    """
    Consolidated campaign performance view integrating CampaignBudget, CampaignMetricSnapshot,
    CampaignUtmConfig, and single-currency ROI calculations (strictly read-only).
    """
    settings_row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name or settings_row.default_timezone or "UTC",
    )
    can_view_financial = _ctx_has_perm(ctx, Permission.ANALYTICS_FINANCIAL_VIEW)

    stmt = (
        select(Campaign)
        .where(
            Campaign.organization_id == ctx.organization.id,
            Campaign.deleted_at.is_(None),
        )
        .order_by(desc(Campaign.created_at))
    )
    if business_id is not None:
        stmt = stmt.where(Campaign.business_id == business_id)
    if campaign_id is not None:
        stmt = stmt.where(Campaign.id == campaign_id)
    if query and query.search:
        stmt = stmt.where(Campaign.name.ilike(f"%{query.search.strip()}%"))

    all_campaigns = (await db.execute(stmt)).scalars().all()
    total = len(all_campaigns)
    page_params = query or ListQueryParams()
    offset = max(0, (page_params.page - 1) * page_params.page_size)
    paged = all_campaigns[offset : offset + page_params.page_size]

    camp_ids = [c.id for c in paged]
    snaps_by_camp: dict[uuid.UUID, list[CampaignMetricSnapshot]] = {}
    utms_by_camp: dict[uuid.UUID, list[CampaignUtmConfig]] = {}
    if camp_ids:
        snaps = (
            (
                await db.execute(
                    select(CampaignMetricSnapshot).where(
                        CampaignMetricSnapshot.campaign_id.in_(camp_ids),
                        CampaignMetricSnapshot.metric_date >= window.start_date,
                        CampaignMetricSnapshot.metric_date <= window.end_date,
                    )
                )
            )
            .scalars()
            .all()
        )
        for s in snaps:
            snaps_by_camp.setdefault(s.campaign_id, []).append(s)

        utms = (
            (
                await db.execute(
                    select(CampaignUtmConfig).where(CampaignUtmConfig.campaign_id.in_(camp_ids))
                )
            )
            .scalars()
            .all()
        )
        for u in utms:
            utms_by_camp.setdefault(u.campaign_id, []).append(u)

    items: list[CampaignAnalyticsItemDTO] = []
    currencies: set[str] = set()
    total_impressions = 0
    total_clicks = 0
    total_leads = 0
    total_conversions = 0
    total_spend = 0.0
    total_revenue = 0.0

    for camp in paged:
        snaps = snaps_by_camp.get(camp.id, [])
        impr = sum(int(s.impressions or 0) for s in snaps)
        reach = sum(int(s.reach or 0) for s in snaps)
        clicks = sum(int(s.clicks or 0) for s in snaps)
        eng = sum(int(s.engagements or 0) for s in snaps)
        leads = sum(int(s.leads or 0) for s in snaps)
        convs = sum(int(s.conversions or 0) for s in snaps)
        spend_cents = sum(int(s.spend_cents or 0) for s in snaps)
        rev_cents = sum(int(s.revenue_cents or 0) for s in snaps)

        ccy = camp.budget.currency if camp.budget else settings_row.default_currency
        if ccy:
            currencies.add(ccy)
        budget_amt = (
            round(float(camp.budget.planned_budget_cents or 0) / 100.0, 2)
            if camp.budget and can_view_financial
            else None
        )
        if camp.budget and spend_cents == 0 and camp.budget.actual_spend_cents > 0:
            spend_cents = int(camp.budget.actual_spend_cents)

        actual_spend = round(spend_cents / 100.0, 2) if can_view_financial else None
        revenue = round(rev_cents / 100.0, 2) if can_view_financial else None

        utilization = (
            round((actual_spend / budget_amt) * 100.0, 2)
            if (budget_amt is not None and budget_amt > 0 and actual_spend is not None)
            else None
        )
        roi = (
            round(((revenue - actual_spend) / actual_spend) * 100.0, 2)
            if (
                can_view_financial
                and revenue is not None
                and revenue > 0
                and actual_spend is not None
                and actual_spend > 0
            )
            else None
        )
        cpl = (
            round(actual_spend / leads, 2)
            if (can_view_financial and actual_spend is not None and leads > 0)
            else None
        )

        # Channel breakdown
        ch_map: dict[str, dict[str, Any]] = {}
        for s in snaps:
            b = ch_map.setdefault(
                s.provider_key,
                {
                    "provider_key": s.provider_key,
                    "impressions": 0,
                    "clicks": 0,
                    "engagements": 0,
                    "leads": 0,
                    "conversions": 0,
                    "spend": 0.0,
                },
            )
            b["impressions"] += int(s.impressions or 0)
            b["clicks"] += int(s.clicks or 0)
            b["engagements"] += int(s.engagements or 0)
            b["leads"] += int(s.leads or 0)
            b["conversions"] += int(s.conversions or 0)
            if can_view_financial:
                b["spend"] = round(b["spend"] + float(s.spend_cents or 0) / 100.0, 2)

        utm_list = [
            {
                "label": u.label,
                "utm_source": u.utm_source,
                "utm_medium": u.utm_medium,
                "utm_campaign": u.utm_campaign,
                "provider": u.click_target_provider,
            }
            for u in utms_by_camp.get(camp.id, [])
        ]

        total_impressions += impr
        total_clicks += clicks
        total_leads += leads
        total_conversions += convs
        if actual_spend is not None:
            total_spend += actual_spend
        if revenue is not None:
            total_revenue += revenue

        items.append(
            CampaignAnalyticsItemDTO(
                campaign_id=camp.id,
                name=camp.name,
                status=camp.status,
                objective=camp.objective,
                currency_code=ccy if can_view_financial else None,
                budget_amount=budget_amt,
                actual_spend=actual_spend,
                budget_utilization_pct=utilization,
                impressions=float(impr) if snaps else None,
                reach=float(reach) if snaps else None,
                clicks=float(clicks) if snaps else None,
                engagements=float(eng) if snaps else None,
                leads=float(leads) if snaps else None,
                conversions=float(convs) if snaps else None,
                revenue=revenue,
                roi_percent=roi,
                cpl=cpl,
                channel_breakdown=list(ch_map.values()),
                utm_breakdown=utm_list,
            )
        )

    mixed_ccy = len(currencies) > 1
    summary_ccy = next(iter(currencies), settings_row.default_currency) if not mixed_ccy else None

    summary_cards = [
        MetricCardDTO(
            metric_key="impressions",
            display_name="Campaign Impressions",
            category="campaigns",
            unit="count",
            value=float(total_impressions) if paged else None,
            availability_status=MetricAvailabilityStatus.AVAILABLE
            if paged
            else MetricAvailabilityStatus.NOT_SYNCHRONIZED,
        ),
        MetricCardDTO(
            metric_key="leads",
            display_name="Attributed Leads",
            category="campaigns",
            unit="count",
            value=float(total_leads) if paged else None,
            availability_status=MetricAvailabilityStatus.AVAILABLE
            if paged
            else MetricAvailabilityStatus.NOT_SYNCHRONIZED,
        ),
        MetricCardDTO(
            metric_key="conversions",
            display_name="Campaign Conversions",
            category="campaigns",
            unit="count",
            value=float(total_conversions) if paged else None,
            availability_status=MetricAvailabilityStatus.AVAILABLE
            if paged
            else MetricAvailabilityStatus.NOT_SYNCHRONIZED,
        ),
        MetricCardDTO(
            metric_key="spend",
            display_name="Actual Spend",
            category="advertising",
            unit="currency",
            value=None
            if (not can_view_financial or mixed_ccy or not paged)
            else round(total_spend, 2),
            currency_code=summary_ccy,
            availability_status=MetricAvailabilityStatus.PERMISSION_UNAVAILABLE
            if not can_view_financial
            else (
                MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER
                if mixed_ccy
                else (
                    MetricAvailabilityStatus.AVAILABLE
                    if paged
                    else MetricAvailabilityStatus.NOT_SYNCHRONIZED
                )
            ),
            status_reason="Requires analytics:financial_view permission."
            if not can_view_financial
            else ("Mixed currencies detected across campaigns." if mixed_ccy else None),
        ),
    ]

    meta = build_pagination_meta(
        total_items=total, page=page_params.page, page_size=page_params.page_size
    ).model_dump()
    return (
        CampaignAnalyticsResponse(
            preset=window.preset,
            timezone_name=window.timezone_name,
            start_date=window.start_date,
            end_date=window.end_date,
            currency_code=summary_ccy,
            mixed_currencies_detected=mixed_ccy,
            summary_cards=summary_cards,
            items=items,
            total=total,
        ),
        meta,
    )


async def get_content_performance(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str | None = None,
    business_id: uuid.UUID | None = None,
    content_type: str | None = None,
    platform_filter: str | None = None,
) -> ContentPerformanceResponse:
    """
    Analyze published and scheduled posts across formats, platforms, and hours of day,
    identifying reuse-worthy assets without ever triggering automatic republishing.
    """
    settings_row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name or settings_row.default_timezone or "UTC",
    )

    stmt = (
        select(ContentSchedule)
        .where(
            ContentSchedule.organization_id == ctx.organization.id,
            ContentSchedule.deleted_at.is_(None),
        )
        .order_by(desc(ContentSchedule.created_at))
    )
    if business_id is not None:
        stmt = stmt.where(ContentSchedule.business_id == business_id)
    if content_type:
        stmt = stmt.where(ContentSchedule.content_type == content_type)
    schedules = (await db.execute(stmt)).scalars().all()

    rollups = (
        (
            await db.execute(
                select(AnalyticsDailyRollup).where(
                    AnalyticsDailyRollup.organization_id == ctx.organization.id,
                    AnalyticsDailyRollup.rollup_date >= window.start_date,
                    AnalyticsDailyRollup.rollup_date <= window.end_date,
                )
            )
        )
        .scalars()
        .all()
    )

    # Aggregate daily impressions/engagement per platform for attribution when post metadata is sparse
    platform_totals: dict[str, dict[str, float]] = {}
    for r in rollups:
        pb = platform_totals.setdefault(r.provider_key, {})
        pb[r.metric_key] = pb.get(r.metric_key, 0.0) + float(r.metric_value or 0)

    in_window: list[ContentSchedule] = []
    for sched in schedules:
        ref_dt = sched.scheduled_at_utc or sched.created_at
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=timezone.utc)
        if window.start_utc <= ref_dt <= window.end_utc:
            in_window.append(sched)

    items: list[ContentPerformanceItemDTO] = []
    by_type: dict[str, dict[str, Any]] = {}
    by_platform: dict[str, dict[str, Any]] = {}
    by_hour: dict[int, dict[str, Any]] = {}
    consistency_by_day: dict[str, int] = {}

    for sched in in_window:
        t_platforms = sorted({normalize_provider_key(t.provider_key) for t in sched.targets})
        if platform_filter and normalize_provider_key(platform_filter) not in t_platforms:
            continue

        meta = dict(sched.metadata_json or {})
        perf_meta = (
            meta.get("analytics_metrics") if isinstance(meta.get("analytics_metrics"), dict) else {}
        )
        impr = float(perf_meta["impressions"]) if perf_meta.get("impressions") is not None else None
        eng = float(perf_meta["engagement"]) if perf_meta.get("engagement") is not None else None
        clicks = float(perf_meta["clicks"]) if perf_meta.get("clicks") is not None else None
        views = float(perf_meta["views"]) if perf_meta.get("views") is not None else None
        er = (
            round((eng / impr) * 100.0, 2)
            if (impr is not None and impr > 0 and eng is not None)
            else None
        )

        published_dt: datetime | None = None
        for t in sched.targets:
            if t.published_at and (published_dt is None or t.published_at > published_dt):
                published_dt = t.published_at
        ref_dt = published_dt or sched.scheduled_at_utc or sched.created_at
        day_str = ref_dt.date().isoformat()
        consistency_by_day[day_str] = consistency_by_day.get(day_str, 0) + 1

        reuse_flag = bool(meta.get("reuse_candidate")) or (
            er is not None and er >= 4.0 and (impr or 0) >= 100
        )

        item = ContentPerformanceItemDTO(
            post_id=sched.id,
            title=sched.title,
            content_type=sched.content_type,
            status=sched.aggregate_status,
            platforms=t_platforms,
            published_at=published_dt,
            impressions=impr,
            engagement=eng,
            engagement_rate=er,
            clicks=clicks,
            views=views,
            is_reuse_candidate=reuse_flag,
            availability_status=MetricAvailabilityStatus.AVAILABLE
            if impr is not None or eng is not None
            else MetricAvailabilityStatus.NOT_SYNCHRONIZED,
        )
        items.append(item)

        tb = by_type.setdefault(
            sched.content_type,
            {"content_type": sched.content_type, "posts": 0, "impressions": 0.0, "engagement": 0.0},
        )
        tb["posts"] += 1
        if impr is not None:
            tb["impressions"] += impr
        if eng is not None:
            tb["engagement"] += eng

        for p in t_platforms:
            pb = by_platform.setdefault(
                p,
                {
                    "provider_key": p,
                    "posts": 0,
                    "impressions": platform_totals.get(p, {}).get("impressions", 0.0),
                    "engagement": platform_totals.get(p, {}).get("engagement", 0.0),
                },
            )
            pb["posts"] += 1

        hr = ref_dt.hour
        hb = by_hour.setdefault(hr, {"hour": hr, "posts": 0, "total_engagement": 0.0})
        hb["posts"] += 1
        if eng is not None:
            hb["total_engagement"] += eng

    scored = [i for i in items if i.engagement is not None or i.impressions is not None]
    scored.sort(key=lambda x: ((x.engagement or 0.0), (x.impressions or 0.0)), reverse=True)

    return ContentPerformanceResponse(
        preset=window.preset,
        timezone_name=window.timezone_name,
        start_date=window.start_date,
        end_date=window.end_date,
        total_posts=len(items),
        published_posts=sum(
            1 for s in in_window if s.aggregate_status == PublishingLifecycleStatus.PUBLISHED.value
        ),
        scheduled_posts=sum(
            1 for s in in_window if s.aggregate_status == PublishingLifecycleStatus.SCHEDULED.value
        ),
        approved_posts=sum(1 for s in in_window if s.approval_status == "APPROVED"),
        top_performing=scored[:10],
        lowest_performing=list(reversed(scored[-10:])) if scored else [],
        reuse_candidates=[i for i in items if i.is_reuse_candidate][:15],
        by_content_type=list(by_type.values()),
        by_platform=list(by_platform.values()),
        by_publish_hour=[by_hour[h] for h in sorted(by_hour)],
        consistency_series=[
            {"date": d, "posts_count": consistency_by_day[d]} for d in sorted(consistency_by_day)
        ],
    )


async def flag_content_reuse_candidate(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    post_id: uuid.UUID,
    is_reuse_candidate: bool = True,
) -> dict[str, Any]:
    """Allow an authorized user to bookmark high-performing content as a reuse candidate without republishing."""
    sched = (
        await db.execute(
            select(ContentSchedule).where(
                ContentSchedule.id == post_id,
                ContentSchedule.organization_id == ctx.organization.id,
                ContentSchedule.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sched is None:
        raise ResourceNotFoundException("Scheduled post not found.")
    meta = dict(sched.metadata_json or {})
    meta["reuse_candidate"] = is_reuse_candidate
    sched.metadata_json = meta
    await db.flush()
    return {"post_id": str(sched.id), "is_reuse_candidate": is_reuse_candidate}


async def get_agency_multi_location_report(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str | None = None,
    client_org_id: uuid.UUID | None = None,
) -> AgencyMultiLocationResponse:
    """
    Agency client portfolio & multi-location comparison report enforcing explicit
    AgencyClientRelationship bounds and restricted_business_ids delegation rules.
    """
    settings_row = await get_or_create_analytics_settings(db, organization_id=ctx.organization.id)
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name or settings_row.default_timezone or "UTC",
    )

    can_agency_portfolio = _ctx_has_perm(ctx, Permission.ANALYTICS_AGENCY_PORTFOLIO_VIEW)
    can_view_financial = _ctx_has_perm(ctx, Permission.ANALYTICS_FINANCIAL_VIEW)

    # 1. Own organization businesses and multi-location branches
    own_businesses = (
        (
            await db.execute(
                select(Business).where(
                    Business.organization_id == ctx.organization.id,
                    Business.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    own_locations = (
        (
            await db.execute(
                select(BusinessLocation).where(
                    BusinessLocation.organization_id == ctx.organization.id,
                    BusinessLocation.deleted_at.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )

    own_rollups = (
        (
            await db.execute(
                select(AnalyticsDailyRollup).where(
                    AnalyticsDailyRollup.organization_id == ctx.organization.id,
                    AnalyticsDailyRollup.rollup_date >= window.start_date,
                    AnalyticsDailyRollup.rollup_date <= window.end_date,
                )
            )
        )
        .scalars()
        .all()
    )

    clients: list[AgencyClientPerformanceDTO] = []
    locations: list[MultiLocationComparisonDTO] = []

    for biz in own_businesses:
        b_rows = [r for r in own_rollups if r.business_id == biz.id]
        clients.append(
            AgencyClientPerformanceDTO(
                business_id=biz.id,
                business_name=biz.name,
                relationship_type="INTERNAL_BUSINESS",
                connected_platforms=sorted({r.provider_key for r in b_rows}),
                impressions=_sum_metric(b_rows, "impressions"),
                engagement=_sum_metric(b_rows, "engagement"),
                clicks=_sum_metric(b_rows, "clicks") or _sum_metric(b_rows, "website_clicks"),
                leads=_sum_metric(b_rows, "leads"),
                conversions=_sum_metric(b_rows, "conversions"),
                spend=_sum_metric(b_rows, "spend") if can_view_financial else None,
                currency_code=biz.currency if can_view_financial else None,
            )
        )

    for loc in own_locations:
        l_rows = [r for r in own_rollups if r.location_id == loc.id]
        rev_count = int(_sum_metric(l_rows, "reviews_count") or 0)
        avg_r = _avg_metric(l_rows, "average_review_rating")
        locations.append(
            MultiLocationComparisonDTO(
                location_id=loc.id,
                business_id=loc.business_id,
                location_name=loc.name,
                city=loc.city,
                impressions=_sum_metric(l_rows, "impressions"),
                website_clicks=_sum_metric(l_rows, "website_clicks"),
                calls=_sum_metric(l_rows, "calls"),
                direction_requests=_sum_metric(l_rows, "direction_requests"),
                reviews_count=rev_count,
                average_rating=avg_r,
                availability_status=MetricAvailabilityStatus.AVAILABLE
                if l_rows
                else MetricAvailabilityStatus.NOT_SYNCHRONIZED,
            )
        )

    # 2. Authorized external agency-client delegated organizations (requires permission)
    if can_agency_portfolio or client_org_id is not None:
        rel_stmt = select(AgencyClientRelationship).where(
            AgencyClientRelationship.agency_org_id == ctx.organization.id,
            AgencyClientRelationship.status == RelationshipStatus.ACTIVE.value,
        )
        if client_org_id is not None:
            rel_stmt = rel_stmt.where(AgencyClientRelationship.client_org_id == client_org_id)
        rels = (await db.execute(rel_stmt)).scalars().all()
        if client_org_id is not None and not rels and client_org_id != ctx.organization.id:
            raise PermissionDeniedException(
                "Unauthorized: active agency delegation relationship not found for client organization."
            )

        for rel in rels:
            granted = set(rel.granted_permissions or [])
            if granted and not (granted & {Permission.ANALYTICS_VIEW.value, "analytics:view", "*"}):
                continue
            restricted = {uuid.UUID(bid) for bid in (rel.restricted_business_ids or []) if bid}
            c_biz_stmt = select(Business).where(
                Business.organization_id == rel.client_org_id,
                Business.deleted_at.is_(None),
            )
            if restricted:
                c_biz_stmt = c_biz_stmt.where(Business.id.in_(restricted))
            c_businesses = (await db.execute(c_biz_stmt)).scalars().all()

            c_rollups = (
                (
                    await db.execute(
                        select(AnalyticsDailyRollup).where(
                            AnalyticsDailyRollup.organization_id == rel.client_org_id,
                            AnalyticsDailyRollup.rollup_date >= window.start_date,
                            AnalyticsDailyRollup.rollup_date <= window.end_date,
                        )
                    )
                )
                .scalars()
                .all()
            )
            if restricted:
                c_rollups = [r for r in c_rollups if r.business_id in restricted]

            for biz in c_businesses:
                b_rows = [r for r in c_rollups if r.business_id == biz.id]
                clients.append(
                    AgencyClientPerformanceDTO(
                        business_id=biz.id,
                        business_name=biz.name,
                        relationship_type="DELEGATED_AGENCY_CLIENT",
                        connected_platforms=sorted({r.provider_key for r in b_rows}),
                        impressions=_sum_metric(b_rows, "impressions"),
                        engagement=_sum_metric(b_rows, "engagement"),
                        clicks=_sum_metric(b_rows, "clicks")
                        or _sum_metric(b_rows, "website_clicks"),
                        leads=_sum_metric(b_rows, "leads"),
                        conversions=_sum_metric(b_rows, "conversions"),
                        spend=_sum_metric(b_rows, "spend") if can_view_financial else None,
                        currency_code=biz.currency if can_view_financial else None,
                    )
                )

    return AgencyMultiLocationResponse(
        preset=window.preset,
        timezone_name=window.timezone_name,
        start_date=window.start_date,
        end_date=window.end_date,
        organization_summary={
            "businesses_count": len(clients),
            "locations_count": len(locations),
            "total_impressions": round(sum(c.impressions or 0.0 for c in clients), 2),
            "total_engagement": round(sum(c.engagement or 0.0 for c in clients), 2),
        },
        clients=clients,
        locations=locations,
    )


def _sum_metric(rows: list[AnalyticsDailyRollup], mkey: str) -> float | None:
    vals = [float(r.metric_value) for r in rows if r.metric_key == mkey]
    return round(sum(vals), 2) if vals else None


def _avg_metric(rows: list[AnalyticsDailyRollup], mkey: str) -> float | None:
    matched = [r for r in rows if r.metric_key == mkey]
    if not matched:
        return None
    nums = [float(r.numerator_value) for r in matched if r.numerator_value is not None]
    dens = [float(r.denominator_value) for r in matched if r.denominator_value is not None]
    if nums and dens and sum(dens) > 0:
        return round(sum(nums) / sum(dens), 2)
    return round(sum(float(r.metric_value) for r in matched) / len(matched), 2)
