"""
Idempotent Analytics Synchronization, Aggregation & Redis Cache Service (Prompt 34).
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.modules.analytics.catalog import SUPPORTED_PLATFORMS
from app.modules.analytics.models import (
    AnalyticsDailyRollup,
    AnalyticsSettings,
    AnalyticsSyncRun,
)
from app.modules.analytics.providers import (
    NormalizedRollupPoint,
    collect_provider_rollups,
    get_provider_connection_states,
    normalize_provider_key,
)

logger = get_logger("app.modules.analytics.aggregator")

CACHE_TTL_SECONDS = 120


async def invalidate_org_analytics_cache(organization_id: uuid.UUID) -> None:
    """Best-effort invalidation of cached dashboard summaries in Redis."""
    try:
        redis = await get_redis_client()
        pattern = f"analytics:cache:{organization_id}:*"
        keys = [k async for k in redis.scan_iter(match=pattern, count=100)]
        if keys:
            await redis.delete(*keys)
    except Exception:
        # Redis cache misses must never break transactional correctness
        pass


async def get_cached_payload(cache_key: str) -> dict[str, Any] | None:
    try:
        redis = await get_redis_client()
        raw = await redis.get(cache_key)
        if raw:
            return json.loads(raw)
    except Exception:
        return None
    return None


async def set_cached_payload(
    cache_key: str, payload: dict[str, Any], ttl: int = CACHE_TTL_SECONDS
) -> None:
    try:
        redis = await get_redis_client()
        await redis.set(cache_key, json.dumps(payload, default=str), ex=ttl)
    except Exception:
        pass


async def get_or_create_analytics_settings(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> AnalyticsSettings:
    row = (
        await db.execute(
            select(AnalyticsSettings).where(AnalyticsSettings.organization_id == organization_id)
        )
    ).scalar_one_or_none()
    if row is not None:
        return row

    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"
    now = datetime.now(timezone.utc)
    if dialect_name == "postgresql":
        stmt = (
            pg_insert(AnalyticsSettings)
            .values(
                id=uuid.uuid4(),
                organization_id=organization_id,
                ai_insights_enabled=True,
                default_timezone="UTC",
                default_currency="USD",
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(constraint="uq_analytics_settings_org")
        )
        await db.execute(stmt)
        await db.flush()
        row = (
            await db.execute(
                select(AnalyticsSettings).where(
                    AnalyticsSettings.organization_id == organization_id
                )
            )
        ).scalar_one()
        return row

    row = AnalyticsSettings(
        organization_id=organization_id,
        ai_insights_enabled=True,
        default_timezone="UTC",
        default_currency="USD",
    )
    db.add(row)
    await db.flush()
    return row


def _deduplicate_points(points: list[NormalizedRollupPoint]) -> list[NormalizedRollupPoint]:
    """Ensure uniqueness across (provider_key, scope_key, metric_key, rollup_date) in memory."""
    dedup: dict[tuple[str, str, str, date], NormalizedRollupPoint] = {}
    for pt in points:
        key = (pt.provider_key, pt.scope_key, pt.metric_key, pt.rollup_date)
        existing = dedup.get(key)
        if existing is None:
            dedup[key] = pt
        else:
            # Latest point wins within same unique scope (idempotent overwrite)
            dedup[key] = pt
    return list(dedup.values())


async def upsert_daily_rollups(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    points: list[NormalizedRollupPoint],
    timezone_name: str = "UTC",
) -> int:
    """
    Idempotently upsert normalized daily rollups using PostgreSQL ON CONFLICT DO UPDATE
    when on PostgreSQL, or select-merge fallback when executed on SQLite tests.
    """
    unique_points = _deduplicate_points(points)
    if not unique_points:
        return 0

    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"

    if dialect_name == "postgresql":
        now = datetime.now(timezone.utc)
        rows = [
            {
                "id": uuid.uuid4(),
                "organization_id": organization_id,
                "business_id": pt.business_id,
                "location_id": pt.location_id,
                "provider_key": pt.provider_key,
                "external_account_id": pt.external_account_id,
                "scope_key": pt.scope_key,
                "metric_key": pt.metric_key,
                "rollup_date": pt.rollup_date,
                "timezone_name": timezone_name,
                "currency_code": pt.currency_code,
                "metric_value": pt.metric_value,
                "numerator_value": pt.numerator_value,
                "denominator_value": pt.denominator_value,
                "availability_status": "ACTUAL_ZERO"
                if pt.metric_value == Decimal("0")
                else "AVAILABLE",
                "freshness_status": "FRESH",
                "source_synced_at": pt.source_synced_at or now,
                "dimensions_json": pt.dimensions_json,
                "created_at": now,
                "updated_at": now,
            }
            for pt in unique_points
        ]
        stmt = pg_insert(AnalyticsDailyRollup).values(rows)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_analytics_rollup_idempotent",
            set_={
                "business_id": stmt.excluded.business_id,
                "location_id": stmt.excluded.location_id,
                "external_account_id": stmt.excluded.external_account_id,
                "timezone_name": stmt.excluded.timezone_name,
                "currency_code": stmt.excluded.currency_code,
                "metric_value": stmt.excluded.metric_value,
                "numerator_value": stmt.excluded.numerator_value,
                "denominator_value": stmt.excluded.denominator_value,
                "availability_status": stmt.excluded.availability_status,
                "freshness_status": stmt.excluded.freshness_status,
                "source_synced_at": stmt.excluded.source_synced_at,
                "dimensions_json": stmt.excluded.dimensions_json,
                "updated_at": stmt.excluded.updated_at,
            },
        )
        await db.execute(stmt)
        await db.flush()
        return len(rows)

    # Portable SQLite fallback
    processed = 0
    for pt in unique_points:
        existing = (
            await db.execute(
                select(AnalyticsDailyRollup).where(
                    AnalyticsDailyRollup.organization_id == organization_id,
                    AnalyticsDailyRollup.provider_key == pt.provider_key,
                    AnalyticsDailyRollup.scope_key == pt.scope_key,
                    AnalyticsDailyRollup.metric_key == pt.metric_key,
                    AnalyticsDailyRollup.rollup_date == pt.rollup_date,
                )
            )
        ).scalar_one_or_none()
        avail = "ACTUAL_ZERO" if pt.metric_value == Decimal("0") else "AVAILABLE"
        if existing is None:
            db.add(
                AnalyticsDailyRollup(
                    organization_id=organization_id,
                    business_id=pt.business_id,
                    location_id=pt.location_id,
                    provider_key=pt.provider_key,
                    external_account_id=pt.external_account_id,
                    scope_key=pt.scope_key,
                    metric_key=pt.metric_key,
                    rollup_date=pt.rollup_date,
                    timezone_name=timezone_name,
                    currency_code=pt.currency_code,
                    metric_value=pt.metric_value,
                    numerator_value=pt.numerator_value,
                    denominator_value=pt.denominator_value,
                    availability_status=avail,
                    freshness_status="FRESH",
                    source_synced_at=pt.source_synced_at or datetime.now(timezone.utc),
                    dimensions_json=pt.dimensions_json,
                )
            )
        else:
            existing.business_id = pt.business_id
            existing.location_id = pt.location_id
            existing.timezone_name = timezone_name
            existing.currency_code = pt.currency_code
            existing.metric_value = pt.metric_value
            existing.numerator_value = pt.numerator_value
            existing.denominator_value = pt.denominator_value
            existing.availability_status = avail
            existing.source_synced_at = pt.source_synced_at or datetime.now(timezone.utc)
            existing.dimensions_json = pt.dimensions_json
        processed += 1
    await db.flush()
    return processed


async def run_analytics_sync(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    start_date: date,
    end_date: date,
    timezone_name: str = "UTC",
    provider_key: str | None = None,
) -> list[AnalyticsSyncRun]:
    """
    Execute incremental synchronization across connected providers, persist idempotent daily
    rollups, record AnalyticsSyncRun audit rows, and invalidate cached dashboard reads.
    """
    target = normalize_provider_key(provider_key) if provider_key else None
    states = await get_provider_connection_states(db, organization_id=organization_id)
    points, provider_errors = await collect_provider_rollups(
        db,
        organization_id=organization_id,
        start_date=start_date,
        end_date=end_date,
        provider_filter=target,
    )

    by_provider_count: dict[str, int] = {}
    for pt in points:
        by_provider_count[pt.provider_key] = by_provider_count.get(pt.provider_key, 0) + 1

    await upsert_daily_rollups(
        db,
        organization_id=organization_id,
        points=points,
        timezone_name=timezone_name,
    )

    started = datetime.now(timezone.utc)
    platforms_to_log = [target] if target else list(SUPPORTED_PLATFORMS)
    sync_runs: list[AnalyticsSyncRun] = []

    for pkey in platforms_to_log:
        if pkey not in states:
            continue
        st = states[pkey]
        if (
            st.connection_count == 0
            and by_provider_count.get(pkey, 0) == 0
            and pkey not in provider_errors
        ):
            continue
        err_msg = provider_errors.get(pkey)
        status_val = "FAILED" if err_msg else "SUCCEEDED"
        run = AnalyticsSyncRun(
            organization_id=organization_id,
            provider_key=pkey,
            connection_id=st.connection_ids[0] if st.connection_ids else None,
            status=status_val,
            period_start=start_date,
            period_end=end_date,
            records_processed=by_provider_count.get(pkey, 0),
            freshness_lag_seconds=0 if status_val == "SUCCEEDED" else st.freshness_lag_seconds,
            sanitized_error=err_msg,
            started_at=started,
            completed_at=datetime.now(timezone.utc),
        )
        db.add(run)
        sync_runs.append(run)

    await db.flush()
    await invalidate_org_analytics_cache(organization_id)
    return sync_runs
