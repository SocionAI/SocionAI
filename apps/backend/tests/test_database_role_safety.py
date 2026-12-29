"""Critical runtime role safety: RLS cannot constrain privileged database roles."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from celery import signals
from celery.utils.dispatch import Signal
from sqlalchemy.pool import NullPool
from starlette.testclient import TestClient

from app.core import celery_app as worker_module
from app.core import database
from app.core.config import Settings
from app.main import app, lifespan

SAFE_FLAGS = (False,) * 6


@pytest.mark.parametrize(
    "flags",
    [
        (True, False, False, False, False, False),
        (False, True, False, False, False, False),
        (False, False, True, False, False, False),
        (False, False, False, True, False, False),
        (False, False, False, False, True, False),
        (False, False, False, False, False, True),
        (None, False, False, False, False, False),
        (0, False, False, False, False, False),
        ("false", False, False, False, False, False),
        (),
        (False, False),
        None,
    ],
)
def test_unknown_or_privileged_role_flags_are_rejected(flags: tuple | None) -> None:
    with pytest.raises(database.DatabaseRoleSafetyError):
        database.require_safe_role_flags(flags)


def test_verified_unprivileged_effective_and_login_roles_are_allowed() -> None:
    database.require_safe_role_flags(SAFE_FLAGS)


@pytest.mark.asyncio
async def test_catalog_read_failure_is_sanitized_and_fails_closed() -> None:
    connection = AsyncMock()
    connection.execute.side_effect = RuntimeError("sensitive-connection-detail")
    with pytest.raises(database.DatabaseRoleSafetyError) as caught:
        await database.assert_connection_role_safe(connection)
    assert "sensitive-connection-detail" not in str(caught.value)


def make_probe(flags: tuple | None = SAFE_FLAGS) -> tuple[MagicMock, AsyncMock]:
    connection = AsyncMock()
    result = MagicMock()
    result.fetchone.return_value = flags
    connection.execute.return_value = result
    probe = MagicMock()
    probe.connect.return_value.__aenter__ = AsyncMock(return_value=connection)
    probe.connect.return_value.__aexit__ = AsyncMock(return_value=None)
    probe.dispose = AsyncMock()
    return probe, connection


@pytest.mark.asyncio
@pytest.mark.parametrize("flags", [SAFE_FLAGS, (True, False, False, False), None])
async def test_startup_probe_is_isolated_and_always_disposed(flags: tuple | None) -> None:
    probe, connection = make_probe(flags)
    with patch.object(database, "create_async_engine", return_value=probe) as create:
        if flags == SAFE_FLAGS:
            await database.assert_application_database_role()
        else:
            with pytest.raises(database.DatabaseRoleSafetyError):
                await database.assert_application_database_role()
    assert create.call_args.kwargs["poolclass"] is NullPool
    connection.execute.assert_awaited_once()
    probe.dispose.assert_awaited_once()


def test_separate_startup_loops_never_use_the_shared_runtime_pool() -> None:
    probes = [make_probe()[0], make_probe()[0]]
    with (
        patch.object(database, "create_async_engine", side_effect=probes),
        patch.object(database, "engine") as shared,
    ):
        asyncio.run(database.assert_application_database_role())
        asyncio.run(database.assert_application_database_role())
    shared.connect.assert_not_called()
    for probe in probes:
        probe.dispose.assert_awaited_once()


@pytest.mark.parametrize("flags", [SAFE_FLAGS, (False, True, False, False), None])
def test_pool_checkout_guards_direct_worker_and_api_sessions(flags: tuple | None) -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value
    cursor.fetchone.return_value = flags
    if flags == SAFE_FLAGS:
        database.verify_connection_role_on_checkout(connection, None, None)
    else:
        with pytest.raises(database.DatabaseRoleSafetyError):
            database.verify_connection_role_on_checkout(connection, None, None)
    cursor.execute.assert_called_once_with(database.ROLE_SAFETY_QUERY)
    cursor.close.assert_called_once()
    connection.rollback.assert_called_once()


def test_unreadable_checkout_catalog_is_rejected_and_transaction_reset() -> None:
    connection = MagicMock()
    connection.cursor.return_value.execute.side_effect = RuntimeError("sensitive-detail")
    with pytest.raises(database.DatabaseRoleSafetyError) as caught:
        database.verify_connection_role_on_checkout(connection, None, None)
    assert "sensitive-detail" not in str(caught.value)
    connection.cursor.return_value.close.assert_called_once()
    connection.rollback.assert_called_once()


def test_pool_checkin_failure_invalidates_and_does_not_silently_return_connection() -> None:
    connection = MagicMock()
    record = MagicMock()
    failure = RuntimeError("sensitive-reset-detail")
    connection.cursor.return_value.execute.side_effect = failure
    with pytest.raises(database.DatabaseRoleSafetyError) as caught:
        database.receive_checkin(connection, record)
    record.invalidate.assert_called_once_with(failure)
    assert "sensitive-reset-detail" not in str(caught.value)


def test_invalidated_checkin_without_connection_is_safe() -> None:
    database.receive_checkin(None, MagicMock())


@pytest.mark.asyncio
async def test_readiness_refuses_unsafe_role_before_select_one() -> None:
    connection = AsyncMock()
    engine = MagicMock()
    engine.connect.return_value.__aenter__ = AsyncMock(return_value=connection)
    engine.connect.return_value.__aexit__ = AsyncMock(return_value=None)
    with (
        patch.object(database, "engine", engine),
        patch.object(
            database,
            "assert_connection_role_safe",
            side_effect=database.DatabaseRoleSafetyError("unsafe"),
        ),
    ):
        healthy, message = await database.check_database_health()
    assert healthy is False
    assert "tenant isolation" in message
    connection.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_api_lifespan_refuses_unsafe_role_before_serving() -> None:
    with patch(
        "app.main.assert_application_database_role",
        side_effect=database.DatabaseRoleSafetyError("unsafe"),
    ):
        with pytest.raises(database.DatabaseRoleSafetyError):
            async with lifespan(app):
                pytest.fail("Unsafe application reached serving state")


def test_actual_asgi_startup_propagates_role_rejection() -> None:
    with patch(
        "app.main.assert_application_database_role",
        side_effect=database.DatabaseRoleSafetyError("unsafe"),
    ):
        with pytest.raises(database.DatabaseRoleSafetyError), TestClient(app):
            pytest.fail("Unsafe application reached serving state")


@pytest.mark.asyncio
async def test_api_lifespan_checks_safe_role_before_yield() -> None:
    with (
        patch("app.main.assert_application_database_role", new_callable=AsyncMock) as verify,
        patch("app.main.close_redis_pool", new_callable=AsyncMock),
    ):
        async with lifespan(app):
            verify.assert_awaited_once()


def test_worker_safe_role_is_checked_without_starting_a_worker() -> None:
    with patch.object(
        worker_module, "assert_application_database_role", new_callable=AsyncMock
    ) as verify:
        worker_module.enforce_worker_database_role()
    verify.assert_awaited_once()


@pytest.mark.parametrize(
    "failure", [database.DatabaseRoleSafetyError("unsafe"), RuntimeError("unreadable")]
)
def test_worker_signal_failure_cannot_be_swallowed(failure: Exception) -> None:
    signal = Signal()
    signal.connect(worker_module.enforce_worker_database_role, weak=False)
    with patch.object(worker_module, "assert_application_database_role", side_effect=failure):
        with pytest.raises(SystemExit) as caught:
            signal.send(sender=object())
    assert caught.value.code == 78


def test_real_worker_and_beat_signals_register_the_guard() -> None:
    for signal in (signals.worker_init, signals.beat_init):
        assert worker_module.enforce_worker_database_role in signal._live_receivers(sender=None)


@pytest.mark.parametrize("environment", ["development", "testing", "sandbox"])
def test_dev_migrations_keep_explicit_legacy_fallback(environment: str) -> None:
    config = Settings(_env_file=None, ENVIRONMENT=environment, MIGRATION_DATABASE_URL=None)
    assert config.alembic_database_url == config.DATABASE_URL


@pytest.mark.parametrize("environment", ["qa", "staging", "production"])
def test_remote_migrations_require_an_explicit_migration_connection(environment: str) -> None:
    config = Settings(_env_file=None).model_copy(
        update={"ENVIRONMENT": environment, "MIGRATION_DATABASE_URL": None}
    )
    with pytest.raises(ValueError, match="MIGRATION_DATABASE_URL"):
        _ = config.alembic_database_url


def test_migration_connection_is_separate_and_excluded_from_settings_output() -> None:
    config = Settings(
        _env_file=None,
        MIGRATION_DATABASE_URL="postgresql+asyncpg://migration-role@database/service",
    )
    assert config.alembic_database_url == "postgresql+asyncpg://migration-role@database/service"
    assert config.DATABASE_URL != config.alembic_database_url
    assert "MIGRATION_DATABASE_URL" not in config.model_dump()
    assert "migration-role" not in repr(config)


@pytest.mark.parametrize(
    ("environment", "database_name"),
    [
        ("development", "platform_qa"),
        ("testing", "platform_prod"),
        ("sandbox", "platform_qa"),
        ("qa", "platform_prod"),
        ("production", "platform_dev"),
        ("production", "platform_qa"),
    ],
)
def test_migration_url_cannot_escape_environment_datastore_validation(
    environment: str, database_name: str
) -> None:
    with pytest.raises(ValueError, match="database configuration"):
        Settings(
            _env_file=None,
            ENVIRONMENT=environment,
            DEBUG=False,
            ENABLE_SANDBOX_MODE=(environment != "production"),
            JWT_SECRET_KEY="unit-test-isolated-material-" * 2,
            AES_SECRET_KEY="unit-test-isolated-aes-material",
            POSTGRES_PASSWORD="unit-test-isolated-database-material",
            REDIS_PASSWORD="unit-test-isolated-cache-material",
            S3_ACCESS_KEY="unit-test-isolated-s3-key",
            S3_SECRET_KEY="unit-test-isolated-s3-secret",
            ALLOWED_HOSTS=["api.example.test"],
            EMAIL_PROVIDER="smtp",
            SMTP_HOST="mail.example.test",
            MIGRATION_DATABASE_URL=f"postgresql+asyncpg://migration@db/{database_name}",
        )
