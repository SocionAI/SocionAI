"""Verify reversible, data-preserving SQL for the Prompt 33 status default."""

import importlib.util
from io import StringIO
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_deployment_default_migration_emits_only_reversible_default_changes() -> None:
    path = (
        Path(__file__).parents[1] / "alembic/versions/20261130_0023_deployment_request_defaults.py"
    )
    spec = importlib.util.spec_from_file_location("deployment_default_migration", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    buffer = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": buffer}
    )
    with Operations.context(context):
        migration.upgrade()
        migration.downgrade()
    statements = [line.strip() for line in buffer.getvalue().splitlines() if line.strip()]
    assert statements == [
        "ALTER TABLE platform_deployments ALTER COLUMN status SET DEFAULT 'QUEUED';",
        "ALTER TABLE platform_deployments ALTER COLUMN status SET DEFAULT 'SUCCEEDED';",
    ]
