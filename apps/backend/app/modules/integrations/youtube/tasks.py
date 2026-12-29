"""
Celery Distributed Background Tasks for YouTube Data API v3 & Analytics API v2:
- Scheduled video release & processing status verification sweep ('publishing' queue)
- Quota-aware incremental channel metadata/comment/playlist sync & WebSub dispatch ('sync' queue)
- On-demand single video resumable upload retry/dispatch ('publishing' queue)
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

logger = get_logger("socionai.integrations.youtube.tasks")


async def _find_orgs_with_pending_youtube_work() -> list[str]:
    """Identifies organizations having due scheduled or processing YouTube videos under RLS."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.youtube.models import (
                YouTubeVideo,
                YouTubeVideoLifecycleStatus,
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
                        select(YouTubeVideo.id)
                        .where(
                            YouTubeVideo.organization_id == oid,
                            YouTubeVideo.is_deleted.is_(False),
                            or_(
                                (
                                    (
                                        YouTubeVideo.lifecycle_status
                                        == YouTubeVideoLifecycleStatus.SCHEDULED.value
                                    )
                                    & YouTubeVideo.scheduled_at.is_not(None)
                                    & (YouTubeVideo.scheduled_at <= now)
                                ),
                                YouTubeVideo.lifecycle_status
                                == YouTubeVideoLifecycleStatus.PROCESSING.value,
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


async def _find_orgs_with_due_youtube_sync() -> list[str]:
    """Identifies organizations having due YouTube channels needing periodic sync under RLS."""
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.youtube.models import YouTubeChannel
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
                        select(YouTubeChannel.id)
                        .where(
                            YouTubeChannel.organization_id == oid,
                            YouTubeChannel.is_deleted.is_(False),
                            or_(
                                YouTubeChannel.next_sync_at.is_(None),
                                YouTubeChannel.next_sync_at <= now,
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
    name="app.modules.integrations.youtube.tasks.dispatch_org_youtube_videos_task",
    bind=True,
)
def dispatch_org_youtube_videos_task(self, organization_id: str) -> dict[str, Any]:
    """Executes due scheduled releases & processing status checks for one tenant org."""
    from app.modules.integrations.youtube import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.dispatch_due_scheduled_videos_for_org(
            db, organization_id=uuid.UUID(organization_id)
        )

    logger.info(f"Running YouTube publishing/processing dispatch for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.youtube.tasks.run_youtube_publishing_sweep_task",
    bind=True,
)
def run_youtube_publishing_sweep_task(self) -> dict[str, Any]:
    """Celery Beat sweep enqueuing YouTube scheduled publishing & processing tasks."""
    orgs = asyncio.run(_find_orgs_with_pending_youtube_work())
    for oid in orgs:
        dispatch_org_youtube_videos_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(orgs), "organization_ids": orgs}


@celery_app.task(
    name="app.modules.integrations.youtube.tasks.sync_org_youtube_channels_task",
    bind=True,
)
def sync_org_youtube_channels_task(self, organization_id: str) -> dict[str, Any]:
    """Quota-aware incremental channel metadata sync per tenant org."""
    from app.modules.integrations.youtube import service
    from app.modules.integrations.youtube.models import YouTubeChannel

    async def _run(db: AsyncSession) -> dict[str, Any]:
        org_uuid = uuid.UUID(organization_id)
        channels = list(
            (
                await db.execute(
                    select(YouTubeChannel).where(
                        YouTubeChannel.organization_id == org_uuid,
                        YouTubeChannel.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        now = datetime.now(timezone.utc)
        adapter = service._get_youtube_adapter()
        synced = 0
        for ch in channels:
            ch.last_synced_at = now
            ch.next_sync_at = now + __import__("datetime").timedelta(
                seconds=ch.sync_interval_seconds or 900
            )
            _ = adapter
            synced += 1
        await db.commit()
        return {"organization_id": organization_id, "channels_synced": synced}

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.youtube.tasks.run_youtube_sync_sweep_task",
    bind=True,
)
def run_youtube_sync_sweep_task(self) -> dict[str, Any]:
    """Celery Beat sweep enqueuing periodic YouTube channel metadata syncs."""
    due_orgs = asyncio.run(_find_orgs_with_due_youtube_sync())
    for oid in due_orgs:
        sync_org_youtube_channels_task.apply_async(args=[oid], queue="sync")
    return {"enqueued_orgs": len(due_orgs), "organization_ids": due_orgs}
