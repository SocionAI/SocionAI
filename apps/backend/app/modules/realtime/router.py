"""
Server-Sent Events (SSE) API route for tenant-scoped real-time updates.

Delivers live updates for AI Studio jobs, Unified Inbox messages, approval actions,
and automation runs via Redis Pub/Sub with automatic heartbeat keep-alives.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.core.logging import get_logger
from app.core.metrics import adjust_realtime_connections
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.realtime.hub import format_sse_event, tenant_channel_name

logger = get_logger("realtime")

router = APIRouter(prefix="/realtime", tags=["Realtime"])

HEARTBEAT_INTERVAL_SECONDS = 15.0


@router.get(
    "/events",
    summary="Tenant-scoped SSE real-time event stream",
    response_class=StreamingResponse,
)
async def stream_tenant_events(
    request: Request,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> StreamingResponse:
    """Streams real-time tenant events over Server-Sent Events (text/event-stream)."""
    org_id = tenant_context.organization.id
    channel = tenant_channel_name(org_id)

    async def event_generator() -> AsyncIterator[str]:
        adjust_realtime_connections(1)
        pubsub = None
        try:
            yield format_sse_event(
                "connected",
                {
                    "organization_id": str(org_id),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "mode": "sse",
                },
                event_id=str(uuid.uuid4()),
            )
            try:
                from app.core.redis import get_redis_client

                client = get_redis_client()
                pubsub = client.pubsub()
                await pubsub.subscribe(channel)
            except Exception as exc:
                logger.warning(
                    "Redis Pub/Sub unavailable for SSE stream; using heartbeat mode: %s", exc
                )
                pubsub = None

            while True:
                if await request.is_disconnected():
                    break
                if pubsub is not None:
                    try:
                        message = await pubsub.get_message(
                            ignore_subscribe_messages=True,
                            timeout=HEARTBEAT_INTERVAL_SECONDS,
                        )
                    except Exception:
                        pubsub = None
                        message = None
                    if message and message.get("type") == "message":
                        raw = message.get("data")
                        try:
                            parsed = json.loads(raw) if isinstance(raw, (str, bytes)) else {}
                        except ValueError:
                            parsed = {"raw": str(raw)}
                        yield format_sse_event(
                            str(parsed.get("event_type") or "message"),
                            parsed,
                            event_id=str(parsed.get("event_id") or uuid.uuid4()),
                        )
                        continue
                else:
                    await asyncio.sleep(HEARTBEAT_INTERVAL_SECONDS)

                yield format_sse_event(
                    "heartbeat",
                    {"timestamp": datetime.now(timezone.utc).isoformat()},
                )
        finally:
            if pubsub is not None:
                try:
                    await pubsub.unsubscribe(channel)
                    await pubsub.close()
                except Exception:
                    pass
            adjust_realtime_connections(-1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
