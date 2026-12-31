"""Add nullable unsubscribe token expiration timestamp for newsletter links.

Revision ID: 20261231_0052
Revises: 20261230_0051
"""

import sqlalchemy as sa

from alembic import op

revision = "20261231_0052"
down_revision = "20261230_0051"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column(
            "unsubscribe_token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("cms_newsletter_subscribers", "unsubscribe_token_expires_at")
