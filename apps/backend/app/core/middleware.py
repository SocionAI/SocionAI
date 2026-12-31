"""
FastAPI Request Correlation ID & Performance Timing Middleware.
"""

import threading
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.logging import correlation_id_ctx, get_logger
from app.core.metrics import record_http_request, record_rate_limit_exceeded

logger = get_logger("middleware")


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware that rejects requests exceeding the configured MAX_REQUEST_SIZE_BYTES
    to defend against Denial of Service (DoS) and oversized payloads.
    """

    def __init__(self, app, max_bytes: int = 10_485_760):
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                length = int(content_length)
                if length > self.max_bytes:
                    correlation_id = correlation_id_ctx.get() or "system"
                    logger.warning(
                        f"Request payload size {length} bytes exceeds limit of {self.max_bytes} bytes. Path: {request.url.path}"
                    )
                    return JSONResponse(
                        status_code=413,
                        content={
                            "success": False,
                            "error": {
                                "code": "PAYLOAD_TOO_LARGE",
                                "message": f"Request body exceeds maximum allowed size of {self.max_bytes} bytes.",
                                "details": {"max_bytes": self.max_bytes, "received_bytes": length},
                                "request_id": correlation_id,
                            },
                        },
                    )
            except ValueError:
                pass
        return await call_next(request)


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
            record_http_request(
                request.method, request.url.path, response.status_code, process_time_ms
            )

            try:
                from app.core.config import get_settings
                from app.modules.platform_ops.telemetry_collector import record_apm_sample

                settings = get_settings()
                err_cat = None
                if response.status_code >= 500:
                    err_cat = "SERVER_ERROR"
                elif response.status_code in (401, 403):
                    err_cat = "AUTH_ERROR"
                elif response.status_code == 429:
                    err_cat = "RATE_LIMIT"
                elif response.status_code >= 400:
                    err_cat = "CLIENT_ERROR"
                record_apm_sample(
                    environment_key=settings.normalized_env_tier,
                    application="backend",
                    service_key="backend-api",
                    endpoint=request.url.path,
                    http_method=request.method,
                    status_code=response.status_code,
                    duration_ms=process_time_ms,
                    error_category=err_cat,
                )
            except Exception:
                pass

            # Optional access log for non-health endpoints
            if not request.url.path.endswith("/live"):
                logger.debug(
                    f"{request.method} {request.url.path} -> {response.status_code} ({process_time_ms}ms)"
                )
            return response
        finally:
            correlation_id_ctx.reset(token)


_PUBLIC_AUTH_RATE_PATHS = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/bootstrap-admin",
        "/api/v1/auth/refresh",
        "/api/v1/auth/password-reset/request",
        "/api/v1/auth/password-reset/confirm",
    }
)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Redis-backed fixed-window rate limiter enforcing:
    - 5 req/min on public authentication endpoints
    - 120 req/min on general API endpoints (excluding health probes)

    Falls back to a bounded per-worker in-process counter when Redis is unavailable
    so rate limiting remains active during transient outages.
    """

    _MAX_FALLBACK_KEYS = 10_000
    _FALLBACK_LOG_INTERVAL_SECONDS = 30.0

    def __init__(
        self,
        app,
        *,
        auth_limit_per_minute: int = 5,
        api_limit_per_minute: int = 120,
        window_seconds: int = 60,
    ):
        super().__init__(app)
        self.auth_limit = auth_limit_per_minute
        self.api_limit = api_limit_per_minute
        self.window_seconds = window_seconds
        self._fallback_lock = threading.Lock()
        self._fallback_buckets: dict[str, tuple[int, int]] = {}
        self._last_fallback_log_monotonic = 0.0

    def _increment_fallback(self, key: str, bucket_window: int) -> int:
        now = time.monotonic()
        with self._fallback_lock:
            if now - self._last_fallback_log_monotonic >= self._FALLBACK_LOG_INTERVAL_SECONDS:
                logger.warning(
                    "Redis unavailable for rate limiting; enforcing bounded in-process fallback."
                )
                self._last_fallback_log_monotonic = now

            if len(self._fallback_buckets) >= self._MAX_FALLBACK_KEYS:
                stale_keys = [
                    k for k, (win, _) in self._fallback_buckets.items() if win < bucket_window
                ]
                for stale_key in stale_keys:
                    self._fallback_buckets.pop(stale_key, None)
                if len(self._fallback_buckets) >= self._MAX_FALLBACK_KEYS:
                    self._fallback_buckets.clear()

            existing_window, count = self._fallback_buckets.get(key, (bucket_window, 0))
            if existing_window != bucket_window:
                count = 0
            count += 1
            self._fallback_buckets[key] = (bucket_window, count)
            return count

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)
        path = request.url.path
        if not path.startswith("/api/v1/") or path.startswith("/api/v1/health"):
            return await call_next(request)

        is_auth_endpoint = path in _PUBLIC_AUTH_RATE_PATHS
        limit = self.auth_limit if is_auth_endpoint else self.api_limit
        client_ip = request.client.host if request.client else "unknown"
        bucket_scope = f"auth:{path}" if is_auth_endpoint else "api"
        bucket_window = int(time.time() // self.window_seconds)
        redis_key = f"rl:{bucket_scope}:{client_ip}:{bucket_window}"

        try:
            from app.core.redis import get_redis_client

            client = get_redis_client()
            current = await client.incr(redis_key)
            if current == 1:
                await client.expire(redis_key, self.window_seconds)
        except Exception:
            current = self._increment_fallback(redis_key, bucket_window)

        if current > limit:
            record_rate_limit_exceeded(bucket_scope)
            correlation_id = correlation_id_ctx.get() or "system"
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(self.window_seconds)},
                content={
                    "success": False,
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please retry after the rate-limit window.",
                        "details": {"limit": limit, "window_seconds": self.window_seconds},
                        "request_id": correlation_id,
                    },
                },
            )

        return await call_next(request)
