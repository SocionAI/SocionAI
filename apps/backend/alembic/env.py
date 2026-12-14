import asyncio
import os
import sys
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Ensure app is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app.common.events  # noqa: F401
import app.modules.ai_engine.models  # noqa: F401
import app.modules.analytics.models  # noqa: F401
import app.modules.approvals.models  # noqa: F401
import app.modules.automation.models  # noqa: F401
import app.modules.billing.models  # noqa: F401
import app.modules.business.models  # noqa: F401
import app.modules.campaigns.models  # noqa: F401
import app.modules.creative_studio.models  # noqa: F401
import app.modules.identity.models  # noqa: F401
import app.modules.inbox.models  # noqa: F401
import app.modules.integrations.gbp.models  # noqa: F401
import app.modules.integrations.google_ads.models  # noqa: F401
import app.modules.integrations.google_analytics.models  # noqa: F401
import app.modules.integrations.linkedin.models  # noqa: F401
import app.modules.integrations.meta.models  # noqa: F401
import app.modules.integrations.models  # noqa: F401
import app.modules.integrations.pinterest.models  # noqa: F401
import app.modules.integrations.whatsapp.models  # noqa: F401
import app.modules.integrations.x.models  # noqa: F401
import app.modules.integrations.youtube.models  # noqa: F401
import app.modules.platform_ops.models  # noqa: F401
import app.modules.publishing.models  # noqa: F401
import app.modules.seo.models  # noqa: F401
import app.modules.tenancy.models  # noqa: F401
from app.common.models import Base
from app.core.config import get_settings

# Alembic Config object
config = context.config

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Model metadata for autogenerate support
target_metadata = Base.metadata


def get_url() -> str:
    settings = get_settings()
    return settings.alembic_database_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine and associate a connection with the context."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
