"""Google Analytics 4 (GA4) Schema + PostgreSQL RLS

Revision ID: 20261125_0016
Revises: 20261125_0015
Create Date: 2026-11-27 19:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0016"
down_revision: str | None = "20261125_0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GA4_RLS_TABLES = (
    "google_analytics_accounts",
    "google_analytics_properties",
    "google_analytics_business_mappings",
    "google_analytics_data_streams",
    "google_analytics_report_definitions",
    "google_analytics_report_executions",
    "google_analytics_metric_records",
    "google_analytics_sync_checkpoints",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. google_analytics_accounts
    op.create_table(
        "google_analytics_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("region_code", sa.String(length=16), nullable=True),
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
        sa.UniqueConstraint("organization_id", "account_id", name="uq_ga4_acct_org_aid"),
    )
    op.create_index(
        "ix_google_analytics_accounts_organization_id",
        "google_analytics_accounts",
        ["organization_id"],
    )
    op.create_index(
        "ix_google_analytics_accounts_connection_id",
        "google_analytics_accounts",
        ["connection_id"],
    )
    op.create_index(
        "ix_google_analytics_accounts_external_account_id",
        "google_analytics_accounts",
        ["external_account_id"],
    )
    _create_org_created_index("ix_ga4_accounts_org_created", "google_analytics_accounts")

    # 2. google_analytics_properties
    op.create_table(
        "google_analytics_properties",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_analytics_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("property_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=128), nullable=False),
        sa.Column("parent_account_id", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column(
            "property_type",
            sa.String(length=64),
            nullable=False,
            server_default="PROPERTY_TYPE_ORDINARY",
        ),
        sa.Column(
            "service_level",
            sa.String(length=64),
            nullable=False,
            server_default="GOOGLE_ANALYTICS_STANDARD",
        ),
        sa.Column("time_zone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("currency_code", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column("industry_category", sa.String(length=128), nullable=True),
        sa.Column("property_create_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ecommerce_enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("google_signals_active", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "has_insufficient_permissions", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column("access_status", sa.String(length=40), nullable=False, server_default="ACTIVE"),
        sa.Column("data_retention_event_ttl", sa.String(length=64), nullable=True),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_data_freshness_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("freshness_lag_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("custom_dimensions_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("custom_metrics_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("key_events_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("google_ads_links_json", sa.JSON(), nullable=False, server_default="[]"),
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
            ["google_analytics_account_db_id"],
            ["google_analytics_accounts.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"], ["integration_connections.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "property_id", name="uq_ga4_prop_org_pid"),
    )
    op.create_index(
        "ix_google_analytics_properties_organization_id",
        "google_analytics_properties",
        ["organization_id"],
    )
    op.create_index(
        "ix_ga4_props_acct_db_id",
        "google_analytics_properties",
        ["google_analytics_account_db_id"],
    )
    op.create_index(
        "ix_google_analytics_properties_connection_id",
        "google_analytics_properties",
        ["connection_id"],
    )
    _create_org_created_index("ix_ga4_props_org_created", "google_analytics_properties")

    # 3. google_analytics_business_mappings
    op.create_table(
        "google_analytics_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("google_analytics_property_db_id", sa.Uuid(), nullable=False),
        sa.Column("integration_mapping_id", sa.Uuid(), nullable=True),
        sa.Column("website_url", sa.String(length=512), nullable=True),
        sa.Column("app_identifier", sa.String(length=255), nullable=True),
        sa.Column("mapping_label", sa.String(length=200), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default="true"),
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
            ["google_analytics_property_db_id"],
            ["google_analytics_properties.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["integration_mapping_id"],
            ["business_integration_mappings.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ga4_biz_map_org_id", "google_analytics_business_mappings", ["organization_id"]
    )
    op.create_index("ix_ga4_biz_map_biz_id", "google_analytics_business_mappings", ["business_id"])
    op.create_index("ix_ga4_biz_map_loc_id", "google_analytics_business_mappings", ["location_id"])
    op.create_index(
        "ix_ga4_biz_map_prop_db_id",
        "google_analytics_business_mappings",
        ["google_analytics_property_db_id"],
    )
    op.create_index(
        "ix_ga4_biz_map_int_map_id",
        "google_analytics_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_ga4_biz_map_user_id",
        "google_analytics_business_mappings",
        ["created_by_user_id"],
    )
    _create_org_created_index("ix_ga4_biz_map_org_created", "google_analytics_business_mappings")

    # 4. google_analytics_data_streams
    op.create_table(
        "google_analytics_data_streams",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_analytics_property_db_id", sa.Uuid(), nullable=False),
        sa.Column("stream_id", sa.String(length=64), nullable=False),
        sa.Column("resource_name", sa.String(length=160), nullable=False),
        sa.Column(
            "stream_type", sa.String(length=40), nullable=False, server_default="WEB_DATA_STREAM"
        ),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("measurement_id", sa.String(length=64), nullable=True),
        sa.Column("firebase_app_id", sa.String(length=128), nullable=True),
        sa.Column("default_uri", sa.String(length=512), nullable=True),
        sa.Column(
            "enhanced_measurement_enabled", sa.Boolean(), nullable=False, server_default="true"
        ),
        sa.Column("stream_create_time", sa.DateTime(timezone=True), nullable=True),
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
            ["google_analytics_property_db_id"],
            ["google_analytics_properties.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_analytics_property_db_id",
            "stream_id",
            name="uq_ga4_stream_org_prop_sid",
        ),
    )
    op.create_index("ix_ga4_streams_org_id", "google_analytics_data_streams", ["organization_id"])
    op.create_index(
        "ix_ga4_streams_prop_db_id",
        "google_analytics_data_streams",
        ["google_analytics_property_db_id"],
    )
    _create_org_created_index("ix_ga4_streams_org_created", "google_analytics_data_streams")

    # 5. google_analytics_report_definitions
    op.create_table(
        "google_analytics_report_definitions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_analytics_property_db_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("report_category", sa.String(length=40), nullable=False, server_default="CUSTOM"),
        sa.Column("dimensions_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("metrics_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("date_range_start", sa.String(length=32), nullable=False),
        sa.Column("date_range_end", sa.String(length=32), nullable=False),
        sa.Column("dimension_filter_json", sa.JSON(), nullable=True),
        sa.Column("order_bys_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("row_limit", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("compatibility_verified", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("compatibility_warnings_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("is_scheduled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "schedule_frequency", sa.String(length=32), nullable=False, server_default="MANUAL"
        ),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("last_executed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["google_analytics_property_db_id"],
            ["google_analytics_properties.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ga4_rep_defs_org_id", "google_analytics_report_definitions", ["organization_id"]
    )
    op.create_index(
        "ix_ga4_rep_defs_prop_db_id",
        "google_analytics_report_definitions",
        ["google_analytics_property_db_id"],
    )
    op.create_index(
        "ix_ga4_rep_defs_user_id", "google_analytics_report_definitions", ["created_by_user_id"]
    )
    _create_org_created_index("ix_ga4_rep_defs_org_created", "google_analytics_report_definitions")

    # 6. google_analytics_report_executions
    op.create_table(
        "google_analytics_report_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_analytics_property_db_id", sa.Uuid(), nullable=False),
        sa.Column("report_definition_db_id", sa.Uuid(), nullable=True),
        sa.Column(
            "execution_mode", sa.String(length=40), nullable=False, server_default="STANDARD"
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="COMPLETED"),
        sa.Column("date_range_start", sa.String(length=32), nullable=True),
        sa.Column("date_range_end", sa.String(length=32), nullable=True),
        sa.Column("dimensions_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("metrics_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("core_tokens_consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("core_tokens_remaining", sa.Integer(), nullable=True),
        sa.Column("realtime_tokens_consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("realtime_tokens_remaining", sa.Integer(), nullable=True),
        sa.Column("subject_to_thresholding", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_sampled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("data_loss_from_other_row", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "data_freshness_note",
            sa.String(length=255),
            nullable=False,
            server_default="GA4 standard historical reports carry 24-48h processing latency.",
        ),
        sa.Column("property_timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("property_currency", sa.String(length=16), nullable=False, server_default="USD"),
        sa.Column("executed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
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
            ["google_analytics_property_db_id"],
            ["google_analytics_properties.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["report_definition_db_id"],
            ["google_analytics_report_definitions.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["executed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ga4_rep_exec_org_id", "google_analytics_report_executions", ["organization_id"]
    )
    op.create_index(
        "ix_ga4_rep_exec_prop_db_id",
        "google_analytics_report_executions",
        ["google_analytics_property_db_id"],
    )
    op.create_index(
        "ix_ga4_rep_exec_def_id",
        "google_analytics_report_executions",
        ["report_definition_db_id"],
    )
    op.create_index(
        "ix_ga4_rep_exec_user_id", "google_analytics_report_executions", ["executed_by_user_id"]
    )
    _create_org_created_index("ix_ga4_rep_exec_org_created", "google_analytics_report_executions")

    # 7. google_analytics_metric_records
    op.create_table(
        "google_analytics_metric_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_analytics_property_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("execution_id", sa.Uuid(), nullable=True),
        sa.Column(
            "provider_key", sa.String(length=32), nullable=False, server_default="google_analytics"
        ),
        sa.Column("property_id", sa.String(length=64), nullable=False),
        sa.Column(
            "report_category", sa.String(length=40), nullable=False, server_default="STANDARD"
        ),
        sa.Column("metric_name", sa.String(length=64), nullable=False),
        sa.Column("metric_value", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("dimensions_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("dimension_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("reporting_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reporting_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_realtime", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("currency_code", sa.String(length=16), nullable=True),
        sa.Column(
            "data_source",
            sa.String(length=64),
            nullable=False,
            server_default="GA4_DATA_API_V1BETA",
        ),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "freshness_note",
            sa.String(length=255),
            nullable=False,
            server_default="GA4 standard historical reports carry 24-48h processing latency.",
        ),
        sa.Column("is_thresholded", sa.Boolean(), nullable=False, server_default="false"),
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
            ["google_analytics_property_db_id"],
            ["google_analytics_properties.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["execution_id"], ["google_analytics_report_executions.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_analytics_property_db_id",
            "report_category",
            "metric_name",
            "reporting_period_start",
            "reporting_period_end",
            "dimension_fingerprint",
            "is_realtime",
            name="uq_ga4_metric_idempotent_row",
        ),
    )
    op.create_index("ix_ga4_metrics_org_id", "google_analytics_metric_records", ["organization_id"])
    op.create_index(
        "ix_ga4_metrics_prop_db_id",
        "google_analytics_metric_records",
        ["google_analytics_property_db_id"],
    )
    op.create_index("ix_ga4_metrics_biz_id", "google_analytics_metric_records", ["business_id"])
    op.create_index("ix_ga4_metrics_loc_id", "google_analytics_metric_records", ["location_id"])
    op.create_index("ix_ga4_metrics_exec_id", "google_analytics_metric_records", ["execution_id"])
    op.create_index(
        "ix_ga4_metrics_prop_cat",
        "google_analytics_metric_records",
        ["google_analytics_property_db_id", "report_category"],
    )
    _create_org_created_index("ix_ga4_metrics_org_created", "google_analytics_metric_records")

    # 8. google_analytics_sync_checkpoints
    op.create_table(
        "google_analytics_sync_checkpoints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("google_analytics_property_db_id", sa.Uuid(), nullable=False),
        sa.Column("sync_scope", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="READY"),
        sa.Column("last_synced_date", sa.String(length=32), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("core_tokens_used_today", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("core_tokens_limit_daily", sa.Integer(), nullable=False, server_default="200000"),
        sa.Column("realtime_tokens_used_hour", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("backoff_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_last_error", sa.Text(), nullable=True),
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
            ["google_analytics_property_db_id"],
            ["google_analytics_properties.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "google_analytics_property_db_id",
            "sync_scope",
            name="uq_ga4_sync_ckpt",
        ),
    )
    op.create_index("ix_ga4_ckpt_org_id", "google_analytics_sync_checkpoints", ["organization_id"])
    op.create_index(
        "ix_ga4_ckpt_prop_db_id",
        "google_analytics_sync_checkpoints",
        ["google_analytics_property_db_id"],
    )
    _create_org_created_index("ix_ga4_ckpt_org_created", "google_analytics_sync_checkpoints")

    # Enforce Mandatory PostgreSQL Row-Level Security across all 8 GA4 tenant tables
    for table_name in GA4_RLS_TABLES:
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
    for table_name in reversed(GA4_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("google_analytics_sync_checkpoints")
    op.drop_table("google_analytics_metric_records")
    op.drop_table("google_analytics_report_executions")
    op.drop_table("google_analytics_report_definitions")
    op.drop_table("google_analytics_data_streams")
    op.drop_table("google_analytics_business_mappings")
    op.drop_table("google_analytics_properties")
    op.drop_table("google_analytics_accounts")
