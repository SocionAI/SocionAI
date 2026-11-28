"""Pinterest API v5 Integration Schema + PostgreSQL RLS

Revision ID: 20261125_0013
Revises: 20261125_0012
Create Date: 2026-11-27 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0013"
down_revision: str | None = "20261125_0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PINTEREST_RLS_TABLES = (
    "pinterest_accounts",
    "pinterest_business_mappings",
    "pinterest_boards",
    "pinterest_media_uploads",
    "pinterest_pins",
    "pinterest_analytics_records",
    "pinterest_sync_checkpoints",
    "pinterest_sync_logs",
)


def upgrade() -> None:
    # 1. pinterest_accounts
    op.create_table(
        "pinterest_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("pinterest_user_id", sa.String(length=128), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("business_name", sa.String(length=255), nullable=True),
        sa.Column("account_type", sa.String(length=32), nullable=False, server_default="BUSINESS"),
        sa.Column("profile_url", sa.String(length=500), nullable=True),
        sa.Column("profile_image_url", sa.String(length=1000), nullable=True),
        sa.Column("website_url", sa.String(length=1000), nullable=True),
        sa.Column("about", sa.Text(), nullable=True),
        sa.Column("access_tier", sa.String(length=32), nullable=False, server_default="TRIAL"),
        sa.Column("follower_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("following_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("board_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pin_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("monthly_views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "granted_scopes_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="600"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_discovered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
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
            "organization_id",
            "connection_id",
            "pinterest_user_id",
            name="uq_pin_accounts_org_conn_uid",
        ),
    )
    op.create_index(
        "ix_pinterest_accounts_organization_id", "pinterest_accounts", ["organization_id"]
    )
    op.create_index("ix_pinterest_accounts_connection_id", "pinterest_accounts", ["connection_id"])
    op.create_index(
        "ix_pinterest_accounts_external_account_id", "pinterest_accounts", ["external_account_id"]
    )
    op.create_index(
        "ix_pinterest_accounts_pinterest_user_id", "pinterest_accounts", ["pinterest_user_id"]
    )
    op.create_index("ix_pinterest_accounts_is_deleted", "pinterest_accounts", ["is_deleted"])
    op.create_index(
        "ix_pin_accounts_org_created",
        "pinterest_accounts",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 2. pinterest_business_mappings
    op.create_table(
        "pinterest_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("integration_mapping_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "is_default_for_publishing",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="CASCADE"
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
        "ix_pinterest_business_mappings_organization_id",
        "pinterest_business_mappings",
        ["organization_id"],
    )
    op.create_index(
        "ix_pinterest_business_mappings_business_id",
        "pinterest_business_mappings",
        ["business_id"],
    )
    op.create_index(
        "ix_pinterest_business_mappings_location_id",
        "pinterest_business_mappings",
        ["location_id"],
    )
    op.create_index(
        "ix_pinterest_business_mappings_pinterest_account_db_id",
        "pinterest_business_mappings",
        ["pinterest_account_db_id"],
    )
    op.create_index(
        "ix_pinterest_business_mappings_integration_mapping_id",
        "pinterest_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_pin_biz_map_org_created",
        "pinterest_business_mappings",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 3. pinterest_boards
    op.create_table(
        "pinterest_boards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("board_id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("privacy", sa.String(length=32), nullable=False, server_default="PUBLIC"),
        sa.Column("owner_username", sa.String(length=255), nullable=True),
        sa.Column("cover_image_url", sa.String(length=1000), nullable=True),
        sa.Column("pin_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("follower_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("board_pins_modified_at", sa.DateTime(timezone=True), nullable=True),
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "pinterest_account_db_id",
            "board_id",
            name="uq_pin_boards_org_acct_bid",
        ),
    )
    op.create_index("ix_pinterest_boards_organization_id", "pinterest_boards", ["organization_id"])
    op.create_index(
        "ix_pinterest_boards_pinterest_account_db_id",
        "pinterest_boards",
        ["pinterest_account_db_id"],
    )
    op.create_index("ix_pinterest_boards_business_id", "pinterest_boards", ["business_id"])
    op.create_index("ix_pinterest_boards_board_id", "pinterest_boards", ["board_id"])
    op.create_index("ix_pinterest_boards_is_deleted", "pinterest_boards", ["is_deleted"])
    op.create_index(
        "ix_pin_boards_org_created",
        "pinterest_boards",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 4. pinterest_media_uploads
    op.create_table(
        "pinterest_media_uploads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("media_ref_token", sa.String(length=64), nullable=False),
        sa.Column("media_kind", sa.String(length=32), nullable=False, server_default="IMAGE"),
        sa.Column("s3_key", sa.String(length=500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pinterest_media_id", sa.String(length=128), nullable=True),
        sa.Column("upload_state", sa.String(length=32), nullable=False, server_default="PRESIGNED"),
        sa.Column(
            "processing_details_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("media_ref_token"),
    )
    op.create_index(
        "ix_pinterest_media_uploads_organization_id", "pinterest_media_uploads", ["organization_id"]
    )
    op.create_index(
        "ix_pinterest_media_uploads_pinterest_account_db_id",
        "pinterest_media_uploads",
        ["pinterest_account_db_id"],
    )
    op.create_index(
        "ix_pinterest_media_uploads_media_ref_token",
        "pinterest_media_uploads",
        ["media_ref_token"],
    )
    op.create_index(
        "ix_pinterest_media_uploads_pinterest_media_id",
        "pinterest_media_uploads",
        ["pinterest_media_id"],
    )
    op.create_index(
        "ix_pinterest_media_uploads_upload_state", "pinterest_media_uploads", ["upload_state"]
    )
    op.create_index(
        "ix_pin_media_org_created",
        "pinterest_media_uploads",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 5. pinterest_pins
    op.create_table(
        "pinterest_pins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("board_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("media_upload_id", sa.Uuid(), nullable=True),
        sa.Column("pinterest_pin_id", sa.String(length=128), nullable=True),
        sa.Column("remote_board_id", sa.String(length=128), nullable=False),
        sa.Column("board_section_id", sa.String(length=128), nullable=True),
        sa.Column("title", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("link_url", sa.String(length=2048), nullable=True),
        sa.Column("alt_text", sa.String(length=500), nullable=True),
        sa.Column("dominant_color", sa.String(length=16), nullable=True),
        sa.Column(
            "media_source_type", sa.String(length=32), nullable=False, server_default="image_url"
        ),
        sa.Column("media_url", sa.String(length=1500), nullable=True),
        sa.Column(
            "carousel_items_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("cover_image_url", sa.String(length=1500), nullable=True),
        sa.Column("cover_image_key_frame_time_ms", sa.Integer(), nullable=True),
        sa.Column("pin_url", sa.String(length=1000), nullable=True),
        sa.Column("lifecycle_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column(
            "is_trial_restricted", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "pin_metrics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
        sa.Column(
            "provider_response",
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["board_db_id"], ["pinterest_boards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["media_upload_id"], ["pinterest_media_uploads.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pinterest_pins_organization_id", "pinterest_pins", ["organization_id"])
    op.create_index(
        "ix_pinterest_pins_pinterest_account_db_id",
        "pinterest_pins",
        ["pinterest_account_db_id"],
    )
    op.create_index("ix_pinterest_pins_board_db_id", "pinterest_pins", ["board_db_id"])
    op.create_index("ix_pinterest_pins_business_id", "pinterest_pins", ["business_id"])
    op.create_index("ix_pinterest_pins_location_id", "pinterest_pins", ["location_id"])
    op.create_index("ix_pinterest_pins_media_upload_id", "pinterest_pins", ["media_upload_id"])
    op.create_index("ix_pinterest_pins_pinterest_pin_id", "pinterest_pins", ["pinterest_pin_id"])
    op.create_index("ix_pinterest_pins_remote_board_id", "pinterest_pins", ["remote_board_id"])
    op.create_index("ix_pinterest_pins_lifecycle_status", "pinterest_pins", ["lifecycle_status"])
    op.create_index("ix_pinterest_pins_is_deleted", "pinterest_pins", ["is_deleted"])
    op.create_index(
        "ix_pin_pins_status_sched", "pinterest_pins", ["lifecycle_status", "scheduled_at"]
    )
    op.create_index(
        "ix_pin_pins_org_idempotency", "pinterest_pins", ["organization_id", "idempotency_key"]
    )
    op.create_index(
        "ix_pin_pins_org_created",
        "pinterest_pins",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 6. pinterest_analytics_records
    op.create_table(
        "pinterest_analytics_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("board_db_id", sa.Uuid(), nullable=True),
        sa.Column("pin_db_id", sa.Uuid(), nullable=True),
        sa.Column("pinterest_pin_id", sa.String(length=128), nullable=True),
        sa.Column("report_scope", sa.String(length=32), nullable=False, server_default="ACCOUNT"),
        sa.Column("date_key", sa.String(length=32), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pin_clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("outbound_clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("saves", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("engagement", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("engagement_rate", sa.Float(), nullable=True),
        sa.Column("save_rate", sa.Float(), nullable=True),
        sa.Column("pin_click_rate", sa.Float(), nullable=True),
        sa.Column("outbound_click_rate", sa.Float(), nullable=True),
        sa.Column("video_mrc_views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("video_avg_watch_time", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("video_v50_watch_time", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quartile_95_percent_view", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "unavailable_metrics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["board_db_id"], ["pinterest_boards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["pin_db_id"], ["pinterest_pins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_pinterest_analytics_records_organization_id",
        "pinterest_analytics_records",
        ["organization_id"],
    )
    op.create_index(
        "ix_pinterest_analytics_records_pinterest_account_db_id",
        "pinterest_analytics_records",
        ["pinterest_account_db_id"],
    )
    op.create_index(
        "ix_pinterest_analytics_records_board_db_id",
        "pinterest_analytics_records",
        ["board_db_id"],
    )
    op.create_index(
        "ix_pinterest_analytics_records_pin_db_id", "pinterest_analytics_records", ["pin_db_id"]
    )
    op.create_index(
        "ix_pinterest_analytics_records_pinterest_pin_id",
        "pinterest_analytics_records",
        ["pinterest_pin_id"],
    )
    op.create_index(
        "ix_pin_analytics_lookup",
        "pinterest_analytics_records",
        [
            "organization_id",
            "pinterest_account_db_id",
            "report_scope",
            "period_start",
            "period_end",
        ],
    )
    op.create_index(
        "ix_pin_analytics_org_created",
        "pinterest_analytics_records",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. pinterest_sync_checkpoints
    op.create_table(
        "pinterest_sync_checkpoints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("bookmark_token", sa.String(length=500), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "pinterest_account_db_id",
            "resource_type",
            name="uq_pin_sync_cp_org_acct_res",
        ),
    )
    op.create_index(
        "ix_pinterest_sync_checkpoints_organization_id",
        "pinterest_sync_checkpoints",
        ["organization_id"],
    )
    op.create_index(
        "ix_pinterest_sync_checkpoints_pinterest_account_db_id",
        "pinterest_sync_checkpoints",
        ["pinterest_account_db_id"],
    )
    op.create_index(
        "ix_pin_sync_cp_org_created",
        "pinterest_sync_checkpoints",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 8. pinterest_sync_logs
    op.create_table(
        "pinterest_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("pinterest_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("sync_type", sa.String(length=64), nullable=False),
        sa.Column(
            "rate_limit_category", sa.String(length=32), nullable=False, server_default="org_read"
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCEEDED"),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("api_calls_made", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("rate_limit_remaining", sa.Integer(), nullable=True),
        sa.Column("cursor_value", sa.String(length=500), nullable=True),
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
            ["pinterest_account_db_id"], ["pinterest_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_pinterest_sync_logs_organization_id", "pinterest_sync_logs", ["organization_id"]
    )
    op.create_index(
        "ix_pinterest_sync_logs_pinterest_account_db_id",
        "pinterest_sync_logs",
        ["pinterest_account_db_id"],
    )
    op.create_index(
        "ix_pin_sync_logs_org_created",
        "pinterest_sync_logs",
        ["organization_id", sa.text("created_at DESC")],
    )

    for table_name in PINTEREST_RLS_TABLES:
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
    for table_name in reversed(PINTEREST_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("pinterest_sync_logs")
    op.drop_table("pinterest_sync_checkpoints")
    op.drop_table("pinterest_analytics_records")
    op.drop_table("pinterest_pins")
    op.drop_table("pinterest_media_uploads")
    op.drop_table("pinterest_boards")
    op.drop_table("pinterest_business_mappings")
    op.drop_table("pinterest_accounts")
