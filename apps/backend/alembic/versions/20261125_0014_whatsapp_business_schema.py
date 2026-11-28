"""Meta WhatsApp Business Platform (Cloud API v25.0) Schema + PostgreSQL RLS

Revision ID: 20261125_0014
Revises: 20261125_0013
Create Date: 2026-11-27 17:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0014"
down_revision: str | None = "20261125_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

WHATSAPP_RLS_TABLES = (
    "whatsapp_accounts",
    "whatsapp_phone_numbers",
    "whatsapp_business_mappings",
    "whatsapp_templates",
    "whatsapp_contacts",
    "whatsapp_conversations",
    "whatsapp_media_assets",
    "whatsapp_campaigns",
    "whatsapp_messages",
    "whatsapp_campaign_recipients",
    "whatsapp_wallet_accounts",
    "whatsapp_wallet_transactions",
    "whatsapp_analytics_records",
    "whatsapp_sync_logs",
    "whatsapp_notifications",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. whatsapp_accounts
    op.create_table(
        "whatsapp_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("waba_id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("business_id_meta", sa.String(length=128), nullable=True),
        sa.Column("currency", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column("timezone_id", sa.String(length=64), nullable=True),
        sa.Column(
            "account_review_status", sa.String(length=32), nullable=False, server_default="APPROVED"
        ),
        sa.Column(
            "business_verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="VERIFIED",
        ),
        sa.Column(
            "messaging_limit_tier", sa.String(length=32), nullable=False, server_default="TIER_250"
        ),
        sa.Column("daily_portfolio_limit", sa.Integer(), nullable=False, server_default="250"),
        sa.Column(
            "onboarding_method",
            sa.String(length=32),
            nullable=False,
            server_default="EMBEDDED_SIGNUP",
        ),
        sa.Column("embedded_signup_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_app_subscribed", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("webhook_subscribed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "granted_scopes_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
            ["connection_id"], ["integration_connections.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["external_account_id"], ["external_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "connection_id", "waba_id", name="uq_wa_accounts_org_conn_waba"
        ),
    )
    op.create_index(
        "ix_whatsapp_accounts_organization_id", "whatsapp_accounts", ["organization_id"]
    )
    op.create_index("ix_whatsapp_accounts_connection_id", "whatsapp_accounts", ["connection_id"])
    op.create_index(
        "ix_whatsapp_accounts_external_account_id", "whatsapp_accounts", ["external_account_id"]
    )
    op.create_index("ix_whatsapp_accounts_waba_id", "whatsapp_accounts", ["waba_id"])
    _create_org_created_index("ix_wa_accounts_org_created", "whatsapp_accounts")

    # 2. whatsapp_phone_numbers
    op.create_table(
        "whatsapp_phone_numbers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("phone_number_id", sa.String(length=128), nullable=False),
        sa.Column("display_phone_number", sa.String(length=64), nullable=False),
        sa.Column("verified_name", sa.String(length=255), nullable=False),
        sa.Column("name_status", sa.String(length=32), nullable=False, server_default="APPROVED"),
        sa.Column("quality_rating", sa.String(length=32), nullable=False, server_default="GREEN"),
        sa.Column(
            "code_verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="VERIFIED",
        ),
        sa.Column(
            "platform_type", sa.String(length=32), nullable=False, server_default="CLOUD_API"
        ),
        sa.Column(
            "throughput_level", sa.String(length=32), nullable=False, server_default="STANDARD"
        ),
        sa.Column("throughput_mps", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("is_registered", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("registration_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "two_step_pin_configured",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "business_profile_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="CONNECTED"),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
            ["whatsapp_account_db_id"], ["whatsapp_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"], ["integration_connections.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["external_account_id"], ["external_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "phone_number_id", name="uq_wa_phones_org_pid"),
    )
    op.create_index(
        "ix_whatsapp_phone_numbers_organization_id", "whatsapp_phone_numbers", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_phone_numbers_whatsapp_account_db_id",
        "whatsapp_phone_numbers",
        ["whatsapp_account_db_id"],
    )
    op.create_index(
        "ix_whatsapp_phone_numbers_connection_id", "whatsapp_phone_numbers", ["connection_id"]
    )
    op.create_index(
        "ix_whatsapp_phone_numbers_external_account_id",
        "whatsapp_phone_numbers",
        ["external_account_id"],
    )
    op.create_index(
        "ix_whatsapp_phone_numbers_phone_number_id", "whatsapp_phone_numbers", ["phone_number_id"]
    )
    _create_org_created_index("ix_wa_phones_org_created", "whatsapp_phone_numbers")

    # 3. whatsapp_business_mappings
    op.create_table(
        "whatsapp_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("whatsapp_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=False),
        sa.Column("integration_mapping_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "is_default_sender", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["whatsapp_account_db_id"], ["whatsapp_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["integration_mapping_id"], ["business_integration_mappings.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_business_mappings_organization_id",
        "whatsapp_business_mappings",
        ["organization_id"],
    )
    op.create_index(
        "ix_whatsapp_business_mappings_business_id",
        "whatsapp_business_mappings",
        ["business_id"],
    )
    op.create_index(
        "ix_whatsapp_business_mappings_location_id",
        "whatsapp_business_mappings",
        ["location_id"],
    )
    op.create_index(
        "ix_whatsapp_business_mappings_whatsapp_account_db_id",
        "whatsapp_business_mappings",
        ["whatsapp_account_db_id"],
    )
    op.create_index(
        "ix_whatsapp_business_mappings_whatsapp_phone_db_id",
        "whatsapp_business_mappings",
        ["whatsapp_phone_db_id"],
    )
    op.create_index(
        "ix_whatsapp_business_mappings_integration_mapping_id",
        "whatsapp_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_whatsapp_business_mappings_created_by_user_id",
        "whatsapp_business_mappings",
        ["created_by_user_id"],
    )
    _create_org_created_index("ix_wa_biz_map_org_created", "whatsapp_business_mappings")

    # 4. whatsapp_templates
    op.create_table(
        "whatsapp_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("external_template_id", sa.String(length=128), nullable=True),
        sa.Column("name", sa.String(length=512), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False, server_default="en_US"),
        sa.Column("category", sa.String(length=32), nullable=False, server_default="UTILITY"),
        sa.Column("sub_category", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("quality_score", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("rejected_reason", sa.String(length=500), nullable=True),
        sa.Column("header_type", sa.String(length=32), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("footer_text", sa.String(length=120), nullable=True),
        sa.Column(
            "components_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "variable_names_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "allow_category_change", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
            ["whatsapp_account_db_id"], ["whatsapp_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "whatsapp_account_db_id",
            "name",
            "language",
            name="uq_wa_templates_org_waba_name_lang",
        ),
    )
    op.create_index(
        "ix_whatsapp_templates_organization_id", "whatsapp_templates", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_templates_whatsapp_account_db_id",
        "whatsapp_templates",
        ["whatsapp_account_db_id"],
    )
    op.create_index(
        "ix_whatsapp_templates_created_by_user_id",
        "whatsapp_templates",
        ["created_by_user_id"],
    )
    op.create_index(
        "ix_whatsapp_templates_external_template_id",
        "whatsapp_templates",
        ["external_template_id"],
    )
    op.create_index("ix_whatsapp_templates_status", "whatsapp_templates", ["status"])
    _create_org_created_index("ix_wa_templates_org_created", "whatsapp_templates")

    # 5. whatsapp_contacts
    op.create_table(
        "whatsapp_contacts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("phone_e164", sa.String(length=32), nullable=False),
        sa.Column("wa_id", sa.String(length=64), nullable=True),
        sa.Column("profile_name", sa.String(length=255), nullable=True),
        sa.Column("opt_in_status", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("opt_in_source", sa.String(length=120), nullable=True),
        sa.Column("opt_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opt_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opt_out_reason", sa.String(length=255), nullable=True),
        sa.Column("marketing_cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_inbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_outbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "tags_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "attributes_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "phone_e164", name="uq_wa_contacts_org_phone"),
    )
    op.create_index(
        "ix_whatsapp_contacts_organization_id", "whatsapp_contacts", ["organization_id"]
    )
    op.create_index("ix_whatsapp_contacts_business_id", "whatsapp_contacts", ["business_id"])
    op.create_index("ix_whatsapp_contacts_location_id", "whatsapp_contacts", ["location_id"])
    op.create_index("ix_whatsapp_contacts_phone_e164", "whatsapp_contacts", ["phone_e164"])
    op.create_index("ix_whatsapp_contacts_wa_id", "whatsapp_contacts", ["wa_id"])
    op.create_index("ix_whatsapp_contacts_opt_in_status", "whatsapp_contacts", ["opt_in_status"])
    _create_org_created_index("ix_wa_contacts_org_created", "whatsapp_contacts")

    # 6. whatsapp_conversations
    op.create_table(
        "whatsapp_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=False),
        sa.Column("contact_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="OPEN"),
        sa.Column("last_inbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("window_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("free_entry_point_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("referral_source_type", sa.String(length=64), nullable=True),
        sa.Column("referral_ctwa_clid", sa.String(length=255), nullable=True),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_message_preview", sa.String(length=500), nullable=True),
        sa.Column("unread_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["contact_db_id"], ["whatsapp_contacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "whatsapp_phone_db_id",
            "contact_db_id",
            name="uq_wa_conv_org_phone_contact",
        ),
    )
    op.create_index(
        "ix_whatsapp_conversations_organization_id", "whatsapp_conversations", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_conversations_whatsapp_phone_db_id",
        "whatsapp_conversations",
        ["whatsapp_phone_db_id"],
    )
    op.create_index(
        "ix_whatsapp_conversations_contact_db_id", "whatsapp_conversations", ["contact_db_id"]
    )
    op.create_index(
        "ix_whatsapp_conversations_business_id", "whatsapp_conversations", ["business_id"]
    )
    op.create_index(
        "ix_whatsapp_conversations_location_id", "whatsapp_conversations", ["location_id"]
    )
    op.create_index(
        "ix_whatsapp_conversations_assigned_user_id",
        "whatsapp_conversations",
        ["assigned_user_id"],
    )
    op.create_index("ix_whatsapp_conversations_status", "whatsapp_conversations", ["status"])
    op.create_index(
        "ix_whatsapp_conversations_window_expires_at",
        "whatsapp_conversations",
        ["window_expires_at"],
    )
    _create_org_created_index("ix_wa_conv_org_created", "whatsapp_conversations")

    # 7. whatsapp_media_assets
    op.create_table(
        "whatsapp_media_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("media_kind", sa.String(length=32), nullable=False, server_default="IMAGE"),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("byte_length", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("s3_key", sa.String(length=500), nullable=False),
        sa.Column("media_ref_token", sa.String(length=128), nullable=False),
        sa.Column("wa_media_id", sa.String(length=128), nullable=True),
        sa.Column("upload_state", sa.String(length=32), nullable=False, server_default="PRESIGNED"),
        sa.Column("sha256_checksum", sa.String(length=128), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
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
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_media_assets_organization_id", "whatsapp_media_assets", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_media_assets_whatsapp_phone_db_id",
        "whatsapp_media_assets",
        ["whatsapp_phone_db_id"],
    )
    op.create_index(
        "ix_whatsapp_media_assets_uploaded_by_user_id",
        "whatsapp_media_assets",
        ["uploaded_by_user_id"],
    )
    op.create_index(
        "ix_whatsapp_media_assets_media_ref_token", "whatsapp_media_assets", ["media_ref_token"]
    )
    op.create_index(
        "ix_whatsapp_media_assets_wa_media_id", "whatsapp_media_assets", ["wa_media_id"]
    )
    _create_org_created_index("ix_wa_media_org_created", "whatsapp_media_assets")

    # 8. whatsapp_campaigns
    op.create_table(
        "whatsapp_campaigns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=False),
        sa.Column("template_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "variables_payload_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("total_recipients", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sent_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("delivered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("read_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("suppressed_131049_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("opt_out_skipped_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["template_db_id"], ["whatsapp_templates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_campaigns_organization_id", "whatsapp_campaigns", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_campaigns_whatsapp_phone_db_id",
        "whatsapp_campaigns",
        ["whatsapp_phone_db_id"],
    )
    op.create_index(
        "ix_whatsapp_campaigns_template_db_id", "whatsapp_campaigns", ["template_db_id"]
    )
    op.create_index("ix_whatsapp_campaigns_business_id", "whatsapp_campaigns", ["business_id"])
    op.create_index(
        "ix_whatsapp_campaigns_created_by_user_id", "whatsapp_campaigns", ["created_by_user_id"]
    )
    op.create_index("ix_whatsapp_campaigns_status", "whatsapp_campaigns", ["status"])
    op.create_index("ix_whatsapp_campaigns_scheduled_for", "whatsapp_campaigns", ["scheduled_for"])
    op.create_index(
        "ix_whatsapp_campaigns_idempotency_key", "whatsapp_campaigns", ["idempotency_key"]
    )
    _create_org_created_index("ix_wa_campaigns_org_created", "whatsapp_campaigns")

    # 9. whatsapp_messages
    op.create_table(
        "whatsapp_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_db_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=False),
        sa.Column("contact_db_id", sa.Uuid(), nullable=False),
        sa.Column("template_db_id", sa.Uuid(), nullable=True),
        sa.Column("media_asset_db_id", sa.Uuid(), nullable=True),
        sa.Column("campaign_db_id", sa.Uuid(), nullable=True),
        sa.Column("sent_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("direction", sa.String(length=16), nullable=False, server_default="OUTBOUND"),
        sa.Column("message_type", sa.String(length=32), nullable=False, server_default="text"),
        sa.Column("wa_message_id", sa.String(length=255), nullable=True),
        sa.Column("context_wa_message_id", sa.String(length=255), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("delivery_status", sa.String(length=32), nullable=False, server_default="QUEUED"),
        sa.Column("pricing_category", sa.String(length=32), nullable=True),
        sa.Column(
            "estimated_cost_usd",
            sa.Numeric(precision=12, scale=6),
            nullable=False,
            server_default="0.000000",
        ),
        sa.Column(
            "billed_cost_usd",
            sa.Numeric(precision=12, scale=6),
            nullable=False,
            server_default="0.000000",
        ),
        sa.Column("is_billable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("text_body", sa.Text(), nullable=True),
        sa.Column(
            "payload_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["conversation_db_id"], ["whatsapp_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["contact_db_id"], ["whatsapp_contacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["template_db_id"], ["whatsapp_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["media_asset_db_id"], ["whatsapp_media_assets.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["campaign_db_id"], ["whatsapp_campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sent_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_messages_organization_id", "whatsapp_messages", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_messages_conversation_db_id", "whatsapp_messages", ["conversation_db_id"]
    )
    op.create_index(
        "ix_whatsapp_messages_whatsapp_phone_db_id",
        "whatsapp_messages",
        ["whatsapp_phone_db_id"],
    )
    op.create_index("ix_whatsapp_messages_contact_db_id", "whatsapp_messages", ["contact_db_id"])
    op.create_index("ix_whatsapp_messages_template_db_id", "whatsapp_messages", ["template_db_id"])
    op.create_index(
        "ix_whatsapp_messages_media_asset_db_id", "whatsapp_messages", ["media_asset_db_id"]
    )
    op.create_index("ix_whatsapp_messages_campaign_db_id", "whatsapp_messages", ["campaign_db_id"])
    op.create_index(
        "ix_whatsapp_messages_sent_by_user_id", "whatsapp_messages", ["sent_by_user_id"]
    )
    op.create_index("ix_whatsapp_messages_wa_message_id", "whatsapp_messages", ["wa_message_id"])
    op.create_index(
        "ix_whatsapp_messages_idempotency_key", "whatsapp_messages", ["idempotency_key"]
    )
    op.create_index(
        "ix_whatsapp_messages_delivery_status", "whatsapp_messages", ["delivery_status"]
    )
    _create_org_created_index("ix_wa_msgs_org_created", "whatsapp_messages")

    # 10. whatsapp_campaign_recipients
    op.create_table(
        "whatsapp_campaign_recipients",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_db_id", sa.Uuid(), nullable=False),
        sa.Column("contact_db_id", sa.Uuid(), nullable=False),
        sa.Column("message_db_id", sa.Uuid(), nullable=True),
        sa.Column("recipient_phone_e164", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "resolved_vars_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
        sa.ForeignKeyConstraint(["campaign_db_id"], ["whatsapp_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["contact_db_id"], ["whatsapp_contacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_db_id"], ["whatsapp_messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "campaign_db_id",
            "contact_db_id",
            name="uq_wa_camp_recip_org_camp_contact",
        ),
    )
    op.create_index(
        "ix_whatsapp_campaign_recipients_organization_id",
        "whatsapp_campaign_recipients",
        ["organization_id"],
    )
    op.create_index(
        "ix_whatsapp_campaign_recipients_campaign_db_id",
        "whatsapp_campaign_recipients",
        ["campaign_db_id"],
    )
    op.create_index(
        "ix_whatsapp_campaign_recipients_contact_db_id",
        "whatsapp_campaign_recipients",
        ["contact_db_id"],
    )
    op.create_index(
        "ix_whatsapp_campaign_recipients_message_db_id",
        "whatsapp_campaign_recipients",
        ["message_db_id"],
    )
    op.create_index(
        "ix_whatsapp_campaign_recipients_status", "whatsapp_campaign_recipients", ["status"]
    )
    _create_org_created_index("ix_wa_camp_recip_org_created", "whatsapp_campaign_recipients")

    # 11. whatsapp_wallet_accounts
    op.create_table(
        "whatsapp_wallet_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("currency", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column(
            "available_balance_usd",
            sa.Numeric(precision=12, scale=4),
            nullable=False,
            server_default="0.0000",
        ),
        sa.Column(
            "reserved_balance_usd",
            sa.Numeric(precision=12, scale=4),
            nullable=False,
            server_default="0.0000",
        ),
        sa.Column(
            "lifetime_credited_usd",
            sa.Numeric(precision=12, scale=4),
            nullable=False,
            server_default="0.0000",
        ),
        sa.Column(
            "lifetime_spent_usd",
            sa.Numeric(precision=12, scale=4),
            nullable=False,
            server_default="0.0000",
        ),
        sa.Column(
            "low_balance_threshold_usd",
            sa.Numeric(precision=12, scale=4),
            nullable=False,
            server_default="5.0000",
        ),
        sa.Column(
            "auto_pause_on_zero", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "currency", name="uq_wa_wallet_org_currency"),
    )
    op.create_index(
        "ix_whatsapp_wallet_accounts_organization_id",
        "whatsapp_wallet_accounts",
        ["organization_id"],
    )
    _create_org_created_index("ix_wa_wallet_org_created", "whatsapp_wallet_accounts")

    # 12. whatsapp_wallet_transactions
    op.create_table(
        "whatsapp_wallet_transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("wallet_id", sa.Uuid(), nullable=False),
        sa.Column("message_db_id", sa.Uuid(), nullable=True),
        sa.Column("transaction_type", sa.String(length=32), nullable=False, server_default="TOPUP"),
        sa.Column("amount_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("balance_after_usd", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column(
            "metadata_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
        sa.ForeignKeyConstraint(["wallet_id"], ["whatsapp_wallet_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_db_id"], ["whatsapp_messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_wallet_transactions_organization_id",
        "whatsapp_wallet_transactions",
        ["organization_id"],
    )
    op.create_index(
        "ix_whatsapp_wallet_transactions_wallet_id",
        "whatsapp_wallet_transactions",
        ["wallet_id"],
    )
    op.create_index(
        "ix_whatsapp_wallet_transactions_message_db_id",
        "whatsapp_wallet_transactions",
        ["message_db_id"],
    )
    op.create_index(
        "ix_whatsapp_wallet_transactions_transaction_type",
        "whatsapp_wallet_transactions",
        ["transaction_type"],
    )
    op.create_index(
        "ix_whatsapp_wallet_transactions_idempotency_key",
        "whatsapp_wallet_transactions",
        ["idempotency_key"],
    )
    _create_org_created_index("ix_wa_wallet_tx_org_created", "whatsapp_wallet_transactions")

    # 13. whatsapp_analytics_records
    op.create_table(
        "whatsapp_analytics_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=True),
        sa.Column("date_key", sa.String(length=32), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "pricing_category", sa.String(length=32), nullable=False, server_default="MARKETING"
        ),
        sa.Column("country_code", sa.String(length=8), nullable=False, server_default="US"),
        sa.Column("volume", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "cost_usd",
            sa.Numeric(precision=12, scale=6),
            nullable=False,
            server_default="0.000000",
        ),
        sa.Column("sent_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("delivered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("read_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "metrics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
            ["whatsapp_account_db_id"], ["whatsapp_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_analytics_records_organization_id",
        "whatsapp_analytics_records",
        ["organization_id"],
    )
    op.create_index(
        "ix_whatsapp_analytics_records_whatsapp_account_db_id",
        "whatsapp_analytics_records",
        ["whatsapp_account_db_id"],
    )
    op.create_index(
        "ix_whatsapp_analytics_records_whatsapp_phone_db_id",
        "whatsapp_analytics_records",
        ["whatsapp_phone_db_id"],
    )
    op.create_index(
        "ix_whatsapp_analytics_records_date_key", "whatsapp_analytics_records", ["date_key"]
    )
    _create_org_created_index("ix_wa_analytics_org_created", "whatsapp_analytics_records")

    # 14. whatsapp_sync_logs
    op.create_table(
        "whatsapp_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("sync_type", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("api_calls_made", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
        sa.Column(
            "details_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
            ["whatsapp_account_db_id"], ["whatsapp_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_sync_logs_organization_id", "whatsapp_sync_logs", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_sync_logs_whatsapp_account_db_id",
        "whatsapp_sync_logs",
        ["whatsapp_account_db_id"],
    )
    _create_org_created_index("ix_wa_sync_logs_org_created", "whatsapp_sync_logs")

    # 15. whatsapp_notifications
    op.create_table(
        "whatsapp_notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("whatsapp_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("whatsapp_phone_db_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_db_id", sa.Uuid(), nullable=True),
        sa.Column(
            "notification_type",
            sa.String(length=48),
            nullable=False,
            server_default="INBOUND_MESSAGE",
        ),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="INFO"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
            ["whatsapp_account_db_id"], ["whatsapp_accounts.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["whatsapp_phone_db_id"], ["whatsapp_phone_numbers.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["conversation_db_id"], ["whatsapp_conversations.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_whatsapp_notifications_organization_id", "whatsapp_notifications", ["organization_id"]
    )
    op.create_index(
        "ix_whatsapp_notifications_whatsapp_account_db_id",
        "whatsapp_notifications",
        ["whatsapp_account_db_id"],
    )
    op.create_index(
        "ix_whatsapp_notifications_whatsapp_phone_db_id",
        "whatsapp_notifications",
        ["whatsapp_phone_db_id"],
    )
    op.create_index(
        "ix_whatsapp_notifications_conversation_db_id",
        "whatsapp_notifications",
        ["conversation_db_id"],
    )
    op.create_index(
        "ix_whatsapp_notifications_notification_type",
        "whatsapp_notifications",
        ["notification_type"],
    )
    op.create_index("ix_whatsapp_notifications_is_read", "whatsapp_notifications", ["is_read"])
    _create_org_created_index("ix_wa_notif_org_created", "whatsapp_notifications")

    # Enforce Mandatory PostgreSQL Row-Level Security across all 15 WhatsApp tenant tables
    for table_name in WHATSAPP_RLS_TABLES:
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
    for table_name in reversed(WHATSAPP_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("whatsapp_notifications")
    op.drop_table("whatsapp_sync_logs")
    op.drop_table("whatsapp_analytics_records")
    op.drop_table("whatsapp_wallet_transactions")
    op.drop_table("whatsapp_wallet_accounts")
    op.drop_table("whatsapp_campaign_recipients")
    op.drop_table("whatsapp_messages")
    op.drop_table("whatsapp_campaigns")
    op.drop_table("whatsapp_media_assets")
    op.drop_table("whatsapp_conversations")
    op.drop_table("whatsapp_contacts")
    op.drop_table("whatsapp_templates")
    op.drop_table("whatsapp_business_mappings")
    op.drop_table("whatsapp_phone_numbers")
    op.drop_table("whatsapp_accounts")
