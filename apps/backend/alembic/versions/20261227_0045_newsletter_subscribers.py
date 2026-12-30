"""Add newsletter subscriber list.

Revision ID: 20261227_0045
Revises: 20261226_0044
"""

import sqlalchemy as sa

from alembic import op

revision = "20261227_0045"
down_revision = "20261226_0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cms_newsletter_subscribers",
        sa.Column("email", sa.String(length=320), primary_key=True),
        sa.Column("consented", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("cms_newsletter_subscribers")
