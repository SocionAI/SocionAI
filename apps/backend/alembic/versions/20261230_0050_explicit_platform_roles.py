"""Make legacy platform administrator roles explicit.

Revision ID: 20261230_0050
Revises: 20261230_0049
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261230_0050"
down_revision: str | Sequence[str] | None = "20261230_0049"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Null roles previously had effective Super Admin privileges. Preserve
    # those privileges explicitly; unknown non-null roles are never promoted.
    op.execute(
        sa.text(
            "UPDATE users SET platform_role = 'SUPER_ADMIN' "
            "WHERE is_platform_admin IS TRUE AND platform_role IS NULL"
        )
    )


def downgrade() -> None:
    # Keep explicit roles. Restoring null would reintroduce ambiguous access
    # and could overwrite role assignments made after this migration.
    pass
