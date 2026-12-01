"""A standby or disconnected scheduler cannot publish another leader's tasks."""

from __future__ import annotations

import json
import os
import socket
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from redis.exceptions import ConnectionError

from app.core import scheduler


class LeaseStore:
    def __init__(self) -> None:
        self.value: str | None = None
        self.remaining = scheduler.LEASE_MILLISECONDS
        self.failed = False

    def set(self, key: str, value: str, **options: object) -> bool:
        if self.failed:
            raise ConnectionError("private-connection-value")
        assert options == {"nx": True, "px": scheduler.LEASE_MILLISECONDS}
        if self.value is not None:
            return False
        self.value = value
        return True

    def eval(self, script: str, count: int, key: str, *values: object) -> object:
        if self.failed:
            raise ConnectionError("private-connection-value")
        assert count == 1
        if script == scheduler._HEALTH:
            return [self.value, self.remaining]
        if self.value != values[0]:
            return 0
        if script == scheduler._RENEW:
            self.remaining = int(values[1])
            return 1
        assert script == scheduler._RELEASE
        self.value = None
        return 1

    def close(self) -> None:
        pass


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> LeaseStore:
    shared = LeaseStore()
    monkeypatch.setattr(scheduler, "_redis_client", lambda: shared)
    monkeypatch.setattr(scheduler, "get_settings", lambda: SimpleNamespace(ENVIRONMENT="testing"))
    monkeypatch.setattr(scheduler.PersistentScheduler, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(scheduler.PersistentScheduler, "close", lambda *args, **kwargs: None)
    return shared


def test_one_scheduler_dispatches_and_standby_does_not_tick(
    store: LeaseStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = MagicMock(return_value=300.0)
    monkeypatch.setattr(scheduler.PersistentScheduler, "tick", base)
    leader = scheduler.LeaseScheduler()
    standby = scheduler.LeaseScheduler()
    assert leader.tick() == scheduler.MAX_TICK_SECONDS
    assert standby.tick() == scheduler.MAX_TICK_SECONDS
    base.assert_called_once()
    assert store.value == leader._lease_owner


def test_publish_rechecks_ownership_and_rejects_a_lost_lease(
    store: LeaseStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = MagicMock(return_value="published")
    monkeypatch.setattr(scheduler.PersistentScheduler, "apply_async", base)
    leader = scheduler.LeaseScheduler()
    successor = scheduler.LeaseScheduler()
    assert leader._refresh_lease()
    store.value = successor._lease_owner
    assert leader.apply_async(MagicMock()) is None
    base.assert_not_called()
    assert successor.apply_async(MagicMock()) == "published"
    base.assert_called_once()


def test_redis_failure_pauses_dispatch_without_logging_connection_values(
    store: LeaseStore, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    base = MagicMock()
    monkeypatch.setattr(scheduler.PersistentScheduler, "tick", base)
    leader = scheduler.LeaseScheduler()
    store.failed = True
    assert leader.tick() == scheduler.MAX_TICK_SECONDS
    assert leader.tick() == scheduler.MAX_TICK_SECONDS
    base.assert_not_called()
    assert caplog.text.count("Scheduler leadership unavailable") == 1
    assert "private-connection-value" not in caplog.text
    assert not scheduler.check_scheduler_health()[0]


def test_close_releases_only_its_own_lease_and_never_reacquires(store: LeaseStore) -> None:
    leader = scheduler.LeaseScheduler()
    assert leader._refresh_lease()
    leader.close()
    assert store.value is None
    assert not leader._refresh_lease()
    leader.close()
    successor = scheduler.LeaseScheduler()
    assert successor._refresh_lease()
    leader.close()
    assert store.value == successor._lease_owner


def test_old_leader_cannot_delete_a_successors_lease(store: LeaseStore) -> None:
    leader = scheduler.LeaseScheduler()
    successor = scheduler.LeaseScheduler()
    assert leader._refresh_lease()
    store.value = successor._lease_owner
    leader.close()
    assert store.value == successor._lease_owner


def test_native_health_binds_the_lease_to_both_process_and_host(store: LeaseStore) -> None:
    leader = scheduler.LeaseScheduler()
    assert leader._refresh_lease()
    assert scheduler.check_scheduler_health(os.getpid())[0]
    assert not scheduler.check_scheduler_health(os.getpid() + 1)[0]
    owner = json.loads(leader._lease_owner)
    owner["host"] = socket.gethostname() + "-other"
    store.value = json.dumps(owner)
    assert not scheduler.check_scheduler_health(os.getpid())[0]


@pytest.mark.parametrize("remaining", [-2, 0, True, scheduler.LEASE_MILLISECONDS + 1])
def test_missing_expired_or_invalid_lease_is_unhealthy(store: LeaseStore, remaining: int) -> None:
    leader = scheduler.LeaseScheduler()
    assert leader._refresh_lease()
    store.remaining = remaining
    assert not scheduler.check_scheduler_health()[0]


@pytest.mark.parametrize("value", [None, "invalid", "{}", '{"pid":true}', "[]"])
def test_malformed_health_record_fails_closed(store: LeaseStore, value: str | None) -> None:
    store.value = value
    assert not scheduler.check_scheduler_health()[0]


def test_celery_selects_the_shared_lease_scheduler() -> None:
    from app.core.celery_app import celery_app

    assert celery_app.conf.beat_scheduler == "app.core.scheduler:LeaseScheduler"
    assert celery_app.conf.beat_max_loop_interval == scheduler.MAX_TICK_SECONDS
