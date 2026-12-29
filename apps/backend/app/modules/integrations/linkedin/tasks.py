"""
Celery Distributed Background Tasks for LinkedIn Professional & Organization Integration:
- Incremental member/organization assets, comments, and analytics sync ('sync' queue)
- Scheduled LinkedIn post sweep & tenant-isolated dispatch ('publishing' queue)
- On-demand async post dispatch ('publishing' queue)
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

logger = get_logger("socionai.integrations.linkedin.tasks")


async def _find_orgs_with_due_linkedin_posts() -> list[str]:
    """Identifies organizations having due scheduled LinkedIn posts under strict RLS."""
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
                from app.modules.integrations.linkedin.models import (
                    LinkedInPost,
                    LinkedInPostWorkflowStatus,
                )

                exists = (
                    await db.execute(
                        select(LinkedInPost.id)
                        .where(
                            LinkedInPost.organization_id == oid,
                            LinkedInPost.workflow_status
                            == LinkedInPostWorkflowStatus.SCHEDULED.value,
                            LinkedInPost.scheduled_for.is_not(None),
                            LinkedInPost.scheduled_for <= now,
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
    name="app.modules.integrations.linkedin.tasks.dispatch_org_scheduled_linkedin_posts_task",
    bind=True,
)
def dispatch_org_scheduled_linkedin_posts_task(self, organization_id: str) -> dict[str, Any]:
    """Publishes due scheduled LinkedIn posts for one tenant org on 'publishing' queue."""
    from app.modules.integrations.linkedin import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.dispatch_due_scheduled_posts(
            db, organization_id=uuid.UUID(organization_id)
        )

    logger.info(f"Dispatching scheduled LinkedIn posts for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.linkedin.tasks.run_linkedin_scheduled_posts_sweep_task",
    bind=True,
)
def run_linkedin_scheduled_posts_sweep_task(self) -> dict[str, Any]:
    """Periodic Celery Beat sweep enqueueing tenant-scoped LinkedIn publishing tasks."""
    due_orgs = asyncio.run(_find_orgs_with_due_linkedin_posts())
    for oid in due_orgs:
        dispatch_org_scheduled_linkedin_posts_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(due_orgs), "organization_ids": due_orgs}


@celery_app.task(
    name="app.modules.integrations.linkedin.tasks.dispatch_linkedin_post_task",
    bind=True,
)
def dispatch_linkedin_post_task(self, organization_id: str, post_id: str) -> dict[str, Any]:
    """Asynchronously executes LinkedIn /rest/posts publishing on 'publishing' queue."""
    from app.modules.integrations.linkedin import service
    from app.modules.integrations.linkedin.models import LinkedInPost

    async def _run(db: AsyncSession) -> dict[str, Any]:
        post = (
            await db.execute(
                select(LinkedInPost).where(
                    LinkedInPost.id == uuid.UUID(post_id),
                    LinkedInPost.organization_id == uuid.UUID(organization_id),
                )
            )
        ).scalar_one()
        await service._execute_post_publish(
            db, organization_id=uuid.UUID(organization_id), post=post
        )
        await db.commit()
        return {"post_id": str(post.id), "workflow_status": post.workflow_status}

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.linkedin.tasks.run_linkedin_connection_sync_task",
    bind=True,
)
def run_linkedin_connection_sync_task(self, organization_id: str, user_id: str) -> dict[str, Any]:
    """Runs incremental LinkedIn orgs, comments, and analytics sync on 'sync' queue."""
    from app.modules.integrations.linkedin import service
    from app.modules.integrations.linkedin.schemas import LinkedInSyncRequestDTO

    async def _run(db: AsyncSession) -> dict[str, Any]:
        from app.core.tenancy import TenantContext
        from app.modules.identity.models import User
        from app.modules.tenancy.models import MemberRole, Organization

        org = (
            await db.execute(
                select(Organization).where(Organization.id == uuid.UUID(organization_id))
            )
        ).scalar_one()
        user = (await db.execute(select(User).where(User.id == uuid.UUID(user_id)))).scalar_one()
        ctx = TenantContext(
            user=user,
            organization=org,
            membership=None,
            role=MemberRole.OWNER.value,
        )
        return await service.run_linkedin_sync(db, LinkedInSyncRequestDTO(), ctx)

    return asyncio.run(_with_tenant_async_session(organization_id, _run))
