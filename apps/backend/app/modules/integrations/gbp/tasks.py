"""
Celery Distributed Background Tasks for Google Business Profile (GBP):
- Periodic incremental GBP reviews & location sync ('sync' queue)
- Scheduled GBP Local Post sweep & tenant-isolated dispatch ('publishing' queue)
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.integrations.tasks import _with_tenant_async_session

logger = get_logger("socionai.integrations.gbp.tasks")


async def _find_orgs_with_due_gbp_posts() -> list[str]:
    """Identifies organizations that have due scheduled GBP posts without cross-tenant data bleed."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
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
            due_orgs: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                from app.modules.integrations.gbp.models import GBPPostStatus, GoogleBusinessPost

                exists = (
                    await db.execute(
                        select(GoogleBusinessPost.id)
                        .where(
                            GoogleBusinessPost.organization_id == oid,
                            GoogleBusinessPost.status == GBPPostStatus.SCHEDULED.value,
                            GoogleBusinessPost.scheduled_for.is_not(None),
                            GoogleBusinessPost.scheduled_for <= now,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    due_orgs.append(str(oid))
            return due_orgs
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.integrations.gbp.tasks.dispatch_org_scheduled_gbp_posts_task",
    bind=True,
)
def dispatch_org_scheduled_gbp_posts_task(self, organization_id: str) -> dict[str, Any]:
    """Publishes due scheduled GBP local posts for a single tenant organization on 'publishing' queue."""
    from app.modules.integrations.gbp import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.dispatch_due_scheduled_posts(
            db, organization_id=uuid.UUID(organization_id)
        )

    logger.info(f"Dispatching scheduled GBP posts for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.gbp.tasks.run_gbp_scheduled_posts_sweep_task",
    bind=True,
)
def run_gbp_scheduled_posts_sweep_task(self) -> dict[str, Any]:
    """Periodic Celery Beat sweep enqueueing tenant-scoped GBP post publishing tasks."""
    due_orgs = asyncio.run(_find_orgs_with_due_gbp_posts())
    for oid in due_orgs:
        dispatch_org_scheduled_gbp_posts_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(due_orgs), "organization_ids": due_orgs}


@celery_app.task(
    name="app.modules.integrations.gbp.tasks.run_gbp_connection_reviews_sync_task",
    bind=True,
)
def run_gbp_connection_reviews_sync_task(
    self, organization_id: str, connection_id: str
) -> dict[str, Any]:
    """Synchronizes GBP reviews for a connected account inside isolated tenant RLS session."""
    from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter
    from app.modules.integrations.gbp.models import GBPSyncType, GoogleBusinessLocation
    from app.modules.integrations.gbp.sync_engine import create_gbp_sync_log, upsert_gbp_review
    from app.modules.integrations.models import IntegrationConnection
    from app.modules.integrations.vault import TokenVaultService

    async def _run(db: AsyncSession) -> dict[str, Any]:
        org_uuid = uuid.UUID(organization_id)
        conn_uuid = uuid.UUID(connection_id)
        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == conn_uuid,
                    IntegrationConnection.organization_id == org_uuid,
                    IntegrationConnection.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if conn is None:
            return {"status": "connection_not_found"}

        vault = TokenVaultService()
        bundle = await vault.retrieve_credentials(
            db, organization_id=org_uuid, connection_id=conn.id
        )
        adapter = GoogleBusinessProfileAdapter()
        locs = list(
            (
                await db.execute(
                    select(GoogleBusinessLocation).where(
                        GoogleBusinessLocation.connection_id == conn.id,
                        GoogleBusinessLocation.organization_id == org_uuid,
                    )
                )
            )
            .scalars()
            .all()
        )
        total_reviews = 0
        for loc in locs:
            v4_path = loc.google_v4_location_path or loc.google_location_name
            raw_reviews = await adapter.fetch_gbp_reviews(
                access_token=bundle.access_token, v4_location_path=v4_path
            )
            for rr in raw_reviews:
                await upsert_gbp_review(
                    db, organization_id=org_uuid, gbp_location=loc, raw_review=rr
                )
            total_reviews += len(raw_reviews)

        create_gbp_sync_log(
            db,
            organization_id=org_uuid,
            connection_id=conn.id,
            sync_type=GBPSyncType.REVIEWS.value,
            status_val="SUCCEEDED",
            items_discovered=total_reviews,
            items_updated=total_reviews,
        )
        return {"status": "succeeded", "locations": len(locs), "reviews_synced": total_reviews}

    return asyncio.run(_with_tenant_async_session(organization_id, _run))
