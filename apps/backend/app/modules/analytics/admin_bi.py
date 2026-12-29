"""
Platform-Level Admin BI Service for Authorized SocionAI Platform Administrators (Prompt 34).

Strict Privacy Boundary: exposes operational health, tenant adoption, subscription counts, sync
activity, report export volume, AI token usage, and storage totals WITHOUT exposing private tenant
marketing content, campaign copy, OAuth tokens, or unredacted PII.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai_engine.models import AiUsageRecord
from app.modules.analytics.date_utils import resolve_date_window
from app.modules.analytics.models import AnalyticsSyncRun, BiReportExecution
from app.modules.analytics.providers import normalize_provider_key
from app.modules.analytics.schemas import AdminPlatformBiResponse
from app.modules.billing.models import CustomerSubscription, SubscriptionStatus
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    IntegrationConnection,
    IntegrationProvider,
)
from app.modules.publishing.models import PublishingMediaAsset
from app.modules.tenancy.models import Organization, OrgStatus


async def get_admin_platform_bi(
    db: AsyncSession,
    *,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str = "UTC",
) -> AdminPlatformBiResponse:
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )

    registered_orgs = int(
        (
            await db.execute(
                select(func.count(Organization.id)).where(Organization.deleted_at.is_(None))
            )
        ).scalar_one()
        or 0
    )
    active_tenants = int(
        (
            await db.execute(
                select(func.count(Organization.id)).where(
                    Organization.deleted_at.is_(None),
                    Organization.status == OrgStatus.ACTIVE.value,
                )
            )
        ).scalar_one()
        or 0
    )

    active_subs = int(
        (
            await db.execute(
                select(func.count(CustomerSubscription.id)).where(
                    CustomerSubscription.deleted_at.is_(None),
                    CustomerSubscription.status.in_(
                        [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value]
                    ),
                )
            )
        ).scalar_one()
        or 0
    )

    conn_rows = (
        await db.execute(
            select(
                IntegrationProvider.provider_key,
                IntegrationConnection.status,
                IntegrationConnection.health_status,
            )
            .join(
                IntegrationProvider,
                IntegrationProvider.id == IntegrationConnection.provider_id,
            )
            .where(IntegrationConnection.deleted_at.is_(None))
        )
    ).all()

    by_platform: dict[str, int] = {}
    health_counts: dict[str, int] = {}
    connected_count = 0
    for raw_pkey, conn_status, h_status in conn_rows:
        norm = normalize_provider_key(raw_pkey)
        if conn_status != ConnectionLifecycleStatus.DISCONNECTED.value:
            connected_count += 1
            by_platform[norm] = by_platform.get(norm, 0) + 1
        hk = (h_status or "UNKNOWN").upper()
        health_counts[hk] = health_counts.get(hk, 0) + 1

    # Sync activity within window
    sync_rows = (
        (
            await db.execute(
                select(AnalyticsSyncRun)
                .where(
                    AnalyticsSyncRun.created_at >= window.start_utc,
                    AnalyticsSyncRun.created_at <= window.end_utc,
                )
                .order_by(desc(AnalyticsSyncRun.created_at))
            )
        )
        .scalars()
        .all()
    )
    sync_total = len(sync_rows)
    sync_succeeded = sum(1 for r in sync_rows if r.status == "SUCCEEDED")
    sync_failed = sum(1 for r in sync_rows if r.status == "FAILED")

    # Report export activity & storage
    exec_rows = (
        (
            await db.execute(
                select(BiReportExecution).where(
                    BiReportExecution.created_at >= window.start_utc,
                    BiReportExecution.created_at <= window.end_utc,
                )
            )
        )
        .scalars()
        .all()
    )
    by_format: dict[str, int] = {}
    report_bytes = 0
    for ex in exec_rows:
        fmt = ex.export_format.upper()
        by_format[fmt] = by_format.get(fmt, 0) + 1
        report_bytes += int(ex.file_size_bytes or 0)

    media_bytes = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(PublishingMediaAsset.byte_length), 0)).where(
                    PublishingMediaAsset.deleted_at.is_(None)
                )
            )
        ).scalar_one()
        or 0
    )

    # AI token usage summary
    ai_rows = (
        (
            await db.execute(
                select(AiUsageRecord).where(
                    AiUsageRecord.created_at >= window.start_utc,
                    AiUsageRecord.created_at <= window.end_utc,
                )
            )
        )
        .scalars()
        .all()
    )
    ai_total_tokens = sum(int(a.total_tokens or 0) for a in ai_rows)
    ai_calls = len(ai_rows)
    ai_sandbox_calls = sum(1 for a in ai_rows if a.is_sandbox)

    return AdminPlatformBiResponse(
        generated_at=datetime.now(timezone.utc),
        period_start=window.start_date,
        period_end=window.end_date,
        registered_organizations=registered_orgs,
        active_tenants=active_tenants,
        active_subscriptions=active_subs,
        connected_social_accounts=connected_count,
        connected_accounts_by_platform=[
            {"provider_key": k, "count": v} for k, v in sorted(by_platform.items())
        ],
        integration_health_summary=[
            {"health_status": k, "count": v} for k, v in sorted(health_counts.items())
        ],
        analytics_sync_activity={
            "total_runs": sync_total,
            "succeeded": sync_succeeded,
            "failed": sync_failed,
            "records_processed": sum(int(r.records_processed or 0) for r in sync_rows),
        },
        report_generation_activity={
            "total_exports": len(exec_rows),
            "by_format": by_format,
            "report_storage_bytes": report_bytes,
        },
        ai_usage_summary={
            "total_requests": ai_calls,
            "sandbox_requests": ai_sandbox_calls,
            "total_tokens": ai_total_tokens,
        },
        storage_consumption_bytes=report_bytes + media_bytes,
        recent_sync_runs=[
            {
                "id": str(r.id),
                "organization_id": str(r.organization_id),
                "provider_key": r.provider_key,
                "status": r.status,
                "records_processed": r.records_processed,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in sync_rows[:15]
        ],
    )
