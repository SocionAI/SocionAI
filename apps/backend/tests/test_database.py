"""
Tests for SQLAlchemy Models, Mixins, Declarative Base, and Session Lifecycle.
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.common.models import SoftDeleteMixin, SystemHealthAudit
from app.core.database import (
    DatabaseRoleSafetyError,
    check_database_health,
    get_db_session,
    receive_checkin,
)


def test_system_health_audit_model():
    """Verifies model table name and column initialization."""
    audit = SystemHealthAudit(
        id=uuid.uuid4(),
        component="postgres",
        status="operational",
    )
    assert audit.component == "postgres"
    assert audit.status == "operational"
    assert isinstance(audit.id, uuid.UUID)


def test_soft_delete_mixin():
    """Verifies soft-delete helper method."""

    class DummyEntity(SoftDeleteMixin):
        pass

    entity = DummyEntity()
    entity.is_deleted = False
    entity.deleted_at = None

    entity.mark_deleted()
    assert entity.is_deleted is True
    assert entity.deleted_at is not None


@pytest.mark.asyncio
async def test_check_database_health_success():
    """Verifies check_database_health returns True when SELECT 1 returns 1."""
    mock_conn = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar.return_value = 1
    mock_result.fetchone.return_value = (False,) * 6
    mock_conn.execute.return_value = mock_result

    mock_connect_cm = AsyncMock()
    mock_connect_cm.__aenter__.return_value = mock_conn
    mock_connect_cm.__aexit__.return_value = None

    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_connect_cm

    with patch("app.core.database.engine", mock_engine):
        healthy, message = await check_database_health()
        assert healthy is True
        assert "responsive" in message


@pytest.mark.asyncio
async def test_check_database_health_unexpected_value():
    """Verifies check_database_health returns False when SELECT 1 returns non-1."""
    mock_conn = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar.return_value = 0
    mock_result.fetchone.return_value = (False,) * 6
    mock_conn.execute.return_value = mock_result

    mock_connect_cm = AsyncMock()
    mock_connect_cm.__aenter__.return_value = mock_conn
    mock_connect_cm.__aexit__.return_value = None

    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_connect_cm

    with patch("app.core.database.engine", mock_engine):
        healthy, message = await check_database_health()
        assert healthy is False
        assert "Unexpected database response" in message


@pytest.mark.asyncio
async def test_check_database_health_failure_debug():
    """Verifies check_database_health exposes error detail in DEBUG mode."""
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = Exception("Database down")

    with patch("app.core.database.engine", mock_engine):
        with patch("app.core.database.settings.DEBUG", True):
            healthy, message = await check_database_health()
            assert healthy is False
            assert "Database down" in message


@pytest.mark.asyncio
async def test_check_database_health_failure_production_sanitized():
    """Verifies check_database_health sanitizes error in non-DEBUG production mode."""
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = Exception("psql://user:pass@192.168.1.1:5432 failed")

    with patch("app.core.database.engine", mock_engine):
        with patch("app.core.database.settings.DEBUG", False):
            healthy, message = await check_database_health()
            assert healthy is False
            assert message == "Database connection unavailable"
            assert "pass" not in message
            assert "192.168.1.1" not in message


@pytest.mark.asyncio
async def test_get_db_session_lifecycle_commit():
    """Verifies session commits and closes on clean exit."""
    mock_session = AsyncMock()
    mock_session_factory = MagicMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_session
    mock_cm.__aexit__.return_value = None
    mock_session_factory.return_value = mock_cm

    with patch("app.core.database.AsyncSessionLocal", mock_session_factory):
        session_gen = get_db_session()
        session = await session_gen.__anext__()
        assert session == mock_session

        # Simulate completion
        with pytest.raises(StopAsyncIteration):
            await session_gen.__anext__()

        mock_session.commit.assert_awaited_once()
        mock_session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_db_session_lifecycle_rollback():
    """Verifies session rolls back and closes on exception."""
    mock_session = AsyncMock()
    mock_session_factory = MagicMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_session
    mock_cm.__aexit__.return_value = None
    mock_session_factory.return_value = mock_cm

    with patch("app.core.database.AsyncSessionLocal", mock_session_factory):
        session_gen = get_db_session()
        session = await session_gen.__anext__()
        assert session == mock_session

        # Throw exception into generator
        with pytest.raises(RuntimeError, match="Transaction failed"):
            await session_gen.athrow(RuntimeError("Transaction failed"))

        mock_session.rollback.assert_awaited_once()
        mock_session.close.assert_awaited_once()


def test_receive_checkin_resets_session_safely():
    """Verifies pool check-in runs RESET ALL inside a clean commit and rolls back on errors."""
    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value = cursor

    receive_checkin(conn, None)
    conn.rollback.assert_called_once()
    cursor.execute.assert_called_once_with("RESET ALL;")
    cursor.close.assert_called_once()
    conn.commit.assert_called_once()

    # Failed sanitization must close the connection and refuse reuse.
    bad_conn = MagicMock()
    bad_cursor = MagicMock()
    bad_cursor.execute.side_effect = RuntimeError("db error")
    bad_conn.cursor.return_value = bad_cursor

    with pytest.raises(DatabaseRoleSafetyError, match="cannot be reused"):
        receive_checkin(bad_conn, None)
    bad_conn.close.assert_called_once()
