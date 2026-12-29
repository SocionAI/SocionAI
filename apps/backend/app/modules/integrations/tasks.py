"""
Celery Asynchronous Background Worker Tasks for Integration Sync & Webhook Processing.
Executes under isolated PostgreSQL RLS tenant context with primitive UUID string arguments.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import OrganizationAsyncSession, bind_organization_context
from app.core.logging import get_logger

logger = get_logger("socionai.integrations.tasks")


async def _with_tenant_async_session(
    organization_id_str: str | uuid.UUID, coro_fn
) -> dict[str, Any]:
    """
    Creates a task-scoped async engine (NullPool) safe for repeated asyncio.run() invocations
    inside Celery workers and injects PostgreSQL RLS organization context.
    """
    organization_id = uuid.UUID(str(organization_id_str))
    settings = get_settings()
    task_engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=task_engine,
        class_=OrganizationAsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    try:
        async with session_factory() as db:
            await bind_organization_context(db, organization_id)
            result = await coro_fn(db)
            await db.commit()
            return result
    finally:
        await task_engine.dispose()


@celery_app.task(
    name="app.modules.integrations.tasks.run_integration_sync_task",
    bind=True,
)
def run_integration_sync_task(
    self,
    organization_id: str,
    sync_job_id: str,
    resource_type: str = "default",
) -> dict[str, Any]:
    """Executes an incremental/manual integration sync job asynchronously on the 'sync' queue."""
    from app.modules.integrations import services

    async def _run(db: AsyncSession) -> dict[str, Any]:
        job = await services.execute_sync_job(
            db,
            organization_id=uuid.UUID(organization_id),
            sync_job_id=uuid.UUID(sync_job_id),
            resource_type=resource_type,
        )
        return {
            "sync_job_id": str(job.id),
            "status": job.status,
            "items_processed": job.items_processed,
            "sanitized_error": job.sanitized_error,
        }

    logger.info(f"Dispatching sync task sync_job_id={sync_job_id} org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.tasks.process_webhook_event_task",
    bind=True,
)
def process_webhook_event_task(
    self,
    organization_id: str,
    webhook_event_id: str,
) -> dict[str, Any]:
    """Processes a verified, deduplicated inbound webhook event asynchronously on the 'sync' queue."""
    from app.modules.integrations import services

    async def _run(db: AsyncSession) -> dict[str, Any]:
        event = await services.process_webhook_event(
            db,
            organization_id=uuid.UUID(organization_id),
            webhook_event_id=uuid.UUID(webhook_event_id),
        )
        return {
            "webhook_event_id": str(event.id),
            "processing_status": event.processing_status,
            "retry_count": event.retry_count,
        }

    logger.info(f"Processing webhook event id={webhook_event_id} org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))
