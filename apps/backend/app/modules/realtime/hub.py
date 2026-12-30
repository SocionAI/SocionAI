"""
Redis Pub/Sub publisher helper for tenant-scoped Server-Sent Events (SSE).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.logging import get_logger

logger = get_logger("realtime")


def tenant_channel_name(organization_id: uuid.UUID | str) -> str:
    return f"socionai:realtime:org:{organization_id}"


def format_sse_event(event_type: str, data: dict[str, Any], *, event_id: str | None = None) -> str:
    lines: list[str] = []
    if event_id:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event_type}")
    lines.append(f"data: {json.dumps(data, ensure_ascii=False, default=str)}")
    lines.append("")
    lines.append("")
    return "\n".join(lines)


async def publish_tenant_event(
    organization_id: uuid.UUID | str,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> bool:
    """Publish a real-time event to a tenant's Redis Pub/Sub channel (best-effort)."""
    envelope = {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "organization_id": str(organization_id),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload or {},
    }
    try:
        from app.core.redis import get_redis_client

        client = get_redis_client()
        await client.publish(
            tenant_channel_name(organization_id), json.dumps(envelope, default=str)
        )
        return True
    except Exception as exc:
        logger.debug("Realtime event publish skipped for org %s: %s", organization_id, exc)
        return False
