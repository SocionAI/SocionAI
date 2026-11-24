"""
FastAPI Request Correlation ID & Performance Timing Middleware.
"""

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import correlation_id_ctx, get_logger

logger = get_logger("middleware")


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """
    Middleware that extracts or generates a unique correlation ID per request,
    binds it to the async context, logs request duration, and injects headers.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Extract incoming X-Request-ID or generate new UUID4
        incoming_id = request.headers.get("X-Request-ID")
        correlation_id = incoming_id if incoming_id else str(uuid.uuid4())

        # Set context variable for structured logging
        token = correlation_id_ctx.set(correlation_id)
        start_time = time.perf_counter()

        try:
            response = await call_next(request)
            process_time_ms = round((time.perf_counter() - start_time) * 1000, 2)

            # Inject tracking headers
            response.headers["X-Request-ID"] = correlation_id
            response.headers["X-Response-Time-MS"] = f"{process_time_ms}ms"

            # Optional access log for non-health endpoints
            if not request.url.path.endswith("/live"):
                logger.debug(
                    f"{request.method} {request.url.path} -> {response.status_code} ({process_time_ms}ms)"
                )
            return response
        finally:
            correlation_id_ctx.reset(token)
