"""Unified Social Inbox & Customer Engagement Management Schema + RLS Policies

Revision ID: 20261125_0020
Revises: 20261125_0019
Create Date: 2026-11-28 17:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0020"
down_revision: str | None = "20261125_0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INBOX_TENANT_RLS_TABLES = (
    "inbox_contacts",
    "inbox_sla_policies",
    "inbox_conversations",
    "inbox_items",
    "inbox_labels",
    "inbox_conversation_labels",
    "inbox_internal_notes",
    "inbox_assignment_history",
    "inbox_saved_views",
    "inbox_saved_replies",
    "inbox_ai_drafts",
    "inbox_audit_logs",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. inbox_contacts
    op.create_table(
        "inbox_contacts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=48), nullable=False),
        sa.Column("external_user_id", sa.String(length=255), nullable=False),
        sa.Column("whatsapp_contact_id", sa.Uuid(), nullable=True),
        sa.Column("linked_primary_contact_id", sa.Uuid(), nullable=True),
        sa.Column("verified_link_method", sa.String(length=48), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("handle", sa.String(length=255), nullable=True),
        sa.Column("phone_e164", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("profile_url", sa.String(length=1024), nullable=True),
        sa.Column("avatar_url", sa.String(length=1024), nullable=True),
        sa.Column("lead_status", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("lead_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_vip", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("interaction_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_interaction_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["whatsapp_contact_id"], ["whatsapp_contacts.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["linked_primary_contact_id"], ["inbox_contacts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "platform",
            "external_user_id",
            name="uq_inbox_contact_org_plat_ext",
        ),
    )
    op.create_index("ix_inbox_contacts_org_id", "inbox_contacts", ["organization_id"])
    op.create_index("ix_inbox_contacts_biz_id", "inbox_contacts", ["business_id"])
    op.create_index("ix_inbox_contacts_plat", "inbox_contacts", ["platform"])
    op.create_index("ix_inbox_contacts_ext_uid", "inbox_contacts", ["external_user_id"])
    op.create_index("ix_inbox_contacts_wa_id", "inbox_contacts", ["whatsapp_contact_id"])
    op.create_index("ix_inbox_contacts_link_id", "inbox_contacts", ["linked_primary_contact_id"])
    op.create_index("ix_inbox_contacts_phone", "inbox_contacts", ["phone_e164"])
    op.create_index("ix_inbox_contacts_email", "inbox_contacts", ["email"])
    op.create_index(
        "ix_inbox_contacts_org_lead", "inbox_contacts", ["organization_id", "lead_status"]
    )
    _create_org_created_index("ix_inbox_contacts_org_created", "inbox_contacts")

    # 2. inbox_sla_policies
    op.create_table(
        "inbox_sla_policies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("platform", sa.String(length=48), nullable=True),
        sa.Column("priority", sa.String(length=32), nullable=True),
        sa.Column(
            "first_response_target_minutes", sa.Integer(), nullable=False, server_default="60"
        ),
        sa.Column("resolution_target_minutes", sa.Integer(), nullable=False, server_default="480"),
        sa.Column("warning_threshold_percent", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("respect_business_hours", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("escalation_user_id", sa.Uuid(), nullable=True),
        sa.Column("escalation_team_id", sa.Uuid(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["escalation_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["escalation_team_id"], ["teams.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_sla_org_id", "inbox_sla_policies", ["organization_id"])
    op.create_index("ix_inbox_sla_biz_id", "inbox_sla_policies", ["business_id"])
    op.create_index("ix_inbox_sla_loc_id", "inbox_sla_policies", ["location_id"])
    op.create_index("ix_inbox_sla_plat", "inbox_sla_policies", ["platform"])
    op.create_index("ix_inbox_sla_prio", "inbox_sla_policies", ["priority"])
    op.create_index("ix_inbox_sla_esc_user", "inbox_sla_policies", ["escalation_user_id"])
    op.create_index("ix_inbox_sla_esc_team", "inbox_sla_policies", ["escalation_team_id"])
    op.create_index("ix_inbox_sla_is_default", "inbox_sla_policies", ["is_default"])
    op.create_index("ix_inbox_sla_is_active", "inbox_sla_policies", ["is_active"])
    op.create_index(
        "ix_inbox_sla_org_scope",
        "inbox_sla_policies",
        ["organization_id", "business_id", "location_id", "is_active"],
    )
    _create_org_created_index("ix_inbox_sla_org_created", "inbox_sla_policies")

    # 3. inbox_conversations
    op.create_table(
        "inbox_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("connection_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=48), nullable=False),
        sa.Column("interaction_type", sa.String(length=32), nullable=False),
        sa.Column("external_conversation_id", sa.String(length=255), nullable=False),
        sa.Column("external_account_id", sa.String(length=255), nullable=True),
        sa.Column("external_post_id", sa.String(length=255), nullable=True),
        sa.Column("external_post_url", sa.String(length=1024), nullable=True),
        sa.Column("external_location_ref", sa.String(length=255), nullable=True),
        sa.Column("whatsapp_conversation_id", sa.Uuid(), nullable=True),
        sa.Column("primary_contact_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="NEW"),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="NORMAL"),
        sa.Column("sentiment", sa.String(length=24), nullable=False, server_default="UNKNOWN"),
        sa.Column("intent", sa.String(length=32), nullable=False, server_default="OTHER"),
        sa.Column("is_potential_lead", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("lead_status", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_team_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unread_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("item_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_inbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_inbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_outbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_response_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("sla_policy_id", sa.Uuid(), nullable=True),
        sa.Column("sla_first_response_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_resolution_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_warning_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_breached_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_status", sa.String(length=24), nullable=False, server_default="NONE"),
        sa.Column("messaging_window_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("star_rating", sa.Integer(), nullable=True),
        sa.Column("has_owner_reply", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("sync_status", sa.String(length=24), nullable=False, server_default="SYNCED"),
        sa.Column("requires_reply_approval", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("last_message_preview", sa.String(length=500), nullable=True),
        sa.Column("subject_title", sa.String(length=300), nullable=True),
        sa.Column("provider_metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["connection_id"], ["integration_connections.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["whatsapp_conversation_id"], ["whatsapp_conversations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["primary_contact_id"], ["inbox_contacts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_team_id"], ["teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sla_policy_id"], ["inbox_sla_policies.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "platform",
            "external_conversation_id",
            name="uq_inbox_conv_org_plat_ext",
        ),
    )
    op.create_index("ix_inbox_conv_org_id", "inbox_conversations", ["organization_id"])
    op.create_index("ix_inbox_conv_biz_id", "inbox_conversations", ["business_id"])
    op.create_index("ix_inbox_conv_loc_id", "inbox_conversations", ["location_id"])
    op.create_index("ix_inbox_conv_conn_id", "inbox_conversations", ["connection_id"])
    op.create_index("ix_inbox_conv_plat", "inbox_conversations", ["platform"])
    op.create_index("ix_inbox_conv_itype", "inbox_conversations", ["interaction_type"])
    op.create_index("ix_inbox_conv_ext_id", "inbox_conversations", ["external_conversation_id"])
    op.create_index("ix_inbox_conv_ext_acc", "inbox_conversations", ["external_account_id"])
    op.create_index("ix_inbox_conv_ext_post", "inbox_conversations", ["external_post_id"])
    op.create_index("ix_inbox_conv_wa_conv", "inbox_conversations", ["whatsapp_conversation_id"])
    op.create_index("ix_inbox_conv_contact", "inbox_conversations", ["primary_contact_id"])
    op.create_index("ix_inbox_conv_status", "inbox_conversations", ["status"])
    op.create_index("ix_inbox_conv_prio", "inbox_conversations", ["priority"])
    op.create_index("ix_inbox_conv_sent", "inbox_conversations", ["sentiment"])
    op.create_index("ix_inbox_conv_intent", "inbox_conversations", ["intent"])
    op.create_index("ix_inbox_conv_pot_lead", "inbox_conversations", ["is_potential_lead"])
    op.create_index("ix_inbox_conv_lead_st", "inbox_conversations", ["lead_status"])
    op.create_index("ix_inbox_conv_ass_user", "inbox_conversations", ["assigned_user_id"])
    op.create_index("ix_inbox_conv_ass_team", "inbox_conversations", ["assigned_team_id"])
    op.create_index("ix_inbox_conv_sla_pol", "inbox_conversations", ["sla_policy_id"])
    op.create_index("ix_inbox_conv_sla_st", "inbox_conversations", ["sla_status"])
    op.create_index("ix_inbox_conv_rating", "inbox_conversations", ["star_rating"])
    op.create_index(
        "ix_inbox_conv_org_queue",
        "inbox_conversations",
        ["organization_id", "status", "priority", sa.text("last_activity_at DESC")],
    )
    op.create_index(
        "ix_inbox_conv_org_assignee",
        "inbox_conversations",
        ["organization_id", "assigned_user_id", "assigned_team_id"],
    )
    op.create_index(
        "ix_inbox_conv_org_sla",
        "inbox_conversations",
        ["organization_id", "sla_status", "sla_first_response_due_at"],
    )
    _create_org_created_index("ix_inbox_conv_org_created", "inbox_conversations")

    # 4. inbox_items
    op.create_table(
        "inbox_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("connection_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=48), nullable=False),
        sa.Column("external_interaction_id", sa.String(length=255), nullable=False),
        sa.Column("parent_external_id", sa.String(length=255), nullable=True),
        sa.Column("contact_id", sa.Uuid(), nullable=True),
        sa.Column("sender_user_id", sa.Uuid(), nullable=True),
        sa.Column("sender_name", sa.String(length=255), nullable=True),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("item_type", sa.String(length=32), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("attachments_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "delivery_status", sa.String(length=32), nullable=False, server_default="RECEIVED"
        ),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("failure_reason", sa.String(length=500), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("approval_instance_id", sa.Uuid(), nullable=True),
        sa.Column("is_hidden", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_liked", sa.Boolean(), nullable=True),
        sa.Column("is_reposted", sa.Boolean(), nullable=True),
        sa.Column("sync_status", sa.String(length=24), nullable=False, server_default="SYNCED"),
        sa.Column("external_source_table", sa.String(length=80), nullable=True),
        sa.Column("external_source_id", sa.Uuid(), nullable=True),
        sa.Column("raw_payload_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["inbox_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["connection_id"], ["integration_connections.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["contact_id"], ["inbox_contacts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sender_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["approval_instance_id"], ["approval_instances.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "platform",
            "external_interaction_id",
            name="uq_inbox_item_org_plat_ext",
        ),
    )
    op.create_index("ix_inbox_items_org_id", "inbox_items", ["organization_id"])
    op.create_index("ix_inbox_items_conv_id", "inbox_items", ["conversation_id"])
    op.create_index("ix_inbox_items_biz_id", "inbox_items", ["business_id"])
    op.create_index("ix_inbox_items_loc_id", "inbox_items", ["location_id"])
    op.create_index("ix_inbox_items_conn_id", "inbox_items", ["connection_id"])
    op.create_index("ix_inbox_items_plat", "inbox_items", ["platform"])
    op.create_index("ix_inbox_items_ext_id", "inbox_items", ["external_interaction_id"])
    op.create_index("ix_inbox_items_contact_id", "inbox_items", ["contact_id"])
    op.create_index("ix_inbox_items_sender_id", "inbox_items", ["sender_user_id"])
    op.create_index("ix_inbox_items_dir", "inbox_items", ["direction"])
    op.create_index("ix_inbox_items_type", "inbox_items", ["item_type"])
    op.create_index("ix_inbox_items_deliv", "inbox_items", ["delivery_status"])
    op.create_index("ix_inbox_items_appr_id", "inbox_items", ["approval_instance_id"])
    op.create_index("ix_inbox_items_conv_occ", "inbox_items", ["conversation_id", "occurred_at"])
    op.create_index(
        "ix_inbox_items_org_idem", "inbox_items", ["organization_id", "idempotency_key"]
    )
    _create_org_created_index("ix_inbox_items_org_created", "inbox_items")

    # 5. inbox_labels
    op.create_table(
        "inbox_labels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("color_hex", sa.String(length=16), nullable=False, server_default="#DF6A42"),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "slug", name="uq_inbox_label_org_slug"),
    )
    op.create_index("ix_inbox_labels_org_id", "inbox_labels", ["organization_id"])
    op.create_index("ix_inbox_labels_biz_id", "inbox_labels", ["business_id"])
    op.create_index("ix_inbox_labels_slug", "inbox_labels", ["slug"])
    _create_org_created_index("ix_inbox_labels_org_created", "inbox_labels")

    # 6. inbox_conversation_labels
    op.create_table(
        "inbox_conversation_labels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("label_id", sa.Uuid(), nullable=False),
        sa.Column("added_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["inbox_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["label_id"], ["inbox_labels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["added_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("conversation_id", "label_id", name="uq_inbox_conv_label"),
    )
    op.create_index("ix_inbox_conv_lbl_org_id", "inbox_conversation_labels", ["organization_id"])
    op.create_index("ix_inbox_conv_lbl_conv_id", "inbox_conversation_labels", ["conversation_id"])
    op.create_index("ix_inbox_conv_lbl_lbl_id", "inbox_conversation_labels", ["label_id"])
    op.create_index("ix_inbox_conv_lbl_user_id", "inbox_conversation_labels", ["added_by_user_id"])
    _create_org_created_index("ix_inbox_conv_labels_org_created", "inbox_conversation_labels")

    # 7. inbox_internal_notes
    op.create_table(
        "inbox_internal_notes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("mentioned_user_ids_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["inbox_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_notes_org_id", "inbox_internal_notes", ["organization_id"])
    op.create_index("ix_inbox_notes_conv_id", "inbox_internal_notes", ["conversation_id"])
    op.create_index("ix_inbox_notes_author_id", "inbox_internal_notes", ["author_user_id"])
    op.create_index(
        "ix_inbox_notes_conv", "inbox_internal_notes", ["conversation_id", "created_at"]
    )
    _create_org_created_index("ix_inbox_notes_org_created", "inbox_internal_notes")

    # 8. inbox_assignment_history
    op.create_table(
        "inbox_assignment_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("from_user_id", sa.Uuid(), nullable=True),
        sa.Column("to_user_id", sa.Uuid(), nullable=True),
        sa.Column("from_team_id", sa.Uuid(), nullable=True),
        sa.Column("to_team_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["inbox_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["from_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_team_id"], ["teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["to_team_id"], ["teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_assign_org_id", "inbox_assignment_history", ["organization_id"])
    op.create_index("ix_inbox_assign_conv_id", "inbox_assignment_history", ["conversation_id"])
    op.create_index("ix_inbox_assign_from_user", "inbox_assignment_history", ["from_user_id"])
    op.create_index("ix_inbox_assign_to_user", "inbox_assignment_history", ["to_user_id"])
    op.create_index("ix_inbox_assign_from_team", "inbox_assignment_history", ["from_team_id"])
    op.create_index("ix_inbox_assign_to_team", "inbox_assignment_history", ["to_team_id"])
    op.create_index("ix_inbox_assign_actor", "inbox_assignment_history", ["actor_user_id"])
    op.create_index(
        "ix_inbox_assign_conv",
        "inbox_assignment_history",
        ["conversation_id", sa.text("created_at DESC")],
    )
    _create_org_created_index("ix_inbox_assign_org_created", "inbox_assignment_history")

    # 9. inbox_saved_views
    op.create_table(
        "inbox_saved_views",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_shared", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("filters_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_views_org_id", "inbox_saved_views", ["organization_id"])
    op.create_index("ix_inbox_views_owner_id", "inbox_saved_views", ["owner_user_id"])
    _create_org_created_index("ix_inbox_views_org_created", "inbox_saved_views")

    # 10. inbox_saved_replies
    op.create_table(
        "inbox_saved_replies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("shortcut", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False, server_default="GENERAL"),
        sa.Column("body_template", sa.Text(), nullable=False),
        sa.Column("platforms_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("is_shared", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("usage_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_replies_org_id", "inbox_saved_replies", ["organization_id"])
    op.create_index("ix_inbox_replies_biz_id", "inbox_saved_replies", ["business_id"])
    op.create_index("ix_inbox_replies_user_id", "inbox_saved_replies", ["created_by_user_id"])
    _create_org_created_index("ix_inbox_replies_org_created", "inbox_saved_replies")

    # 11. inbox_ai_drafts
    op.create_table(
        "inbox_ai_drafts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=True),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("ai_job_id", sa.Uuid(), nullable=True),
        sa.Column(
            "assist_action", sa.String(length=48), nullable=False, server_default="REPLY_DRAFT"
        ),
        sa.Column("tone", sa.String(length=48), nullable=True),
        sa.Column("target_language", sa.String(length=32), nullable=True),
        sa.Column("draft_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("detected_sentiment", sa.String(length=24), nullable=True),
        sa.Column("detected_intent", sa.String(length=32), nullable=True),
        sa.Column("is_potential_lead", sa.Boolean(), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="DRAFT_READY"),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["inbox_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["item_id"], ["inbox_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ai_job_id"], ["ai_content_jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_ai_org_id", "inbox_ai_drafts", ["organization_id"])
    op.create_index("ix_inbox_ai_conv_id", "inbox_ai_drafts", ["conversation_id"])
    op.create_index("ix_inbox_ai_item_id", "inbox_ai_drafts", ["item_id"])
    op.create_index("ix_inbox_ai_user_id", "inbox_ai_drafts", ["requested_by_user_id"])
    op.create_index("ix_inbox_ai_job_id", "inbox_ai_drafts", ["ai_job_id"])
    op.create_index(
        "ix_inbox_ai_conv",
        "inbox_ai_drafts",
        ["conversation_id", sa.text("created_at DESC")],
    )
    _create_org_created_index("ix_inbox_ai_org_created", "inbox_ai_drafts")

    # 12. inbox_audit_logs
    op.create_table(
        "inbox_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("item_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False, server_default="INFO"),
        sa.Column("details_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["inbox_conversations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["item_id"], ["inbox_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_audit_org_id", "inbox_audit_logs", ["organization_id"])
    op.create_index("ix_inbox_audit_biz_id", "inbox_audit_logs", ["business_id"])
    op.create_index("ix_inbox_audit_loc_id", "inbox_audit_logs", ["location_id"])
    op.create_index("ix_inbox_audit_conv_id", "inbox_audit_logs", ["conversation_id"])
    op.create_index("ix_inbox_audit_item_id", "inbox_audit_logs", ["item_id"])
    op.create_index("ix_inbox_audit_actor_id", "inbox_audit_logs", ["actor_user_id"])
    op.create_index("ix_inbox_audit_action", "inbox_audit_logs", ["action"])
    op.create_index(
        "ix_inbox_audit_conv",
        "inbox_audit_logs",
        ["conversation_id", sa.text("created_at DESC")],
    )
    _create_org_created_index("ix_inbox_audit_org_created", "inbox_audit_logs")

    # Enforce PostgreSQL Row-Level Security across all 12 inbox tenant tables
    for table_name in INBOX_TENANT_RLS_TABLES:
        op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation_{table_name} ON {table_name}
            USING (
                organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            );
            """
        )


def downgrade() -> None:
    for table_name in reversed(INBOX_TENANT_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("inbox_audit_logs")
    op.drop_table("inbox_ai_drafts")
    op.drop_table("inbox_saved_replies")
    op.drop_table("inbox_saved_views")
    op.drop_table("inbox_assignment_history")
    op.drop_table("inbox_internal_notes")
    op.drop_table("inbox_conversation_labels")
    op.drop_table("inbox_labels")
    op.drop_table("inbox_items")
    op.drop_table("inbox_conversations")
    op.drop_table("inbox_sla_policies")
    op.drop_table("inbox_contacts")
