"""Default account seeding must never borrow the application's protected pool."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.pool import NullPool

SPEC = importlib.util.spec_from_file_location(
    "default_role_seed", Path(__file__).resolve().parents[3] / "scripts/seed_default_accounts.py"
)
assert SPEC is not None and SPEC.loader is not None
seed = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(seed)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("environment", "sandbox_mode"),
    [
        ("production", True),
        ("qa", True),
        ("staging", True),
        ("development", False),
        ("testing", False),
        ("sandbox", False),
    ],
)
async def test_unsafe_seed_environment_never_opens_a_connection(
    environment: str, sandbox_mode: bool
) -> None:
    settings = SimpleNamespace(
        ENVIRONMENT=environment,
        ENABLE_SANDBOX_MODE=sandbox_mode,
        MIGRATION_DATABASE_URL="postgresql+asyncpg://seed-role@database/dev",
    )
    with (
        patch.object(seed, "get_settings", return_value=settings),
        patch.object(seed, "create_async_engine") as create,
    ):
        with pytest.raises(RuntimeError, match="requires DEV"):
            async with seed.seed_database_session():
                pytest.fail("Unsafe seeding entered its database session")
    create.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("migration_url", [None, "", "  "])
async def test_seed_never_falls_back_to_runtime_credentials(migration_url: str | None) -> None:
    settings = SimpleNamespace(
        ENVIRONMENT="development", ENABLE_SANDBOX_MODE=True, MIGRATION_DATABASE_URL=migration_url
    )
    with (
        patch.object(seed, "get_settings", return_value=settings),
        patch.object(seed, "create_async_engine") as create,
    ):
        with pytest.raises(RuntimeError, match="MIGRATION_DATABASE_URL"):
            async with seed.seed_database_session():
                pytest.fail("Missing migration connection entered its database session")
    create.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("raises", [False, True])
async def test_seed_uses_disposable_migration_session_and_preserves_runtime_guards(
    raises: bool,
) -> None:
    settings = SimpleNamespace(
        ENVIRONMENT="development",
        ENABLE_SANDBOX_MODE=True,
        MIGRATION_DATABASE_URL="postgresql+asyncpg://seed-role@database/dev",
    )
    engine = MagicMock()
    engine.dispose = AsyncMock()
    session = AsyncMock()
    factory = MagicMock()
    factory.return_value.__aenter__ = AsyncMock(return_value=session)
    factory.return_value.__aexit__ = AsyncMock(return_value=None)
    with (
        patch.object(seed, "get_settings", return_value=settings),
        patch.object(seed, "create_async_engine", return_value=engine) as create,
        patch.object(seed, "async_sessionmaker", return_value=factory),
    ):
        if raises:
            with pytest.raises(RuntimeError, match="seed failure"):
                async with seed.seed_database_session() as actual:
                    assert actual is session
                    raise RuntimeError("seed failure")
            session.rollback.assert_awaited_once()
        else:
            async with seed.seed_database_session() as actual:
                assert actual is session
    assert create.call_args.args == (settings.MIGRATION_DATABASE_URL,)
    assert create.call_args.kwargs["poolclass"] is NullPool
    engine.dispose.assert_awaited_once()
    assert not hasattr(seed, "AsyncSessionLocal")
