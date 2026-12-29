"""
Celery Distributed Background Workers for the Content Calendar & Publishing Scheduler (Prompt 28):
- 60-second Beat sweep identifying due SCHEDULED targets, backoff retries & async UPLOADING checks
- Per-org tenant-isolated execution on the dedicated 'publishing' Celery queue
- Stale worker crash recovery sweep for targets stuck in PROCESSING/PUBLISHING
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
from app.modules.publishing.state_machine import (
    FAILED,
    PROCESSING,
    PUBLISHING,
    QUEUED,
    SCHEDULED,
    UPLOADING,
)

logger = get_logger("socionai.publishing.tasks")


async def _find_orgs_with_due_publishing_work() -> list[str]:
    """Identifies active organizations with due publishing targets under strict PostgreSQL RLS."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.publishing.models import PublishingTarget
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
            active_orgs: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                exists = (
                    await db.execute(
                        select(PublishingTarget.id)
                        .where(
                            PublishingTarget.organization_id == oid,
                            PublishingTarget.is_deleted.is_(False),
                            or_(
                                (
                                    (PublishingTarget.status == SCHEDULED)
                                    & PublishingTarget.scheduled_at_utc.is_not(None)
                                    & (PublishingTarget.scheduled_at_utc <= now)
                                ),
                                PublishingTarget.status == QUEUED,
                                (
                                    (PublishingTarget.status == FAILED)
                                    & PublishingTarget.next_retry_at.is_not(None)
                                    & (PublishingTarget.next_retry_at <= now)
                                    & (
                                        PublishingTarget.attempt_count
                                        < PublishingTarget.max_attempts
                                    )
                                ),
                                (
                                    (PublishingTarget.status == UPLOADING)
                                    & PublishingTarget.next_retry_at.is_not(None)
                                    & (PublishingTarget.next_retry_at <= now)
                                ),
                                PublishingTarget.status.in_([PROCESSING, PUBLISHING]),
                            ),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    active_orgs.append(str(oid))
            return active_orgs
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.publishing.tasks.dispatch_org_publishing_targets_task",
    bind=True,
)
def dispatch_org_publishing_targets_task(self, organization_id: str) -> dict[str, Any]:
    """Executes due scheduled targets & stale recovery for a single tenant org under RLS."""
    from app.modules.publishing import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        org_uuid = uuid.UUID(organization_id)
        recovery = await service.recover_stale_targets_for_org(
            db, organization_id=org_uuid, stale_minutes=15
        )
        dispatch = await service.dispatch_due_targets_for_org(db, organization_id=org_uuid)
        return {"recovery": recovery, "dispatch": dispatch}

    logger.info(f"Running publishing scheduler dispatch for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.publishing.tasks.execute_publishing_target_task",
    bind=True,
)
def execute_publishing_target_task(self, organization_id: str, target_id: str) -> dict[str, Any]:
    """On-demand execution task for a specific PublishingTarget under Redis lock + RLS."""
    from app.modules.publishing import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        status_out = await service._execute_target_internal(
            db,
            organization_id=uuid.UUID(organization_id),
            target_id=uuid.UUID(target_id),
            execution_mode="CELERY_TARGET",
            celery_task_id=str(getattr(self.request, "id", "") or ""),
        )
        return {"target_id": target_id, "status": status_out}

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.publishing.tasks.run_publishing_scheduler_sweep_task",
    bind=True,
)
def run_publishing_scheduler_sweep_task(self) -> dict[str, Any]:
    """Celery Beat sweep enqueuing due tenant publishing dispatches on the 'publishing' queue."""
    orgs = asyncio.run(_find_orgs_with_due_publishing_work())
    for oid in orgs:
        dispatch_org_publishing_targets_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(orgs), "organization_ids": orgs}
