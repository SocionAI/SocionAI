"""Phase 1 WhatsApp bulk pacing, schedule metadata, and inbox pinning.

Revision ID: 20261230_0048
Revises: 20261230_0047
Create Date: 2026-12-30 03:15:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261230_0048"
down_revision: str | Sequence[str] | None = "20261230_0047"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Expand whatsapp_campaigns with compliant Cloud API pacing, warm-up, rotation, and scheduling fields.
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("timezone_name", sa.String(length=64), nullable=False, server_default="UTC"),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("min_delay_seconds", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("max_delay_seconds", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("batch_size", sa.Integer(), nullable=False, server_default="50"),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("batch_break_seconds", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("daily_send_cap", sa.Integer(), nullable=True),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("warmup_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column(
            "auto_pause_on_quality_drop", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column(
            "rotation_phone_ids_json",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    op.add_column(
        "whatsapp_campaigns",
        sa.Column("paused_reason", sa.String(length=255), nullable=True),
    )

    # Expand inbox_conversations with pin support for priority chats.
    op.add_column(
        "inbox_conversations",
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "inbox_conversations",
        sa.Column("pinned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_inbox_conversations_org_pinned_activity",
        "inbox_conversations",
        ["organization_id", "is_pinned", sa.text("last_activity_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("ix_inbox_conversations_org_pinned_activity", table_name="inbox_conversations")
    op.drop_column("inbox_conversations", "pinned_at")
    op.drop_column("inbox_conversations", "is_pinned")

    op.drop_column("whatsapp_campaigns", "paused_reason")
    op.drop_column("whatsapp_campaigns", "rotation_phone_ids_json")
    op.drop_column("whatsapp_campaigns", "auto_pause_on_quality_drop")
    op.drop_column("whatsapp_campaigns", "warmup_enabled")
    op.drop_column("whatsapp_campaigns", "daily_send_cap")
    op.drop_column("whatsapp_campaigns", "batch_break_seconds")
    op.drop_column("whatsapp_campaigns", "batch_size")
    op.drop_column("whatsapp_campaigns", "max_delay_seconds")
    op.drop_column("whatsapp_campaigns", "min_delay_seconds")
    op.drop_column("whatsapp_campaigns", "timezone_name")
