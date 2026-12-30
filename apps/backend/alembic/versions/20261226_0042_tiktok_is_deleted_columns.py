"""Ensure is_deleted soft-delete column exists on TikTok tables.

Revision ID: 20261226_0042
Revises: 20261225_0041
"""

from sqlalchemy import text

from alembic import op

revision = "20261226_0042"
down_revision = "20261225_0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        text(
            "ALTER TABLE tiktok_accounts ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT false"
        )
    )
    op.execute(
        text(
            "ALTER TABLE tiktok_business_mappings ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT false"
        )
    )
    op.execute(
        text(
            "ALTER TABLE tiktok_videos ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT false"
        )
    )


def downgrade() -> None:
    op.execute(text("ALTER TABLE tiktok_videos DROP COLUMN IF EXISTS is_deleted"))
    op.execute(text("ALTER TABLE tiktok_business_mappings DROP COLUMN IF EXISTS is_deleted"))
    op.execute(text("ALTER TABLE tiktok_accounts DROP COLUMN IF EXISTS is_deleted"))
