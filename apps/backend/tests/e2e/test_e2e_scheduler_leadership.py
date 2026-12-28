"""Exercise scheduler coordination only on the disposable backend harness Redis."""

from __future__ import annotations

import asyncio
import os
import re
import time
import uuid

import pytest

from app.core import scheduler
from app.core.celery_app import celery_app
from tests.e2e.conftest import EvidenceRecorder


async def test_real_redis_scheduler_exclusion_expiry_and_owned_cleanup(
    monkeypatch: pytest.MonkeyPatch, evidence: EvidenceRecorder
) -> None:
    invocation = os.environ.get("E2E_ISOLATED_INVOCATION", "")
    if not re.fullmatch(r"[0-9a-f]{32}", invocation):
        pytest.skip("Requires the fresh, isolated backend-services harness.")
    key = f"socionai:scheduler-test:{invocation}:{uuid.uuid4().hex}"
    monkeypatch.setattr(scheduler, "_lease_key", lambda: key)
    first = scheduler.LeaseScheduler(app=celery_app, lazy=True)
    second = scheduler.LeaseScheduler(app=celery_app, lazy=True)
    observer = scheduler._redis_client()
    try:
        claims = await asyncio.gather(
            asyncio.to_thread(first._refresh_lease), asyncio.to_thread(second._refresh_lease)
        )
        assert sorted(claims) == [False, True]
        leader, standby = (first, second) if claims[0] else (second, first)
        assert scheduler.check_scheduler_health(os.getpid())[0]
        assert not scheduler.check_scheduler_health(os.getpid() + 1)[0]
        # Expire only this invocation's uniquely named, currently owned test lease.
        assert observer.get(key) == leader._lease_owner
        observer.pexpire(key, 1)
        deadline = time.monotonic() + 2
        while observer.exists(key) and time.monotonic() < deadline:
            await asyncio.sleep(0.01)
        assert not scheduler.check_scheduler_health()[0]
        assert standby._refresh_lease()
        leader.close()
        assert observer.get(key) == standby._lease_owner
        assert scheduler.check_scheduler_health(os.getpid())[0]
        standby.close()
        assert not observer.exists(key)
        evidence.record_infra(
            "Redis scheduler lease",
            "PASSED",
            "Exclusive acquisition, process-bound health, expiry, handoff and owner-only cleanup verified.",
        )
    finally:
        first.close()
        second.close()
        observer.close()
