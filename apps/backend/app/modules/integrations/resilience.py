"""
Rate Limiting, Exponential Backoff with Jitter, Error Classification & Circuit Breaker Resilience.
Ensures isolated per-tenant/per-account throttling so one tenant's rate limits never block others,
and prevents futile retries on permanent authorization errors.
"""

from __future__ import annotations

import enum
import random
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BasePlatformException
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.modules.integrations.models import CircuitState, ProviderRateLimitState

logger = get_logger("socionai.integrations.resilience")


class ProviderErrorCategory(str, enum.Enum):
    PERMANENT_AUTH = "PERMANENT_AUTH"
    PERMANENT_PERMISSION = "PERMANENT_PERMISSION"
    PERMANENT_BAD_REQUEST = "PERMANENT_BAD_REQUEST"
    RATE_LIMITED = "RATE_LIMITED"
    QUOTA_EXHAUSTED = "QUOTA_EXHAUSTED"
    TRANSIENT = "TRANSIENT"


def classify_provider_error(
    *,
    status_code: int | None = None,
    error_code: str | None = None,
    message: str | None = None,
) -> tuple[ProviderErrorCategory, bool]:
    """
    Classifies an upstream provider error and returns (category, should_retry).
    Permanent authorization/permission errors NEVER trigger automatic retry loops.
    """
    code_lower = (error_code or "").lower()
    msg_lower = (message or "").lower()

    if status_code == 401 or any(
        k in code_lower or k in msg_lower
        for k in ("invalid_grant", "token_revoked", "expired_token", "unauthorized", "revoked")
    ):
        return ProviderErrorCategory.PERMANENT_AUTH, False

    if status_code == 403 or any(
        k in code_lower or k in msg_lower
        for k in ("insufficient_scope", "permission_denied", "forbidden", "app_not_approved")
    ):
        return ProviderErrorCategory.PERMANENT_PERMISSION, False

    if status_code == 429 or "rate_limit" in code_lower or "too many requests" in msg_lower:
        return ProviderErrorCategory.RATE_LIMITED, True

    if "quota" in code_lower or "quota" in msg_lower:
        return ProviderErrorCategory.QUOTA_EXHAUSTED, True

    if status_code is not None and 400 <= status_code < 500:
        return ProviderErrorCategory.PERMANENT_BAD_REQUEST, False

    return ProviderErrorCategory.TRANSIENT, True


def compute_backoff_seconds(
    attempt: int,
    *,
    base_seconds: float = 2.0,
    max_seconds: float = 900.0,
    retry_after_seconds: int | None = None,
) -> int:
    """Computes jittered exponential backoff respecting upstream Retry-After headers."""
    exp_delay = min(max_seconds, base_seconds * (2 ** max(0, attempt - 1)))
    jitter = random.uniform(0.0, 1.0)
    computed = int(round(exp_delay + jitter))
    if retry_after_seconds is not None and retry_after_seconds > 0:
        return max(computed, min(int(max_seconds), retry_after_seconds))
    return computed


class IntegrationRateLimitException(BasePlatformException):
    """Raised when per-tenant/provider rate limit or open circuit blocks immediate dispatch."""

    def __init__(self, provider_key: str, retry_after_seconds: int, reason: str):
        super().__init__(
            message=f"Integration rate-limited for '{provider_key}': {reason}",
            code="PROVIDER_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={
                "provider_key": provider_key,
                "retry_after_seconds": retry_after_seconds,
            },
        )


def build_rate_limit_bucket_key(
    organization_id: uuid.UUID,
    provider_key: str,
    connection_id: uuid.UUID | None = None,
) -> str:
    """Scopes buckets strictly per tenant (and optionally connection) for isolation."""
    conn_part = str(connection_id) if connection_id else "org"
    return f"rl:{organization_id}:{provider_key}:{conn_part}"


async def check_and_consume_rate_limit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    provider_id: uuid.UUID,
    provider_key: str,
    connection_id: uuid.UUID | None = None,
    max_requests_per_window: int = 60,
    window_seconds: int = 60,
) -> ProviderRateLimitState:
    """
    Checks DB circuit breaker + Retry-After window and enforces isolated Redis sliding counter.
    Half-open probes automatically transition after cooldown expiry.
    """
    now = datetime.now(timezone.utc)
    bucket_key = build_rate_limit_bucket_key(organization_id, provider_key, connection_id)

    stmt = select(ProviderRateLimitState).where(
        ProviderRateLimitState.organization_id == organization_id,
        ProviderRateLimitState.provider_id == provider_id,
        ProviderRateLimitState.bucket_key == bucket_key,
    )
    state = (await db.execute(stmt)).scalar_one_or_none()
    if state is None:
        state = ProviderRateLimitState(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider_id=provider_id,
            connection_id=connection_id,
            bucket_key=bucket_key,
            limit_requests=max_requests_per_window,
            remaining_requests=max_requests_per_window,
            circuit_state=CircuitState.CLOSED.value,
            failure_count=0,
        )
        db.add(state)
        await db.flush()

    # 1. Circuit breaker evaluation
    if state.circuit_state == CircuitState.OPEN.value:
        cooldown_until = (
            state.circuit_opened_at + timedelta(seconds=60)
            if state.circuit_opened_at
            else now + timedelta(seconds=60)
        )
        if now < cooldown_until:
            remaining = max(1, int((cooldown_until - now).total_seconds()))
            raise IntegrationRateLimitException(
                provider_key,
                remaining,
                "Circuit breaker is OPEN due to repeated upstream failures.",
            )
        state.circuit_state = CircuitState.HALF_OPEN.value
        await db.flush()

    # 2. Retry-After backoff check
    if state.retry_after_until is not None and now < state.retry_after_until:
        remaining = max(1, int((state.retry_after_until - now).total_seconds()))
        raise IntegrationRateLimitException(
            provider_key, remaining, "Respecting provider Retry-After backoff window."
        )

    # 3. Tenant-isolated Redis window token check (gracefully degrades if Redis temporarily unreachable)
    redis_key = f"socionai:int:{bucket_key}"
    try:
        redis_client = get_redis_client()
        count = await redis_client.incr(redis_key)
        if count == 1:
            await redis_client.expire(redis_key, window_seconds)
        if count > max_requests_per_window:
            ttl = await redis_client.ttl(redis_key)
            wait_sec = ttl if ttl and ttl > 0 else window_seconds
            raise IntegrationRateLimitException(
                provider_key, wait_sec, "Tenant per-provider request rate limit exceeded."
            )
        state.remaining_requests = max(0, max_requests_per_window - count)
    except IntegrationRateLimitException:
        raise
    except Exception as exc:
        logger.debug(f"Redis rate-limit fallback (non-blocking): {type(exc).__name__}")

    await db.flush()
    return state


async def record_rate_limit_outcome(
    db: AsyncSession,
    state: ProviderRateLimitState,
    *,
    success: bool,
    remaining_requests: int | None = None,
    limit_requests: int | None = None,
    reset_at: datetime | None = None,
    retry_after_seconds: int | None = None,
    failure_threshold: int = 3,
) -> ProviderRateLimitState:
    """Updates rate-limit counters and circuit breaker transitions after an external call."""
    now = datetime.now(timezone.utc)
    if remaining_requests is not None:
        state.remaining_requests = remaining_requests
    if limit_requests is not None:
        state.limit_requests = limit_requests
    if reset_at is not None:
        state.reset_at = reset_at

    if success:
        state.failure_count = 0
        state.circuit_state = CircuitState.CLOSED.value
        state.circuit_opened_at = None
        state.retry_after_until = None
    else:
        if retry_after_seconds is not None and retry_after_seconds > 0:
            state.retry_after_until = now + timedelta(seconds=retry_after_seconds)
        state.failure_count += 1
        if (
            state.failure_count >= failure_threshold
            or state.circuit_state == CircuitState.HALF_OPEN.value
        ):
            state.circuit_state = CircuitState.OPEN.value
            state.circuit_opened_at = now

    await db.flush()
    return state
