"""
Celery Distributed Background Tasks for Google Analytics 4 (GA4) Integration:
- Hourly incremental synchronization sweep ('sync' queue, every 3600s) for connected GA4 properties,
  token refresh, freshness tracking, and quota-safe standard report capture.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.integrations.tasks import _with_tenant_async_session

logger = get_logger("socionai.integrations.google_analytics.tasks")


async def _find_orgs_with_due_ga4_sync() -> list[str]:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.google_analytics.models import GoogleAnalyticsProperty
            from app.modules.tenancy.models import Organization

            org_ids = list(
                (
                    await db.execute(
                        select(Organization.id).where(Organization.is_deleted.is_(False))
                    )
                )
                .scalars()
                .all()
            )
            now = datetime.now(timezone.utc)
            out: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                exists = (
                    await db.execute(
                        select(GoogleAnalyticsProperty.id)
                        .where(
                            GoogleAnalyticsProperty.organization_id == oid,
                            GoogleAnalyticsProperty.is_deleted.is_(False),
                            or_(
                                GoogleAnalyticsProperty.next_sync_at.is_(None),
                                GoogleAnalyticsProperty.next_sync_at <= now,
                            ),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    out.append(str(oid))
            return out
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.integrations.google_analytics.tasks.sync_org_google_analytics_properties_task",
    bind=True,
    max_retries=3,
    default_retry_delay=120,
)
def sync_org_google_analytics_properties_task(self, organization_id: str) -> dict[str, Any]:
    from app.modules.integrations.google_analytics.service import (
        sync_due_ga4_properties_for_org,
    )

    try:
        org_uuid = uuid.UUID(organization_id)
        return asyncio.run(
            _with_tenant_async_session(
                org_uuid,
                lambda db: sync_due_ga4_properties_for_org(db, organization_id=org_uuid),
            )
        )
    except Exception as exc:
        logger.warning(f"GA4 org sync failed org={organization_id}: {type(exc).__name__}")
        raise self.retry(exc=exc) from exc


@celery_app.task(
    name="app.modules.integrations.google_analytics.tasks.run_google_analytics_sync_sweep_task"
)
def run_google_analytics_sync_sweep_task() -> dict[str, Any]:
    org_ids = asyncio.run(_find_orgs_with_due_ga4_sync())
    dispatched = 0
    for oid in org_ids:
        sync_org_google_analytics_properties_task.delay(oid)
        dispatched += 1
    return {"organizations_dispatched": dispatched}
