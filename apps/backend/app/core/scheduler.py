"""One active Celery scheduler per environment, with bounded Redis lease health."""

from __future__ import annotations

import json
import os
import socket
import uuid
from typing import Any

from celery.beat import PersistentScheduler, ScheduleEntry
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("scheduler")
LEASE_MILLISECONDS = 30_000
MAX_TICK_SECONDS = 5.0
_RENEW = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('pexpire', KEYS[1], ARGV[2])
end
return 0
"""
_RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""
_HEALTH = """
return {redis.call('get', KEYS[1]), redis.call('pttl', KEYS[1])}
"""


def _lease_key() -> str:
    return f"socionai:{get_settings().ENVIRONMENT}:celery-beat:leader"


def _redis_client() -> Redis:
    return Redis.from_url(
        get_settings().CELERY_BROKER_URL,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        retry_on_timeout=False,
    )


def check_scheduler_health(expected_pid: int | None = None) -> tuple[bool, str]:
    """Check a live leader lease; native checks also bind it to the owned process."""
    client = _redis_client()
    try:
        value, remaining = client.eval(_HEALTH, 1, _lease_key())
        owner = json.loads(value) if isinstance(value, str) else None
        healthy = (
            isinstance(owner, dict)
            and set(owner) == {"host", "pid", "token"}
            and isinstance(owner["host"], str)
            and bool(owner["host"])
            and isinstance(owner["pid"], int)
            and not isinstance(owner["pid"], bool)
            and owner["pid"] > 0
            and isinstance(owner["token"], str)
            and len(owner["token"]) == 32
            and all(character in "0123456789abcdef" for character in owner["token"])
            and isinstance(remaining, int)
            and not isinstance(remaining, bool)
            and 0 < remaining <= LEASE_MILLISECONDS
        )
        if expected_pid is not None:
            healthy = bool(
                healthy
                and type(expected_pid) is int
                and owner["pid"] == expected_pid
                and owner["host"] == socket.gethostname()
            )
        return (
            (True, "Scheduler leader lease responsive")
            if healthy
            else (False, "Scheduler leader lease is unavailable or belongs to another process")
        )
    except RedisError, ValueError, TypeError, KeyError:
        return False, "Scheduler leader lease could not be verified"
    finally:
        client.close()


class LeaseScheduler(PersistentScheduler):
    """Pause dispatch on lease loss; worker effects must still be idempotent."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._lease_client = _redis_client()
        self._lease_name = _lease_key()
        self._lease_owner = json.dumps(
            {"host": socket.gethostname(), "pid": os.getpid(), "token": uuid.uuid4().hex},
            sort_keys=True,
            separators=(",", ":"),
        )
        self._lease_closed = False
        self._unavailable_logged = False
        super().__init__(*args, **kwargs)

    def _refresh_lease(self) -> bool:
        if self._lease_closed:
            return False
        try:
            held = bool(
                self._lease_client.set(
                    self._lease_name, self._lease_owner, nx=True, px=LEASE_MILLISECONDS
                )
                or self._lease_client.eval(
                    _RENEW, 1, self._lease_name, self._lease_owner, LEASE_MILLISECONDS
                )
            )
            self._unavailable_logged = False
            return held
        except RedisError:
            if not self._unavailable_logged:
                logger.error("Scheduler leadership unavailable; task dispatch paused.")
                self._unavailable_logged = True
            return False

    def tick(self, *args: Any, **kwargs: Any) -> float:
        if not self._refresh_lease():
            self._heap = None
            return MAX_TICK_SECONDS
        return min(float(super().tick(*args, **kwargs)), MAX_TICK_SECONDS)

    def apply_async(
        self, entry: ScheduleEntry, producer: Any = None, advance: bool = True, **kwargs: Any
    ) -> Any:
        # Recheck immediately before publishing, including callers outside tick().
        if not self._refresh_lease():
            return None
        return super().apply_async(entry, producer=producer, advance=advance, **kwargs)

    def close(self) -> None:
        if self._lease_closed:
            return
        self._lease_closed = True
        try:
            try:
                self._lease_client.eval(_RELEASE, 1, self._lease_name, self._lease_owner)
            except RedisError:
                # An unavailable lease expires; never delete an unknown owner.
                pass
            super().close()
        finally:
            self._lease_client.close()
