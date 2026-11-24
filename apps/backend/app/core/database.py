"""
SQLAlchemy 2.0 Asynchronous Database Engine, Session Management & Pool Hooks.
"""

from collections.abc import AsyncGenerator

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("database")
settings = get_settings()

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
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


# Connection Pool Reset Hook: RESET ALL prevents dirty session variable leakage across pooled asyncpg connections
@event.listens_for(engine.sync_engine, "checkin")
def receive_checkin(dbapi_connection, connection_record):
    """Sanitizes connection on check-in to clear session variables (e.g., app.current_tenant_id)."""
    try:
        dbapi_connection.rollback()
        cursor = dbapi_connection.cursor()
        cursor.execute("RESET ALL;")
        cursor.close()
        dbapi_connection.commit()
    except Exception:
        try:
            dbapi_connection.rollback()
        except Exception:
            pass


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
            result = await conn.execute(text("SELECT 1;"))
            val = result.scalar()
            if val == 1:
                return True, "PostgreSQL 16 connection responsive"
            return False, "Unexpected database response"
    except Exception as e:
        logger.error(f"Database health probe failed: {e}")
        error_msg = str(e) if settings.DEBUG else "Database connection unavailable"
        return False, error_msg
