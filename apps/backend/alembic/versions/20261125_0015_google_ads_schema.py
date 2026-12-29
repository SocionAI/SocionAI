"""Google Ads API v26 Schema + PostgreSQL RLS

Revision ID: 20261125_0015
Revises: 20261125_0014
Create Date: 2026-11-27 18:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0015"
down_revision: str | None = "20261125_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GOOGLE_ADS_RLS_TABLES = (
    "google_ads_accounts",
    "google_ads_business_mappings",
    "google_ads_budgets",
    "google_ads_campaigns",
    "google_ads_ad_groups",
    "google_ads_ads",
    "google_ads_keywords",
    "google_ads_conversion_actions",
    "google_ads_performance_records",
    "google_ads_sync_checkpoints",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. google_ads_accounts
    op.create_table(
        "google_ads_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.String(length=32), nullable=False),
        sa.Column("resource_name", sa.String(length=128), nullable=False),
        sa.Column("descriptive_name", sa.String(length=255), nullable=False),
        sa.Column("is_manager", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("manager_customer_id", sa.String(length=32), nullable=True),
        sa.Column("login_customer_id", sa.String(length=32), nullable=True),
        sa.Column("hierarchy_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency_code", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column("time_zone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("account_status", sa.String(length=32), nullable=False, server_default="ENABLED"),
        sa.Column("is_test_account", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("billing_configured", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "project_access_level", sa.String(length=32), nullable=False, server_default="TEST"
        ),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("granted_scopes_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("raw_metadata", sa.JSON(), nullable=False, server_default="{}"),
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
            ["connection_id"], ["integration_connections.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["external_account_id"], ["external_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "customer_id", name="uq_gads_accounts_org_cid"),
    )
    op.create_index(
        "ix_google_ads_accounts_organization_id", "google_ads_accounts", ["organization_id"]
    )
    op.create_index(
        "ix_google_ads_accounts_connection_id", "google_ads_accounts", ["connection_id"]
    )
    op.create_index(
        "ix_google_ads_accounts_external_account_id", "google_ads_accounts", ["external_account_id"]
    )
    _create_org_created_index("ix_gads_accounts_org_created", "google_ads_accounts")

    # 2. google_ads_business_mappings
    op.create_table(
        "google_ads_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("integration_mapping_id", sa.Uuid(), nullable=True),
        sa.Column("max_daily_budget_micros", sa.BigInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["integration_mapping_id"], ["business_integration_mappings.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_google_ads_business_mappings_organization_id",
        "google_ads_business_mappings",
        ["organization_id"],
    )
    op.create_index(
        "ix_google_ads_business_mappings_business_id",
        "google_ads_business_mappings",
        ["business_id"],
    )
    op.create_index(
        "ix_google_ads_business_mappings_location_id",
        "google_ads_business_mappings",
        ["location_id"],
    )
    op.create_index(
        "ix_google_ads_business_mappings_google_ads_account_db_id",
        "google_ads_business_mappings",
        ["google_ads_account_db_id"],
    )
    op.create_index(
        "ix_google_ads_business_mappings_integration_mapping_id",
        "google_ads_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_google_ads_business_mappings_created_by_user_id",
        "google_ads_business_mappings",
        ["created_by_user_id"],
    )
    _create_org_created_index("ix_gads_biz_map_org_created", "google_ads_business_mappings")

    # 3. google_ads_budgets
    op.create_table(
        "google_ads_budgets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("external_budget_id", sa.String(length=64), nullable=False),
        sa.Column("budget_resource_name", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("amount_micros", sa.BigInteger(), nullable=False),
        sa.Column("currency_code", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column(
            "delivery_method", sa.String(length=32), nullable=False, server_default="STANDARD"
        ),
        sa.Column("explicitly_shared", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("reference_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ENABLED"),
        sa.Column("last_confirmed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("last_confirmed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["last_confirmed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "budget_resource_name", name="uq_gads_budget_res"),
    )
    op.create_index(
        "ix_google_ads_budgets_organization_id", "google_ads_budgets", ["organization_id"]
    )
    op.create_index(
        "ix_google_ads_budgets_google_ads_account_db_id",
        "google_ads_budgets",
        ["google_ads_account_db_id"],
    )
    op.create_index(
        "ix_google_ads_budgets_last_confirmed_by_user_id",
        "google_ads_budgets",
        ["last_confirmed_by_user_id"],
    )
    _create_org_created_index("ix_gads_budgets_org_created", "google_ads_budgets")

    # 4. google_ads_campaigns
    op.create_table(
        "google_ads_campaigns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("budget_db_id", sa.Uuid(), nullable=True),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("socionai_campaign_ref", sa.String(length=128), nullable=True),
        sa.Column("external_campaign_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("advertising_channel_type", sa.String(length=32), nullable=False),
        sa.Column("advertising_channel_sub_type", sa.String(length=64), nullable=True),
        sa.Column("campaign_status", sa.String(length=32), nullable=False, server_default="PAUSED"),
        sa.Column("serving_status", sa.String(length=64), nullable=False, server_default="NONE"),
        sa.Column(
            "approval_state",
            sa.String(length=32),
            nullable=False,
            server_default="PENDING_APPROVAL",
        ),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("spend_confirmed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("spend_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "contains_eu_political_advertising",
            sa.String(length=64),
            nullable=False,
            server_default="DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
        ),
        sa.Column("bidding_strategy_type", sa.String(length=64), nullable=False),
        sa.Column("target_cpa_micros", sa.BigInteger(), nullable=True),
        sa.Column("target_roas", sa.Float(), nullable=True),
        sa.Column("daily_budget_micros", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("currency_code", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column("start_date", sa.String(length=16), nullable=True),
        sa.Column("end_date", sa.String(length=16), nullable=True),
        sa.Column("network_settings_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("targeting_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("optimization_score", sa.Float(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_metadata", sa.JSON(), nullable=False, server_default="{}"),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["budget_db_id"], ["google_ads_budgets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["spend_confirmed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "external_campaign_id",
            name="uq_gads_campaign_ext",
        ),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_gads_campaign_idem"),
    )
    op.create_index(
        "ix_google_ads_campaigns_organization_id", "google_ads_campaigns", ["organization_id"]
    )
    op.create_index(
        "ix_google_ads_campaigns_google_ads_account_db_id",
        "google_ads_campaigns",
        ["google_ads_account_db_id"],
    )
    op.create_index(
        "ix_google_ads_campaigns_budget_db_id", "google_ads_campaigns", ["budget_db_id"]
    )
    op.create_index("ix_google_ads_campaigns_business_id", "google_ads_campaigns", ["business_id"])
    op.create_index("ix_google_ads_campaigns_location_id", "google_ads_campaigns", ["location_id"])
    op.create_index(
        "ix_google_ads_campaigns_approved_by_user_id",
        "google_ads_campaigns",
        ["approved_by_user_id"],
    )
    op.create_index(
        "ix_google_ads_campaigns_spend_confirmed_by_user_id",
        "google_ads_campaigns",
        ["spend_confirmed_by_user_id"],
    )
    _create_org_created_index("ix_gads_campaigns_org_created", "google_ads_campaigns")

    # 5. google_ads_ad_groups
    op.create_table(
        "google_ads_ad_groups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_campaign_db_id", sa.Uuid(), nullable=False),
        sa.Column("external_ad_group_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("ad_group_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ENABLED"),
        sa.Column("cpc_bid_micros", sa.BigInteger(), nullable=True),
        sa.Column("cpm_bid_micros", sa.BigInteger(), nullable=True),
        sa.Column("is_asset_group", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("raw_metadata", sa.JSON(), nullable=False, server_default="{}"),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["google_ads_campaign_db_id"], ["google_ads_campaigns.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_ads_campaign_db_id",
            "external_ad_group_id",
            name="uq_gads_adgroup_ext",
        ),
    )
    op.create_index(
        "ix_google_ads_ad_groups_organization_id", "google_ads_ad_groups", ["organization_id"]
    )
    op.create_index(
        "ix_google_ads_ad_groups_google_ads_account_db_id",
        "google_ads_ad_groups",
        ["google_ads_account_db_id"],
    )
    op.create_index(
        "ix_google_ads_ad_groups_google_ads_campaign_db_id",
        "google_ads_ad_groups",
        ["google_ads_campaign_db_id"],
    )
    _create_org_created_index("ix_gads_adgroups_org_created", "google_ads_ad_groups")

    # 6. google_ads_ads
    op.create_table(
        "google_ads_ads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_campaign_db_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_ad_group_db_id", sa.Uuid(), nullable=False),
        sa.Column("external_ad_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=255), nullable=False),
        sa.Column(
            "ad_type", sa.String(length=64), nullable=False, server_default="RESPONSIVE_SEARCH_AD"
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ENABLED"),
        sa.Column(
            "policy_approval_status",
            sa.String(length=32),
            nullable=False,
            server_default="PENDING_REVIEW",
        ),
        sa.Column(
            "policy_review_status",
            sa.String(length=32),
            nullable=False,
            server_default="REVIEW_IN_PROGRESS",
        ),
        sa.Column("headlines_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("descriptions_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("final_urls_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("path1", sa.String(length=32), nullable=True),
        sa.Column("path2", sa.String(length=32), nullable=True),
        sa.Column("business_name", sa.String(length=128), nullable=True),
        sa.Column("call_to_action_text", sa.String(length=64), nullable=True),
        sa.Column("media_assets_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("policy_topics_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("raw_metadata", sa.JSON(), nullable=False, server_default="{}"),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["google_ads_campaign_db_id"], ["google_ads_campaigns.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["google_ads_ad_group_db_id"], ["google_ads_ad_groups.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "google_ads_ad_group_db_id", "external_ad_id", name="uq_gads_ad_ext"
        ),
    )
    op.create_index("ix_google_ads_ads_organization_id", "google_ads_ads", ["organization_id"])
    op.create_index(
        "ix_google_ads_ads_google_ads_account_db_id", "google_ads_ads", ["google_ads_account_db_id"]
    )
    op.create_index(
        "ix_google_ads_ads_google_ads_campaign_db_id",
        "google_ads_ads",
        ["google_ads_campaign_db_id"],
    )
    op.create_index(
        "ix_google_ads_ads_google_ads_ad_group_db_id",
        "google_ads_ads",
        ["google_ads_ad_group_db_id"],
    )
    _create_org_created_index("ix_gads_ads_org_created", "google_ads_ads")

    # 7. google_ads_keywords
    op.create_table(
        "google_ads_keywords",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_campaign_db_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_ad_group_db_id", sa.Uuid(), nullable=True),
        sa.Column("external_criterion_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=255), nullable=False),
        sa.Column("text", sa.String(length=255), nullable=False),
        sa.Column("match_type", sa.String(length=32), nullable=False, server_default="PHRASE"),
        sa.Column("is_negative", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ENABLED"),
        sa.Column("cpc_bid_micros", sa.BigInteger(), nullable=True),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["google_ads_campaign_db_id"], ["google_ads_campaigns.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["google_ads_ad_group_db_id"], ["google_ads_ad_groups.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_ads_campaign_db_id",
            "external_criterion_id",
            name="uq_gads_kw_ext",
        ),
    )
    op.create_index(
        "ix_google_ads_keywords_organization_id", "google_ads_keywords", ["organization_id"]
    )
    op.create_index(
        "ix_google_ads_keywords_google_ads_account_db_id",
        "google_ads_keywords",
        ["google_ads_account_db_id"],
    )
    op.create_index(
        "ix_google_ads_keywords_google_ads_campaign_db_id",
        "google_ads_keywords",
        ["google_ads_campaign_db_id"],
    )
    op.create_index(
        "ix_google_ads_keywords_google_ads_ad_group_db_id",
        "google_ads_keywords",
        ["google_ads_ad_group_db_id"],
    )
    _create_org_created_index("ix_gads_keywords_org_created", "google_ads_keywords")

    # 8. google_ads_conversion_actions
    op.create_table(
        "google_ads_conversion_actions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("external_conversion_action_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "counting_type", sa.String(length=64), nullable=False, server_default="MANY_PER_CLICK"
        ),
        sa.Column(
            "attribution_model", sa.String(length=64), nullable=False, server_default="DATA_DRIVEN"
        ),
        sa.Column("primary_for_goal", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("all_conversions", sa.Float(), nullable=False, server_default="0"),
        sa.Column("all_conversions_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("tag_setup_notes", sa.Text(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "external_conversion_action_id",
            name="uq_gads_conv_action_ext",
        ),
    )
    op.create_index(
        "ix_google_ads_conversion_actions_organization_id",
        "google_ads_conversion_actions",
        ["organization_id"],
    )
    op.create_index(
        "ix_google_ads_conversion_actions_google_ads_account_db_id",
        "google_ads_conversion_actions",
        ["google_ads_account_db_id"],
    )
    _create_org_created_index("ix_gads_conv_org_created", "google_ads_conversion_actions")

    # 9. google_ads_performance_records
    op.create_table(
        "google_ads_performance_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_campaign_db_id", sa.Uuid(), nullable=True),
        sa.Column("entity_level", sa.String(length=32), nullable=False),
        sa.Column("external_entity_id", sa.String(length=64), nullable=False),
        sa.Column("entity_name", sa.String(length=255), nullable=False),
        sa.Column("date_key", sa.String(length=16), nullable=False),
        sa.Column("segment_key", sa.String(length=64), nullable=False, server_default="ALL"),
        sa.Column("currency_code", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column("impressions", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("clicks", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("cost_micros", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("average_cpc_micros", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("ctr", sa.Float(), nullable=False, server_default="0"),
        sa.Column("conversions", sa.Float(), nullable=False, server_default="0"),
        sa.Column("conversions_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("conversion_rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("cost_per_conversion_micros", sa.BigInteger(), nullable=True),
        sa.Column("roas", sa.Float(), nullable=True),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["google_ads_campaign_db_id"], ["google_ads_campaigns.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "entity_level",
            "external_entity_id",
            "date_key",
            "segment_key",
            name="uq_gads_perf_key",
        ),
    )
    op.create_index(
        "ix_google_ads_performance_records_organization_id",
        "google_ads_performance_records",
        ["organization_id"],
    )
    op.create_index(
        "ix_google_ads_performance_records_google_ads_account_db_id",
        "google_ads_performance_records",
        ["google_ads_account_db_id"],
    )
    op.create_index(
        "ix_google_ads_performance_records_google_ads_campaign_db_id",
        "google_ads_performance_records",
        ["google_ads_campaign_db_id"],
    )
    _create_org_created_index("ix_gads_perf_org_created", "google_ads_performance_records")

    # 10. google_ads_sync_checkpoints
    op.create_table(
        "google_ads_sync_checkpoints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_ads_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("sync_scope", sa.String(length=64), nullable=False),
        sa.Column("last_synced_date", sa.String(length=16), nullable=True),
        sa.Column("next_page_token", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCEEDED"),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("operations_consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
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
            ["google_ads_account_db_id"], ["google_ads_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "google_ads_account_db_id", "sync_scope", name="uq_gads_sync_ckpt"
        ),
    )
    op.create_index(
        "ix_google_ads_sync_checkpoints_organization_id",
        "google_ads_sync_checkpoints",
        ["organization_id"],
    )
    op.create_index(
        "ix_google_ads_sync_checkpoints_google_ads_account_db_id",
        "google_ads_sync_checkpoints",
        ["google_ads_account_db_id"],
    )
    _create_org_created_index("ix_gads_ckpt_org_created", "google_ads_sync_checkpoints")

    # Enforce Mandatory PostgreSQL Row-Level Security across all 10 Google Ads tenant tables
    for table_name in GOOGLE_ADS_RLS_TABLES:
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
    for table_name in reversed(GOOGLE_ADS_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("google_ads_sync_checkpoints")
    op.drop_table("google_ads_performance_records")
    op.drop_table("google_ads_conversion_actions")
    op.drop_table("google_ads_keywords")
    op.drop_table("google_ads_ads")
    op.drop_table("google_ads_ad_groups")
    op.drop_table("google_ads_campaigns")
    op.drop_table("google_ads_budgets")
    op.drop_table("google_ads_business_mappings")
    op.drop_table("google_ads_accounts")
