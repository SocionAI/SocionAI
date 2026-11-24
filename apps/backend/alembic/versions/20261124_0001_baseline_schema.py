"""baseline_infrastructure_schema

Revision ID: 20261124_0001
Revises:
Create Date: 2026-11-24 23:20:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261124_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Foundational system health & infrastructure audit verification table
    op.create_table(
        "system_health_audit",
        sa.Column("id", sa.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("component", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_system_health_audit"),
    )
    op.create_index(
        "ix_system_health_audit_component", "system_health_audit", ["component"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_system_health_audit_component", table_name="system_health_audit")
    op.drop_table("system_health_audit")
