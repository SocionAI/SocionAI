"""Phase 2 WhatsApp AI Agent binding, Live Auto-Translation, and Drip Follow-Up Sequences.

Revision ID: 20261230_0049
Revises: 20261230_0048
Create Date: 2026-12-30 03:22:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261230_0049"
down_revision: str | Sequence[str] | None = "20261230_0048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enable_org_rls(table_name: str) -> None:
    op.execute(sa.text(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY"))
    op.execute(sa.text(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY"))
    op.execute(
        sa.text(
            f"""
            CREATE POLICY tenant_isolation_policy ON {table_name}
            FOR ALL
            USING (
                organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            """
        )
    )


def upgrade() -> None:
    # 1. Per-phone 24/7 RAG AI Agent binding
    op.add_column(
        "whatsapp_phone_numbers",
        sa.Column("ai_auto_reply_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "whatsapp_phone_numbers",
        sa.Column("ai_mode", sa.String(length=24), nullable=False, server_default="DRAFT_ONLY"),
    )
    op.add_column(
        "whatsapp_phone_numbers",
        sa.Column(
            "ai_knowledge_base_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ai_knowledge_bases.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "whatsapp_phone_numbers",
        sa.Column("ai_confidence_threshold", sa.Float(), nullable=False, server_default="0.7"),
    )
    op.add_column(
        "whatsapp_phone_numbers",
        sa.Column(
            "ai_handoff_keywords_json",
            sa.JSON(),
            nullable=False,
            server_default=sa.text('\'["agent", "human", "support", "manager"]\''),
        ),
    )

    # 2. Per-conversation live auto-translation persistence
    op.add_column(
        "inbox_conversations",
        sa.Column(
            "auto_translate_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.add_column(
        "inbox_conversations",
        sa.Column("customer_language", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "inbox_conversations",
        sa.Column("agent_language", sa.String(length=16), nullable=False, server_default="en"),
    )

    # 3. Multi-day Drip Follow-Up Sequences (RLS-protected)
    op.create_table(
        "whatsapp_drip_sequences",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "whatsapp_phone_db_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("stop_on_reply", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("stop_on_opt_out", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("steps_json", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("total_enrolled", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_exited_reply", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_exited_opt_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_wa_drip_sequences_org_created",
        "whatsapp_drip_sequences",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_wa_drip_sequences_phone_id", "whatsapp_drip_sequences", ["whatsapp_phone_db_id"]
    )
    _enable_org_rls("whatsapp_drip_sequences")

    op.create_table(
        "whatsapp_drip_enrollments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "sequence_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("whatsapp_drip_sequences.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "contact_db_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("whatsapp_contacts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("current_step_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_reason", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "organization_id",
            "sequence_id",
            "contact_db_id",
            name="uq_wa_drip_enroll_org_seq_contact",
        ),
    )
    op.create_index(
        "ix_wa_drip_enrollments_org_status_next",
        "whatsapp_drip_enrollments",
        ["organization_id", "status", "next_run_at"],
    )
    _enable_org_rls("whatsapp_drip_enrollments")


def downgrade() -> None:
    op.execute(
        sa.text("DROP POLICY IF EXISTS tenant_isolation_policy ON whatsapp_drip_enrollments")
    )
    op.drop_index("ix_wa_drip_enrollments_org_status_next", table_name="whatsapp_drip_enrollments")
    op.drop_table("whatsapp_drip_enrollments")

    op.execute(sa.text("DROP POLICY IF EXISTS tenant_isolation_policy ON whatsapp_drip_sequences"))
    op.drop_index("ix_wa_drip_sequences_phone_id", table_name="whatsapp_drip_sequences")
    op.drop_index("ix_wa_drip_sequences_org_created", table_name="whatsapp_drip_sequences")
    op.drop_table("whatsapp_drip_sequences")

    op.drop_column("inbox_conversations", "agent_language")
    op.drop_column("inbox_conversations", "customer_language")
    op.drop_column("inbox_conversations", "auto_translate_enabled")

    op.drop_column("whatsapp_phone_numbers", "ai_handoff_keywords_json")
    op.drop_column("whatsapp_phone_numbers", "ai_confidence_threshold")
    op.drop_column("whatsapp_phone_numbers", "ai_knowledge_base_id")
    op.drop_column("whatsapp_phone_numbers", "ai_mode")
    op.drop_column("whatsapp_phone_numbers", "ai_auto_reply_enabled")
