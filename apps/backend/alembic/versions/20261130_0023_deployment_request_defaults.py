"""Default new deployment records to pending, without rewriting release history.

Revision ID: 20261130_0023
Revises: 20261129_0022
"""

from alembic import op

revision = "20261130_0023"
down_revision = "20261129_0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Prevent omitted statuses from fabricating a successful deployment."""
    op.alter_column("platform_deployments", "status", server_default="QUEUED")


def downgrade() -> None:
    """Restore the prior default for compatibility; preserve every existing row."""
    op.alter_column("platform_deployments", "status", server_default="SUCCEEDED")
