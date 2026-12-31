"""Add newsletter consent lifecycle and secure unsubscribe state.

Revision ID: 20261230_0051
Revises: 20261230_0050
"""

import sqlalchemy as sa

from alembic import op

revision = "20261230_0051"
down_revision = "20261230_0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column(
            "portal_scope",
            sa.String(length=20),
            nullable=False,
            server_default="customer",
        ),
    )
    op.drop_constraint(
        "cms_newsletter_subscribers_pkey",
        "cms_newsletter_subscribers",
        type_="primary",
    )
    op.create_primary_key(
        "pk_cms_newsletter_subscribers",
        "cms_newsletter_subscribers",
        ["portal_scope", "email"],
    )
    op.alter_column(
        "cms_newsletter_subscribers",
        "portal_scope",
        existing_type=sa.String(length=20),
        server_default=None,
    )
    op.create_check_constraint(
        "ck_cms_newsletter_subscribers_portal_scope",
        "cms_newsletter_subscribers",
        "portal_scope IN ('customer', 'partner', 'admin')",
    )
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE cms_newsletter_subscribers SET consented_at = created_at"
    )
    op.alter_column(
        "cms_newsletter_subscribers",
        "consented_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column("subscribed", sa.Boolean(), nullable=True),
    )
    op.execute(
        "UPDATE cms_newsletter_subscribers SET subscribed = consented"
    )
    op.alter_column(
        "cms_newsletter_subscribers",
        "subscribed",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.text("false"),
    )
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column("unsubscribed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column("unsubscribe_token_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "cms_newsletter_subscribers",
        sa.Column(
            "source",
            sa.String(length=80),
            nullable=False,
            server_default="public-footer",
        ),
    )
    op.create_index(
        "ix_cms_newsletter_subscribers_subscribed",
        "cms_newsletter_subscribers",
        ["subscribed"],
    )
    op.create_index(
        "ix_cms_newsletter_subscribers_unsubscribe_token_hash",
        "cms_newsletter_subscribers",
        ["unsubscribe_token_hash"],
        unique=True,
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM cms_newsletter_subscribers
                GROUP BY email HAVING count(*) > 1
            ) THEN
                RAISE EXCEPTION 'Cannot downgrade newsletter portal scope while duplicate emails exist across portals.';
            END IF;
        END $$;
        """
    )
    op.drop_index(
        "ix_cms_newsletter_subscribers_unsubscribe_token_hash",
        table_name="cms_newsletter_subscribers",
    )
    op.drop_index(
        "ix_cms_newsletter_subscribers_subscribed",
        table_name="cms_newsletter_subscribers",
    )
    op.drop_column("cms_newsletter_subscribers", "source")
    op.drop_column("cms_newsletter_subscribers", "unsubscribe_token_hash")
    op.drop_column("cms_newsletter_subscribers", "unsubscribed_at")
    op.drop_column("cms_newsletter_subscribers", "subscribed")
    op.drop_column("cms_newsletter_subscribers", "updated_at")
    op.drop_column("cms_newsletter_subscribers", "consented_at")
    op.drop_constraint(
        "ck_cms_newsletter_subscribers_portal_scope",
        "cms_newsletter_subscribers",
        type_="check",
    )
    op.drop_constraint(
        "pk_cms_newsletter_subscribers",
        "cms_newsletter_subscribers",
        type_="primary",
    )
    op.drop_column("cms_newsletter_subscribers", "portal_scope")
    op.create_primary_key(
        "cms_newsletter_subscribers_pkey",
        "cms_newsletter_subscribers",
        ["email"],
    )
