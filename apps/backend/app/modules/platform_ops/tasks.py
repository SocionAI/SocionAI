"""Celery tasks for Platform Ops URL Phishing & Threat Analysis SOAR."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from app.core.celery_app import celery_app
from app.core.database import async_session_factory
from app.modules.platform_ops import url_threat_service


async def _run_url_threat_analysis_async(
    *,
    url: str,
    environment_key: str | None,
    organization_id: str | None,
    source_channel: str,
    engine_mode: str,
    auto_escalate: bool,
) -> dict[str, Any]:
    async with async_session_factory() as db:
        row = await url_threat_service.analyze_url_threat(
            db,
            url=url,
            environment_key=environment_key,
            organization_id=uuid.UUID(organization_id) if organization_id else None,
            source_channel=source_channel,
            engine_mode=engine_mode,
            auto_escalate=auto_escalate,
        )
        return {
            "analysis_id": str(row.id),
            "verdict": row.verdict,
            "severity": row.severity,
            "risk_score": row.risk_score,
        }


@celery_app.task(
    name="app.modules.platform_ops.tasks.run_url_threat_analysis_task",
    bind=True,
    max_retries=3,
    default_retry_delay=15,
)
def run_url_threat_analysis_task(
    self: Any,
    *,
    url: str,
    environment_key: str | None = None,
    organization_id: str | None = None,
    source_channel: str = "webhook",
    engine_mode: str = "hybrid",
    auto_escalate: bool = True,
) -> dict[str, Any]:
    """Asynchronously executes URL phishing & threat analysis and SOAR routing."""
    try:
        return asyncio.run(
            _run_url_threat_analysis_async(
                url=url,
                environment_key=environment_key,
                organization_id=organization_id,
                source_channel=source_channel,
                engine_mode=engine_mode,
                auto_escalate=auto_escalate,
            )
        )
    except Exception as exc:
        raise self.retry(exc=exc) from exc
