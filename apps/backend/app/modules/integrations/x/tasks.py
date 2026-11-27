"""
Celery Distributed Background Tasks for X (Twitter) API v2 Integration:
- Scheduled X Post & Thread Sweep & Tenant-Isolated Dispatch ('publishing' queue, 60s)
- Adaptive 30-Min X Account/Mentions/Analytics Sync Sweep ('sync' queue, 300s sweep respecting 1800s per-account floor)
- On-demand async post/thread dispatch ('publishing' queue)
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

logger = get_logger("damco.integrations.x.tasks")


async def _find_orgs_with_due_x_posts() -> list[str]:
    """Identifies organizations with due SCHEDULED X posts under strict PostgreSQL RLS."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.x.models import XPost, XPostWorkflowStatus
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
                        select(XPost.id)
                        .where(
                            XPost.organization_id == oid,
                            XPost.status == XPostWorkflowStatus.SCHEDULED.value,
                            XPost.is_deleted.is_(False),
                            XPost.scheduled_at.is_not(None),
                            XPost.scheduled_at <= now,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    due_orgs.append(str(oid))
            return due_orgs
    finally:
        await engine.dispose()


async def _find_orgs_with_due_x_sync() -> list[str]:
    """Identifies organizations having X accounts whose adaptive next_sync_at <= now."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.x.models import XAccount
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
                        select(XAccount.id)
                        .where(
                            XAccount.organization_id == oid,
                            XAccount.next_sync_at.is_(None) | (XAccount.next_sync_at <= now),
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
    name="app.modules.integrations.x.tasks.dispatch_org_scheduled_x_posts_task",
    bind=True,
)
def dispatch_org_scheduled_x_posts_task(self, organization_id: str) -> dict[str, Any]:
    """Dispatches all due scheduled X posts & threads for a single isolated tenant."""
    from app.modules.integrations.x import service

    async def _run() -> dict[str, Any]:
        async def _fn(db: AsyncSession) -> int:
            return await service.run_due_x_scheduled_posts(db)

        count = await _with_tenant_async_session(uuid.UUID(organization_id), _fn)
        return {"organization_id": organization_id, "dispatched": count}

    return asyncio.run(_run())


@celery_app.task(
    name="app.modules.integrations.x.tasks.run_x_scheduled_posts_sweep_task",
    bind=True,
)
def run_x_scheduled_posts_sweep_task(self) -> dict[str, Any]:
    """Periodic beat task identifying tenants with due scheduled X posts/threads."""
    org_ids = asyncio.run(_find_orgs_with_due_x_posts())
    for oid in org_ids:
        dispatch_org_scheduled_x_posts_task.delay(oid)
    return {"status": "swept", "queued_orgs": len(org_ids)}


@celery_app.task(
    name="app.modules.integrations.x.tasks.run_x_adaptive_sync_org_task",
    bind=True,
)
def run_x_adaptive_sync_org_task(self, organization_id: str) -> dict[str, Any]:
    """Runs adaptive polling sync for due X accounts within a single tenant."""
    from app.modules.integrations.x import service

    async def _run() -> dict[str, Any]:
        async def _fn(db: AsyncSession) -> int:
            return await service.run_adaptive_x_sync_sweep(db)

        count = await _with_tenant_async_session(uuid.UUID(organization_id), _fn)
        return {"organization_id": organization_id, "synced_accounts": count}

    return asyncio.run(_run())


@celery_app.task(
    name="app.modules.integrations.x.tasks.run_x_adaptive_sync_sweep_task",
    bind=True,
)
def run_x_adaptive_sync_sweep_task(self) -> dict[str, Any]:
    """Periodic sweep queueing tenants whose X accounts reached next_sync_at (1800s default)."""
    org_ids = asyncio.run(_find_orgs_with_due_x_sync())
    for oid in org_ids:
        run_x_adaptive_sync_org_task.delay(oid)
    return {"status": "swept", "queued_orgs": len(org_ids)}
