# Pytest Testcontainers Fixture Example (PostgreSQL 16 + pgvector)

```python
"""
Reusable test fixture providing ephemeral PostgreSQL 16 containers with pgvector
for robust integration and multi-tenant RLS testing.
"""
import pytest
from testcontainers.postgres import PostgresContainer
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("pgvector/pgvector:pg16") as postgres:
        yield postgres

@pytest.fixture(scope="function")
async def async_db_session(postgres_container):
    connection_url = postgres_container.get_connection_url().replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(connection_url, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with session_factory() as session:
        yield session
    
    await engine.dispose()
```
