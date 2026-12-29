"""
Celery Distributed Background Tasks for Pinterest API v5 Integration:
- Scheduled Pin publishing sweep ('publishing' queue, every 60s)
- Polling synchronization for Boards, Pins, pin_metrics & Business Analytics ('sync' queue, every 600s)
- On-demand single Pin dispatch task ('publishing' queue)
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

logger = get_logger("socionai.integrations.pinterest.tasks")


async def _find_orgs_with_due_pinterest_pins() -> list[str]:
    """Identifies tenant organizations having due SCHEDULED Pinterest Pins under RLS."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.pinterest.models import (
                PinterestPin,
                PinterestPinLifecycleStatus,
            )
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
                        select(PinterestPin.id)
                        .where(
                            PinterestPin.organization_id == oid,
                            PinterestPin.is_deleted.is_(False),
                            PinterestPin.lifecycle_status
                            == PinterestPinLifecycleStatus.SCHEDULED.value,
                            PinterestPin.scheduled_at.is_not(None),
                            PinterestPin.scheduled_at <= now,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    active_orgs.append(str(oid))
            return active_orgs
    finally:
        await engine.dispose()


async def _find_orgs_with_due_pinterest_sync() -> list[str]:
    """Identifies tenant organizations having due Pinterest accounts for 600s polling sync."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.pinterest.models import PinterestAccount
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
                exists = (
                    await db.execute(
                        select(PinterestAccount.id)
                        .where(
                            PinterestAccount.organization_id == oid,
                            PinterestAccount.is_deleted.is_(False),
                            or_(
                                PinterestAccount.next_sync_at.is_(None),
                                PinterestAccount.next_sync_at <= now,
                            ),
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
    name="app.modules.integrations.pinterest.tasks.dispatch_org_pinterest_pins_task",
    bind=True,
)
def dispatch_org_pinterest_pins_task(self, organization_id: str) -> dict[str, Any]:
    """Dispatches due scheduled Pinterest Pins for a single tenant organization."""
    from app.modules.integrations.pinterest import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.dispatch_due_scheduled_pins_for_org(
            db, organization_id=uuid.UUID(organization_id)
        )

    logger.info(f"Running Pinterest publishing dispatch for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.pinterest.tasks.run_pinterest_publishing_sweep_task",
    bind=True,
)
def run_pinterest_publishing_sweep_task(self) -> dict[str, Any]:
    """Celery Beat sweep enqueuing scheduled Pinterest Pin dispatches on publishing queue."""
    orgs = asyncio.run(_find_orgs_with_due_pinterest_pins())
    for oid in orgs:
        dispatch_org_pinterest_pins_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(orgs), "organization_ids": orgs}


@celery_app.task(
    name="app.modules.integrations.pinterest.tasks.sync_org_pinterest_accounts_task",
    bind=True,
)
def sync_org_pinterest_accounts_task(self, organization_id: str) -> dict[str, Any]:
    """Runs checkpointed Pinterest Boards & Pins polling sync for a single tenant org."""
    from app.modules.integrations.pinterest import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.sync_due_pinterest_accounts_for_org(
            db, organization_id=uuid.UUID(organization_id)
        )

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.pinterest.tasks.run_pinterest_sync_sweep_task",
    bind=True,
)
def run_pinterest_sync_sweep_task(self) -> dict[str, Any]:
    """Celery Beat sweep enqueuing 600s Pinterest polling sync tasks on sync queue."""
    due_orgs = asyncio.run(_find_orgs_with_due_pinterest_sync())
    for oid in due_orgs:
        sync_org_pinterest_accounts_task.apply_async(args=[oid], queue="sync")
    return {"enqueued_orgs": len(due_orgs), "organization_ids": due_orgs}
