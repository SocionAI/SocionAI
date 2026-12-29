"""
Celery Distributed Background Tasks for AI Content Generation & Asynchronous Media Jobs.
Executes under isolated PostgreSQL RLS tenant context on the dedicated 'ai_gen' queue.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.celery_app import celery_app
from app.core.logging import get_logger
from app.modules.integrations.tasks import _with_tenant_async_session

logger = get_logger("socionai.ai_engine.tasks")


@celery_app.task(
    name="app.modules.ai_engine.tasks.run_ai_generation_job_task",
    bind=True,
    max_retries=1,
    default_retry_delay=15,
)
def run_ai_generation_job_task(
    self,
    organization_id: str,
    job_id: str,
    actor_user_id: str,
    request_payload: dict[str, Any],
) -> dict[str, Any]:
    """Executes an asynchronous AI Creative Studio generation job under strict RLS tenant context."""
    from app.modules.ai_engine import service
    from app.modules.ai_engine.schemas import AiGenerateCopyRequestDTO

    async def _run(db: AsyncSession) -> dict[str, Any]:
        dto = AiGenerateCopyRequestDTO(**request_payload)
        res = await service.execute_async_generation_job(
            db,
            organization_id=uuid.UUID(organization_id),
            job_id=uuid.UUID(job_id),
            actor_user_id=uuid.UUID(actor_user_id),
            dto=dto,
        )
        return {
            "job_id": str(res["job"].id),
            "status": res["job"].status,
            "items_count": len(res["items"]),
            "total_tokens": res["total_tokens"],
        }

    logger.info(f"Running async AI generation task job_id={job_id} org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))
