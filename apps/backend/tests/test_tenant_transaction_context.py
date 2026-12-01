"""Session lifecycle contracts; restricted PostgreSQL E2E verifies actual RLS policies."""

import sqlite3
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.pool import ConnectionPoolEntry

from app.core.database import (
    OrganizationAsyncSession,
    OrganizationSession,
    bind_organization_context,
)
from app.core.exceptions import BasePlatformException
from app.core.tenancy import get_current_tenant_context
from app.modules.integrations import tasks
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


@dataclass
class TransactionHarness:
    engine: Engine
    bindings: list[str]


@pytest.fixture
def transactions() -> Iterator[TransactionHarness]:
    """Exercise real SQLAlchemy begin/commit/rollback events without a database service."""
    engine = create_engine("sqlite://")
    bindings: list[str] = []

    @event.listens_for(engine, "connect")
    def register_settings(connection: sqlite3.Connection, record: ConnectionPoolEntry) -> None:
        current: dict[str, str | None] = {"organization_id": None}
        record.info["transaction_setting"] = current

        def set_config(name: str, organization_id: str, local: int) -> str:
            assert name == "app.current_organization_id"
            assert local == 1
            current["organization_id"] = organization_id
            bindings.append(organization_id)
            return organization_id

        def current_setting(name: str) -> str | None:
            assert name == "app.current_organization_id"
            return current["organization_id"]

        connection.create_function("set_config", 3, set_config)
        connection.create_function("current_setting", 1, current_setting)

    @event.listens_for(engine, "commit")
    @event.listens_for(engine, "rollback")
    def end_local_setting(connection: Connection) -> None:
        if not connection.invalidated:
            connection.info["transaction_setting"]["organization_id"] = None

    try:
        yield TransactionHarness(engine, bindings)
    finally:
        engine.dispose()


def async_interface(session: OrganizationSession) -> AsyncMock:
    """Bridge the async binder to a real synchronous session and its real event dispatch."""
    db = AsyncMock(spec=AsyncSession)
    db.info = session.info
    db.sync_session = session
    db.execute.side_effect = session.execute
    return db


def current_organization(session: OrganizationSession) -> str | None:
    return session.execute(
        text("SELECT current_setting('app.current_organization_id')")
    ).scalar_one()


async def test_initial_binding_applies_to_an_already_open_transaction(
    transactions: TransactionHarness,
) -> None:
    organization_id = uuid.uuid4()
    with OrganizationSession(transactions.engine) as session:
        assert current_organization(session) is None
        await bind_organization_context(async_interface(session), organization_id)
        assert current_organization(session) == str(organization_id)
        assert transactions.bindings == [str(organization_id)]


@pytest.mark.parametrize("boundary", ["commit", "rollback"])
async def test_authorized_context_is_restored_before_each_new_transaction(
    transactions: TransactionHarness, boundary: str
) -> None:
    organization_id = uuid.uuid4()
    with OrganizationSession(transactions.engine) as session:
        await bind_organization_context(async_interface(session), organization_id)
        getattr(session, boundary)()
        assert current_organization(session) == str(organization_id)
        session.commit()
        assert current_organization(session) == str(organization_id)
        assert transactions.bindings == [str(organization_id)] * 3


@pytest.mark.parametrize("cleanup", ["close", "reset", "invalidate"])
async def test_reusing_a_closed_session_requires_fresh_authorization(
    transactions: TransactionHarness, cleanup: str
) -> None:
    first_id, second_id = uuid.uuid4(), uuid.uuid4()
    with OrganizationSession(transactions.engine) as session:
        session.info["ordinary_application_state"] = "retained"
        await bind_organization_context(async_interface(session), first_id)
        getattr(session, cleanup)()
        assert session.info == {"ordinary_application_state": "retained"}
        assert current_organization(session) is None
        await bind_organization_context(async_interface(session), second_id)
        assert current_organization(session) == str(second_id)


async def test_authorized_sessions_do_not_share_context_on_the_same_engine(
    transactions: TransactionHarness,
) -> None:
    first_id, second_id = uuid.uuid4(), uuid.uuid4()
    with (
        OrganizationSession(transactions.engine) as first,
        OrganizationSession(transactions.engine) as second,
    ):
        await bind_organization_context(async_interface(first), first_id)
        first.commit()
        assert current_organization(second) is None
        await bind_organization_context(async_interface(second), second_id)
        second.commit()
        assert current_organization(first) == str(first_id)
        first.commit()
        assert current_organization(second) == str(second_id)


async def test_explicit_reauthorization_replaces_the_remembered_organization(
    transactions: TransactionHarness,
) -> None:
    first_id, second_id = uuid.uuid4(), uuid.uuid4()
    with OrganizationSession(transactions.engine) as session:
        db = async_interface(session)
        await bind_organization_context(db, first_id)
        session.commit()
        await bind_organization_context(db, second_id)
        session.commit()
        assert current_organization(session) == str(second_id)


async def test_nested_rollback_keeps_the_authorized_outer_context(
    transactions: TransactionHarness,
) -> None:
    organization_id = uuid.uuid4()
    with OrganizationSession(transactions.engine) as session:
        await bind_organization_context(async_interface(session), organization_id)
        nested = session.begin_nested()
        assert current_organization(session) == str(organization_id)
        nested.rollback()
        assert current_organization(session) == str(organization_id)
        session.commit()
        assert current_organization(session) == str(organization_id)


@pytest.mark.parametrize("already_bound", [False, True])
async def test_savepoint_cannot_change_or_introduce_an_authorized_scope(
    transactions: TransactionHarness, already_bound: bool
) -> None:
    first_id, second_id = uuid.uuid4(), uuid.uuid4()
    with OrganizationSession(transactions.engine) as session:
        db = async_interface(session)
        if already_bound:
            await bind_organization_context(db, first_id)
        nested = session.begin_nested()
        expected = str(first_id) if already_bound else None
        assert current_organization(session) == expected
        with pytest.raises(ValueError, match="inside a savepoint"):
            await bind_organization_context(db, second_id)
        assert current_organization(session) == expected
        nested.rollback()
        assert current_organization(session) == expected
        session.commit()
        assert current_organization(session) == expected


async def test_a_failed_binding_does_not_remember_an_organization() -> None:
    db = AsyncMock(spec=AsyncSession)
    db.info = {}
    db.execute.side_effect = RuntimeError("Local binding rejected")
    with pytest.raises(RuntimeError, match="Local binding rejected"):
        await bind_organization_context(db, uuid.uuid4())
    assert db.info == {}


async def test_raw_organization_header_cannot_be_remembered_as_authorized() -> None:
    db = AsyncMock(spec=AsyncSession)
    db.info = {}
    with pytest.raises(TypeError, match="validated UUID"):
        await bind_organization_context(db, str(uuid.uuid4()))  # type: ignore[arg-type]
    db.execute.assert_not_awaited()
    assert db.info == {}


async def test_denied_membership_never_binds_the_requested_organization() -> None:
    db = create_mock_db_session()
    organization = create_mock_organization(status="ACTIVE")
    db.execute.side_effect = [
        create_mock_result(scalar=organization),
        create_mock_result(scalar=None),
        create_mock_result(first=None),
    ]
    request = MagicMock(path_params={})
    with patch("app.core.tenancy.bind_organization_context", new=AsyncMock()) as bind:
        with pytest.raises(BasePlatformException) as error:
            await get_current_tenant_context(
                request=request,
                user=create_mock_user(),
                db=db,
                x_organization_id=str(organization.id),
            )
        assert error.value.code == "CROSS_TENANT_ACCESS_DENIED"
        bind.assert_not_awaited()


@pytest.mark.parametrize("fail", [False, True])
async def test_worker_session_context_is_owned_and_cleared_on_every_exit(fail: bool) -> None:
    organization_id = uuid.uuid4()
    session = OrganizationAsyncSession()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    engine = MagicMock(dispose=AsyncMock())
    factory = MagicMock(return_value=session)

    async def work(db: AsyncSession) -> dict[str, bool]:
        assert organization_id in db.info.values()
        if fail:
            raise RuntimeError("Task rejected")
        return {"processed": True}

    with (
        patch.object(tasks, "create_async_engine", return_value=engine),
        patch.object(tasks, "async_sessionmaker", return_value=factory) as make_session,
    ):
        if fail:
            with pytest.raises(RuntimeError, match="Task rejected"):
                await tasks._with_tenant_async_session(str(organization_id), work)
            session.commit.assert_not_awaited()
        else:
            assert await tasks._with_tenant_async_session(str(organization_id), work) == {
                "processed": True
            }
            session.commit.assert_awaited_once()
        assert make_session.call_args.kwargs["class_"] is OrganizationAsyncSession
    assert session.info == {}
    engine.dispose.assert_awaited_once()


async def test_worker_rejects_an_invalid_organization_before_opening_a_connection() -> None:
    with patch.object(tasks, "create_async_engine") as create:
        with pytest.raises(ValueError):
            await tasks._with_tenant_async_session("invalid", AsyncMock())
        create.assert_not_called()
