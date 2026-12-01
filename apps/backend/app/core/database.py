"""
SQLAlchemy 2.0 Asynchronous Database Engine, Session Management & Pool Hooks.
"""

import uuid
from collections.abc import AsyncGenerator, Sequence
from typing import Protocol

from sqlalchemy import Connection, event, text
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, SessionTransaction
from sqlalchemy.pool import ConnectionPoolEntry, NullPool

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("database")
settings = get_settings()

_ORGANIZATION_CONTEXT_KEY = "_authorized_organization_id"
_ORGANIZATION_CONTEXT_SQL = text("SELECT set_config('app.current_organization_id', :org_id, true);")


class OrganizationSession(Session):
    """Keep an authorized organization only for this session's active lifetime."""

    def close(self) -> None:
        self.info.pop(_ORGANIZATION_CONTEXT_KEY, None)
        super().close()

    def reset(self) -> None:
        self.info.pop(_ORGANIZATION_CONTEXT_KEY, None)
        super().reset()

    def invalidate(self) -> None:
        self.info.pop(_ORGANIZATION_CONTEXT_KEY, None)
        super().invalidate()


class OrganizationAsyncSession(AsyncSession):
    """Async sessions whose reusable lifecycle also clears authorization context."""

    sync_session_class = OrganizationSession


@event.listens_for(OrganizationSession, "after_begin")
def restore_organization_transaction(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    """Restore only a previously trusted organization on each new transaction."""
    organization_id = session.info.get(_ORGANIZATION_CONTEXT_KEY)
    if isinstance(organization_id, uuid.UUID):
        connection.execute(_ORGANIZATION_CONTEXT_SQL, {"org_id": str(organization_id)})


async def bind_organization_context(db: AsyncSession, organization_id: uuid.UUID) -> None:
    """Bind after authorization or trusted organization creation, never from a raw header."""
    if not isinstance(organization_id, uuid.UUID):
        raise TypeError("Organization context requires a validated UUID.")
    sync_session = getattr(db, "sync_session", None)
    if (
        isinstance(sync_session, Session)
        and sync_session.in_nested_transaction()
        and sync_session.info.get(_ORGANIZATION_CONTEXT_KEY) != organization_id
    ):
        raise ValueError("Organization context cannot change inside a savepoint.")
    await db.execute(_ORGANIZATION_CONTEXT_SQL, {"org_id": str(organization_id)})
    db.info[_ORGANIZATION_CONTEXT_KEY] = organization_id


ROLE_SAFETY_QUERY = """
SELECT active_role.rolsuper, active_role.rolbypassrls,
       login_role.rolsuper, login_role.rolbypassrls,
       EXISTS (
           SELECT 1 FROM pg_catalog.pg_roles AS privileged
           WHERE (privileged.rolsuper OR privileged.rolbypassrls)
             AND (pg_catalog.pg_has_role(current_user, privileged.oid, 'SET')
                  OR pg_catalog.pg_has_role(current_user, privileged.oid, 'MEMBER WITH ADMIN OPTION'))
       ),
       EXISTS (
           SELECT 1 FROM pg_catalog.pg_roles AS privileged
           WHERE (privileged.rolsuper OR privileged.rolbypassrls)
             AND (pg_catalog.pg_has_role(session_user, privileged.oid, 'SET')
                  OR pg_catalog.pg_has_role(session_user, privileged.oid, 'MEMBER WITH ADMIN OPTION'))
       )
FROM pg_catalog.pg_roles AS active_role
JOIN pg_catalog.pg_roles AS login_role ON login_role.rolname = session_user
WHERE active_role.rolname = current_user
"""


class DatabaseRoleSafetyError(RuntimeError):
    """Application database access cannot establish effective tenant isolation."""


class RoleCheckCursor(Protocol):
    def execute(self, query: str) -> object: ...
    def fetchone(self) -> Sequence[object] | None: ...
    def close(self) -> None: ...


class RoleCheckConnection(Protocol):
    def cursor(self) -> RoleCheckCursor: ...
    def rollback(self) -> None: ...
    def commit(self) -> None: ...
    def close(self) -> None: ...


def require_safe_role_flags(row: Sequence[object] | None) -> None:
    """Require known, unprivileged effective and login roles in every environment."""
    if row is None or len(row) != 6 or any(flag is not False for flag in row):
        raise DatabaseRoleSafetyError(
            "Application database access requires unprivileged roles without BYPASSRLS or privileged-role membership."
        )


async def assert_connection_role_safe(connection: AsyncConnection) -> None:
    """Check catalog attributes without selecting tenant data or exposing credentials."""
    try:
        result = await connection.execute(text(ROLE_SAFETY_QUERY))
        require_safe_role_flags(result.fetchone())
    except DatabaseRoleSafetyError:
        raise
    except Exception:
        raise DatabaseRoleSafetyError("Application database role could not be verified.") from None


async def assert_application_database_role() -> None:
    """Probe on a disposable engine so startup checks cannot contaminate worker loops."""
    probe: AsyncEngine | None = None
    try:
        probe = create_async_engine(settings.DATABASE_URL, poolclass=NullPool, echo=False)
        async with probe.connect() as connection:
            await assert_connection_role_safe(connection)
    except DatabaseRoleSafetyError:
        raise
    except Exception:
        raise DatabaseRoleSafetyError("Application database role could not be verified.") from None
    finally:
        if probe is not None:
            try:
                await probe.dispose()
            except Exception:
                raise DatabaseRoleSafetyError(
                    "Database role probe cleanup could not be verified."
                ) from None


# Create singleton async engine
engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
)

# Async session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=OrganizationAsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


@event.listens_for(engine.sync_engine, "checkout")
def verify_connection_role_on_checkout(
    dbapi_connection: RoleCheckConnection, connection_record: object, connection_proxy: object
) -> None:
    """Guard shared runtime sessions, including workers that bypass API dependencies."""
    try:
        try:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute(ROLE_SAFETY_QUERY)
                row = cursor.fetchone()
            finally:
                cursor.close()
        finally:
            dbapi_connection.rollback()
        require_safe_role_flags(row)
    except DatabaseRoleSafetyError:
        raise
    except Exception:
        raise DatabaseRoleSafetyError("Application database role could not be verified.") from None


# Connection Pool Reset Hook: RESET ALL prevents dirty session variable leakage across pooled asyncpg connections
@event.listens_for(engine.sync_engine, "checkin")
def receive_checkin(
    dbapi_connection: RoleCheckConnection | None,
    connection_record: ConnectionPoolEntry | None,
) -> None:
    """Sanitizes connection on check-in to clear session variables (e.g., app.current_tenant_id)."""
    if dbapi_connection is None:
        return
    try:
        dbapi_connection.rollback()
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("RESET ALL;")
        finally:
            cursor.close()
        dbapi_connection.commit()
    except Exception as error:
        try:
            if connection_record is not None:
                connection_record.invalidate(error)
            else:
                dbapi_connection.close()
        finally:
            raise DatabaseRoleSafetyError(
                "Database session sanitization failed; connection cannot be reused."
            ) from None


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI Dependency for transactional asynchronous database sessions."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_health() -> tuple[bool, str]:
    """Verifies database connectivity via lightweight query."""
    try:
        async with engine.connect() as conn:
            await assert_connection_role_safe(conn)
            result = await conn.execute(text("SELECT 1;"))
            val = result.scalar()
            if val == 1:
                return True, "PostgreSQL 16 connection responsive"
            return False, "Unexpected database response"
    except DatabaseRoleSafetyError:
        logger.error("Database role verification failed; tenant isolation cannot be established.")
        return False, "Database role is not safe for tenant isolation"
    except Exception as e:
        logger.error(f"Database health probe failed: {e}")
        error_msg = str(e) if settings.DEBUG else "Database connection unavailable"
        return False, error_msg
