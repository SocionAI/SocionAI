"""
Campaign Management, Email OTP Verification & Delivery Audit Log Schema (Prompt 32).
Adds global identity OTP/email audit tables plus 13 multi-tenant RLS-enforced
campaign orchestration tables with strict composite (organization_id, created_at DESC)
indexes and foreign key b-tree indexes.

Revision ID: 20261129_0022
Revises: 20261125_0021
Create Date: 2026-11-29 01:30:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261129_0022"
down_revision = "20261125_0021"
branch_labels = None
depends_on = None

TENANT_RLS_TABLES = [
    "campaigns",
    "campaign_channels",
    "campaign_asset_links",
    "campaign_audience_segments",
    "campaign_audience_links",
    "campaign_budgets",
    "campaign_budget_allocations",
    "campaign_utm_configs",
    "campaign_metric_snapshots",
    "campaign_status_history",
    "campaign_tasks",
    "campaign_comments",
    "campaign_activities",
]


def upgrade() -> None:
    # 1. Global identity email_otp_challenges (no tenant RLS so public reset & verification work)
    op.create_table(
        "email_otp_challenges",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("otp_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("resend_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_otp_user_id", "email_otp_challenges", ["user_id"])
    op.create_index("ix_email_otp_org_id", "email_otp_challenges", ["organization_id"])
    op.create_index("ix_email_otp_email", "email_otp_challenges", ["email"])
    op.create_index("ix_email_otp_purpose", "email_otp_challenges", ["purpose"])
    op.create_index("ix_email_otp_expires", "email_otp_challenges", ["expires_at"])
    op.create_index(
        "ix_email_otp_email_purpose_created",
        "email_otp_challenges",
        ["email", "purpose", "created_at"],
    )
    op.create_index(
        "ix_email_otp_user_purpose_created",
        "email_otp_challenges",
        ["user_id", "purpose", "created_at"],
    )

    # 2. Global sanitized email_delivery_logs
    op.create_table(
        "email_delivery_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False, server_default="GENERAL"),
        sa.Column("template_key", sa.String(length=64), nullable=False, server_default="custom"),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("provider_key", sa.String(length=32), nullable=False),
        sa.Column("external_message_id", sa.String(length=255), nullable=False),
        sa.Column("delivery_status", sa.String(length=24), nullable=False),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_deliv_org_id", "email_delivery_logs", ["organization_id"])
    op.create_index("ix_email_deliv_user_id", "email_delivery_logs", ["user_id"])
    op.create_index("ix_email_deliv_recipient", "email_delivery_logs", ["recipient_email"])
    op.create_index("ix_email_deliv_cat", "email_delivery_logs", ["category"])
    op.create_index("ix_email_deliv_status", "email_delivery_logs", ["delivery_status"])
    op.create_index(
        "ix_email_delivery_org_created",
        "email_delivery_logs",
        ["organization_id", "created_at"],
    )

    # 3. campaigns
    op.create_table(
        "campaigns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("parent_campaign_id", sa.Uuid(), nullable=True),
        sa.Column("active_approval_instance_id", sa.Uuid(), nullable=True),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "objective", sa.String(length=48), nullable=False, server_default="BRAND_AWARENESS"
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="MEDIUM"),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("approval_required", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("target_kpi_json", sa.JSON(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("wizard_step", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("wizard_payload_json", sa.JSON(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["parent_campaign_id"], ["campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["active_approval_instance_id"], ["approval_instances.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", name="uq_camp_org_code"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_camp_org_idemp"),
    )
    op.create_index("ix_campaigns_org_id", "campaigns", ["organization_id"])
    op.create_index("ix_campaigns_biz_id", "campaigns", ["business_id"])
    op.create_index("ix_campaigns_loc_id", "campaigns", ["location_id"])
    op.create_index("ix_campaigns_owner", "campaigns", ["owner_user_id"])
    op.create_index("ix_campaigns_parent", "campaigns", ["parent_campaign_id"])
    op.create_index("ix_campaigns_appr_inst", "campaigns", ["active_approval_instance_id"])
    op.create_index("ix_campaigns_obj", "campaigns", ["objective"])
    op.create_index("ix_campaigns_status", "campaigns", ["status"])
    op.create_index("ix_campaigns_start", "campaigns", ["start_at"])
    op.create_index("ix_campaigns_end", "campaigns", ["end_at"])
    op.create_index("ix_campaigns_appr_status", "campaigns", ["approval_status"])
    op.create_index(
        "ix_camp_org_created", "campaigns", ["organization_id", sa.text("created_at DESC")]
    )
    op.create_index(
        "ix_camp_org_status_dates", "campaigns", ["organization_id", "status", "start_at", "end_at"]
    )

    # 4. campaign_channels
    op.create_table(
        "campaign_channels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("integration_connection_id", sa.Uuid(), nullable=True),
        sa.Column("linked_google_ads_campaign_id", sa.Uuid(), nullable=True),
        sa.Column("linked_whatsapp_campaign_id", sa.Uuid(), nullable=True),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column(
            "channel_type", sa.String(length=32), nullable=False, server_default="SOCIAL_ORGANIC"
        ),
        sa.Column(
            "publishing_mode", sa.String(length=32), nullable=False, server_default="ORGANIC_POST"
        ),
        sa.Column("external_account_id", sa.String(length=160), nullable=True),
        sa.Column("external_account_name", sa.String(length=200), nullable=True),
        sa.Column(
            "capability_status", sa.String(length=32), nullable=False, server_default="SUPPORTED"
        ),
        sa.Column("capability_notes", sa.Text(), nullable=True),
        sa.Column("sync_status", sa.String(length=32), nullable=False, server_default="READY"),
        sa.Column("config_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["integration_connection_id"], ["integration_connections.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["linked_google_ads_campaign_id"], ["google_ads_campaigns.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["linked_whatsapp_campaign_id"], ["whatsapp_campaigns.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_ch_org", "campaign_channels", ["organization_id"])
    op.create_index("ix_camp_ch_camp", "campaign_channels", ["campaign_id"])
    op.create_index("ix_camp_ch_conn", "campaign_channels", ["integration_connection_id"])
    op.create_index("ix_camp_ch_gads", "campaign_channels", ["linked_google_ads_campaign_id"])
    op.create_index("ix_camp_ch_wa", "campaign_channels", ["linked_whatsapp_campaign_id"])
    op.create_index("ix_camp_ch_prov", "campaign_channels", ["provider_key"])
    op.create_index(
        "ix_camp_ch_org_created",
        "campaign_channels",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_camp_ch_camp_provider", "campaign_channels", ["campaign_id", "provider_key"]
    )

    # 5. campaign_asset_links
    op.create_table(
        "campaign_asset_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("ai_content_id", sa.Uuid(), nullable=True),
        sa.Column("ai_media_asset_id", sa.Uuid(), nullable=True),
        sa.Column("publishing_media_asset_id", sa.Uuid(), nullable=True),
        sa.Column("content_schedule_id", sa.Uuid(), nullable=True),
        sa.Column("external_template_id", sa.String(length=160), nullable=True),
        sa.Column("asset_kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("variant_label", sa.String(length=80), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["ai_content_id"], ["ai_generated_contents.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["ai_media_asset_id"], ["ai_generated_media_assets.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["publishing_media_asset_id"], ["publishing_media_assets.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["content_schedule_id"], ["content_schedules.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_asset_org", "campaign_asset_links", ["organization_id"])
    op.create_index("ix_camp_asset_camp", "campaign_asset_links", ["campaign_id"])
    op.create_index("ix_camp_asset_ai_cnt", "campaign_asset_links", ["ai_content_id"])
    op.create_index("ix_camp_asset_ai_med", "campaign_asset_links", ["ai_media_asset_id"])
    op.create_index("ix_camp_asset_pub_med", "campaign_asset_links", ["publishing_media_asset_id"])
    op.create_index("ix_camp_asset_sched", "campaign_asset_links", ["content_schedule_id"])
    op.create_index(
        "ix_camp_asset_org_created",
        "campaign_asset_links",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_camp_asset_camp_kind", "campaign_asset_links", ["campaign_id", "asset_kind"]
    )

    # 6. campaign_audience_segments
    op.create_table(
        "campaign_audience_segments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "segment_type", sa.String(length=40), nullable=False, server_default="INBOX_LEADS"
        ),
        sa.Column("filter_rules_json", sa.JSON(), nullable=False),
        sa.Column("consent_required", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("estimated_reach", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("opted_in_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("suppressed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True),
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
    op.create_index("ix_camp_aud_org", "campaign_audience_segments", ["organization_id"])
    op.create_index("ix_camp_aud_biz", "campaign_audience_segments", ["business_id"])
    op.create_index("ix_camp_aud_creator", "campaign_audience_segments", ["created_by_user_id"])
    op.create_index(
        "ix_camp_aud_org_created",
        "campaign_audience_segments",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. campaign_audience_links
    op.create_table(
        "campaign_audience_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("segment_id", sa.Uuid(), nullable=False),
        sa.Column("is_exclusion", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("estimated_count_snapshot", sa.Integer(), nullable=False, server_default="0"),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["segment_id"], ["campaign_audience_segments.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "segment_id", name="uq_camp_aud_link"),
    )
    op.create_index("ix_camp_aud_link_org", "campaign_audience_links", ["organization_id"])
    op.create_index("ix_camp_aud_link_camp", "campaign_audience_links", ["campaign_id"])
    op.create_index("ix_camp_aud_link_seg", "campaign_audience_links", ["segment_id"])
    op.create_index(
        "ix_camp_aud_link_org_created",
        "campaign_audience_links",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 8. campaign_budgets
    op.create_table(
        "campaign_budgets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="USD"),
        sa.Column("planned_budget_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("approved_budget_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("committed_spend_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("actual_spend_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("alert_threshold_pct", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("alert_80_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("alert_100_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", name="uq_camp_budget_campaign"),
    )
    op.create_index("ix_camp_bgt_org", "campaign_budgets", ["organization_id"])
    op.create_index("ix_camp_bgt_camp", "campaign_budgets", ["campaign_id"])
    op.create_index(
        "ix_camp_budget_org_created",
        "campaign_budgets",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 9. campaign_budget_allocations
    op.create_table(
        "campaign_budget_allocations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("budget_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_channel_id", sa.Uuid(), nullable=True),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("planned_amount_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("allocated_amount_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("actual_spend_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("daily_cap_cents", sa.BigInteger(), nullable=True),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["budget_id"], ["campaign_budgets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["campaign_channel_id"], ["campaign_channels.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_alloc_org", "campaign_budget_allocations", ["organization_id"])
    op.create_index("ix_camp_alloc_camp", "campaign_budget_allocations", ["campaign_id"])
    op.create_index("ix_camp_alloc_bgt", "campaign_budget_allocations", ["budget_id"])
    op.create_index("ix_camp_alloc_ch", "campaign_budget_allocations", ["campaign_channel_id"])
    op.create_index(
        "ix_camp_alloc_org_created",
        "campaign_budget_allocations",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 10. campaign_utm_configs
    op.create_table(
        "campaign_utm_configs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column("base_url", sa.String(length=1024), nullable=False),
        sa.Column("utm_source", sa.String(length=120), nullable=False),
        sa.Column("utm_medium", sa.String(length=120), nullable=False),
        sa.Column("utm_campaign", sa.String(length=160), nullable=False),
        sa.Column("utm_term", sa.String(length=120), nullable=True),
        sa.Column("utm_content", sa.String(length=120), nullable=True),
        sa.Column("generated_url", sa.String(length=2048), nullable=False),
        sa.Column("click_target_provider", sa.String(length=48), nullable=True),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_utm_org", "campaign_utm_configs", ["organization_id"])
    op.create_index("ix_camp_utm_camp", "campaign_utm_configs", ["campaign_id"])
    op.create_index(
        "ix_camp_utm_org_created",
        "campaign_utm_configs",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 11. campaign_metric_snapshots
    op.create_table(
        "campaign_metric_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("metric_date", sa.Date(), nullable=False),
        sa.Column("impressions", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("reach", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("clicks", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("engagements", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("leads", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conversions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("video_views", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("spend_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("revenue_cents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "source_type", sa.String(length=32), nullable=False, server_default="SYNCED_LIVE"
        ),
        sa.Column("raw_metrics_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "campaign_id",
            "provider_key",
            "metric_date",
            "source_type",
            name="uq_camp_metric_day_src",
        ),
    )
    op.create_index("ix_camp_met_org", "campaign_metric_snapshots", ["organization_id"])
    op.create_index("ix_camp_met_camp", "campaign_metric_snapshots", ["campaign_id"])
    op.create_index("ix_camp_met_prov", "campaign_metric_snapshots", ["provider_key"])
    op.create_index(
        "ix_camp_metric_org_created",
        "campaign_metric_snapshots",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_camp_metric_camp_date", "campaign_metric_snapshots", ["campaign_id", "metric_date"]
    )

    # 12. campaign_status_history
    op.create_table(
        "campaign_status_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_hist_org", "campaign_status_history", ["organization_id"])
    op.create_index("ix_camp_hist_camp", "campaign_status_history", ["campaign_id"])
    op.create_index("ix_camp_hist_actor", "campaign_status_history", ["actor_user_id"])
    op.create_index(
        "ix_camp_hist_org_created",
        "campaign_status_history",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 13. campaign_tasks
    op.create_table(
        "campaign_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("assignee_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="TODO"),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="MEDIUM"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assignee_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_task_org", "campaign_tasks", ["organization_id"])
    op.create_index("ix_camp_task_camp", "campaign_tasks", ["campaign_id"])
    op.create_index("ix_camp_task_assignee", "campaign_tasks", ["assignee_user_id"])
    op.create_index("ix_camp_task_creator", "campaign_tasks", ["created_by_user_id"])
    op.create_index(
        "ix_camp_task_org_created",
        "campaign_tasks",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index("ix_camp_task_camp_status", "campaign_tasks", ["campaign_id", "status"])

    # 14. campaign_comments
    op.create_table(
        "campaign_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("parent_comment_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default="true"),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["parent_comment_id"], ["campaign_comments.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_comment_org", "campaign_comments", ["organization_id"])
    op.create_index("ix_camp_comment_camp", "campaign_comments", ["campaign_id"])
    op.create_index("ix_camp_comment_author", "campaign_comments", ["author_user_id"])
    op.create_index("ix_camp_comment_parent", "campaign_comments", ["parent_comment_id"])
    op.create_index(
        "ix_camp_comment_org_created",
        "campaign_comments",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 15. campaign_activities
    op.create_table(
        "campaign_activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("activity_type", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.String(length=500), nullable=False),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_camp_act_org", "campaign_activities", ["organization_id"])
    op.create_index("ix_camp_act_camp", "campaign_activities", ["campaign_id"])
    op.create_index("ix_camp_act_actor", "campaign_activities", ["actor_user_id"])
    op.create_index("ix_camp_act_type", "campaign_activities", ["activity_type"])
    op.create_index(
        "ix_camp_act_org_created",
        "campaign_activities",
        ["organization_id", sa.text("created_at DESC")],
    )

    # Enforce PostgreSQL Row-Level Security on all 13 campaign tables
    for table_name in TENANT_RLS_TABLES:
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
    for table_name in reversed(TENANT_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("campaign_activities")
    op.drop_table("campaign_comments")
    op.drop_table("campaign_tasks")
    op.drop_table("campaign_status_history")
    op.drop_table("campaign_metric_snapshots")
    op.drop_table("campaign_utm_configs")
    op.drop_table("campaign_budget_allocations")
    op.drop_table("campaign_budgets")
    op.drop_table("campaign_audience_links")
    op.drop_table("campaign_audience_segments")
    op.drop_table("campaign_asset_links")
    op.drop_table("campaign_channels")
    op.drop_table("campaigns")
    op.drop_table("email_delivery_logs")
    op.drop_table("email_otp_challenges")
