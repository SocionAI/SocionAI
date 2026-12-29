"""
Celery Distributed Background Tasks for Meta (Facebook & Instagram) Integration:
- Periodic incremental comments/insights sync ('sync' queue)
- Scheduled Meta social post sweep & tenant-isolated dispatch ('publishing' queue)
- On-demand async post publishing & IG container completion ('publishing' queue)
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

logger = get_logger("socionai.integrations.meta.tasks")


async def _find_orgs_with_due_meta_posts() -> list[str]:
    """Identifies organizations having due scheduled Meta social posts under strict RLS."""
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
                from app.modules.integrations.meta.models import (
                    MetaPostWorkflowStatus,
                    MetaSocialPost,
                )

                exists = (
                    await db.execute(
                        select(MetaSocialPost.id)
                        .where(
                            MetaSocialPost.organization_id == oid,
                            MetaSocialPost.workflow_status
                            == MetaPostWorkflowStatus.SCHEDULED.value,
                            MetaSocialPost.scheduled_for.is_not(None),
                            MetaSocialPost.scheduled_for <= now,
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
    name="app.modules.integrations.meta.tasks.dispatch_org_scheduled_meta_posts_task",
    bind=True,
)
def dispatch_org_scheduled_meta_posts_task(self, organization_id: str) -> dict[str, Any]:
    """Publishes due scheduled Meta social posts for one tenant org on 'publishing' queue."""
    from app.modules.integrations.meta import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.dispatch_due_scheduled_posts(
            db, organization_id=uuid.UUID(organization_id)
        )

    logger.info(f"Dispatching scheduled Meta posts for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.meta.tasks.run_meta_scheduled_posts_sweep_task",
    bind=True,
)
def run_meta_scheduled_posts_sweep_task(self) -> dict[str, Any]:
    """Periodic Celery Beat sweep enqueueing tenant-scoped Meta publishing tasks."""
    due_orgs = asyncio.run(_find_orgs_with_due_meta_posts())
    for oid in due_orgs:
        dispatch_org_scheduled_meta_posts_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(due_orgs), "organization_ids": due_orgs}


@celery_app.task(
    name="app.modules.integrations.meta.tasks.dispatch_meta_post_task",
    bind=True,
)
def dispatch_meta_post_task(self, organization_id: str, post_id: str) -> dict[str, Any]:
    """Asynchronously executes or completes IG container publishing for a Meta social post."""
    from app.modules.integrations.meta import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        post = await service._load_post_with_targets(
            db,
            organization_id=uuid.UUID(organization_id),
            post_id=uuid.UUID(post_id),
        )
        for tgt in post.targets:
            await service._execute_post_target(
                db,
                organization_id=uuid.UUID(organization_id),
                post=post,
                target=tgt,
            )
        service._sync_parent_post_status(post)
        return {
            "post_id": str(post.id),
            "workflow_status": post.workflow_status,
        }

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.meta.tasks.run_meta_connection_sync_task",
    bind=True,
)
def run_meta_connection_sync_task(self, organization_id: str, user_id: str) -> dict[str, Any]:
    """Runs incremental Meta assets, comments, and insights sync on the 'sync' queue."""
    from app.modules.integrations.meta import service
    from app.modules.integrations.meta.schemas import (
        MetaCommentsSyncRequestDTO,
        MetaInsightsSyncRequestDTO,
    )

    async def _run(db: AsyncSession) -> dict[str, Any]:
        from app.modules.identity.models import User
        from app.modules.tenancy.models import MemberRole, Organization

        org = (
            await db.execute(
                select(Organization).where(Organization.id == uuid.UUID(organization_id))
            )
        ).scalar_one()
        user = (await db.execute(select(User).where(User.id == uuid.UUID(user_id)))).scalar_one()
        from app.core.tenancy import TenantContext

        ctx = TenantContext(
            user=user,
            organization=org,
            membership=None,
            role=MemberRole.OWNER.value,
        )
        assets = await service.discover_meta_assets_for_org(db, ctx)
        comments = await service.sync_meta_comments(db, MetaCommentsSyncRequestDTO(), ctx)
        insights = await service.sync_meta_insights(db, MetaInsightsSyncRequestDTO(), ctx)
        return {
            "pages": len(assets["facebook_pages"]),
            "instagram_accounts": len(assets["instagram_accounts"]),
            "comments_synced": len(comments),
            "insights_synced": len(insights),
        }

    return asyncio.run(_with_tenant_async_session(organization_id, _run))
