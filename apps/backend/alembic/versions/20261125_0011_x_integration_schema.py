"""X (Twitter) API v2 Integration Schema, BYOK Columns & PostgreSQL RLS

Revision ID: 20261125_0011
Revises: 20261125_0010
Create Date: 2026-11-27 13:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0011"
down_revision: str | None = "20261125_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

X_RLS_TABLES = (
    "x_accounts",
    "x_business_mappings",
    "x_posts",
    "x_media_assets",
    "x_post_threads",
    "x_mentions_and_replies",
    "x_analytics_snapshots",
    "x_search_monitors",
    "x_sync_logs",
)


def upgrade() -> None:
    # 0. Additive expand-only BYOK credential columns on Prompt 17 OAuth & Connection tables
    op.add_column(
        "oauth_authorization_sessions",
        sa.Column("byok_client_id", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "oauth_authorization_sessions",
        sa.Column("byok_client_secret_encrypted", sa.Text(), nullable=True),
    )
    op.add_column(
        "integration_connections",
        sa.Column(
            "credential_source",
            sa.String(length=30),
            nullable=False,
            server_default="PLATFORM",
        ),
    )
    op.add_column(
        "integration_connections",
        sa.Column("byok_client_id", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "integration_connections",
        sa.Column("byok_client_secret_encrypted", sa.Text(), nullable=True),
    )

    # 1. x_accounts
    op.create_table(
        "x_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("x_user_id", sa.String(length=64), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("profile_image_url", sa.String(length=1000), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("verified_type", sa.String(length=32), nullable=False, server_default="none"),
        sa.Column("is_premium", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("api_tier", sa.String(length=40), nullable=False, server_default="PAY_PER_USE"),
        sa.Column("uses_byok", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="1800"),
        sa.Column(
            "webhooks_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("followers_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("following_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tweet_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("listed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "granted_scopes_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("mentions_since_id", sa.String(length=64), nullable=True),
        sa.Column("tweets_since_id", sa.String(length=64), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_discovered_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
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
            ["connection_id"], ["integration_connections.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["external_account_id"], ["external_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "connection_id",
            "x_user_id",
            name="uq_x_accounts_org_conn_user",
        ),
    )
    op.create_index("ix_x_accounts_organization_id", "x_accounts", ["organization_id"])
    op.create_index("ix_x_accounts_connection_id", "x_accounts", ["connection_id"])
    op.create_index("ix_x_accounts_external_account_id", "x_accounts", ["external_account_id"])
    op.create_index("ix_x_accounts_x_user_id", "x_accounts", ["x_user_id"])
    op.create_index("ix_x_accounts_username", "x_accounts", ["username"])
    op.create_index(
        "ix_x_accounts_org_created", "x_accounts", ["organization_id", sa.text("created_at DESC")]
    )

    # 2. x_business_mappings
    op.create_table(
        "x_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=False),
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
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["integration_mapping_id"],
            ["business_integration_mappings.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_x_business_mappings_organization_id", "x_business_mappings", ["organization_id"]
    )
    op.create_index("ix_x_business_mappings_business_id", "x_business_mappings", ["business_id"])
    op.create_index("ix_x_business_mappings_location_id", "x_business_mappings", ["location_id"])
    op.create_index(
        "ix_x_business_mappings_x_account_db_id", "x_business_mappings", ["x_account_db_id"]
    )
    op.create_index(
        "ix_x_business_mappings_org_created",
        "x_business_mappings",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 3. x_posts
    op.create_table(
        "x_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("post_type", sa.String(length=30), nullable=False, server_default="SINGLE"),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("char_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reply_settings", sa.String(length=32), nullable=True),
        sa.Column("in_reply_to_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("quote_tweet_id", sa.String(length=64), nullable=True),
        sa.Column(
            "media_ids_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_upstream_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("celery_task_id", sa.String(length=128), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_x_posts_organization_id", "x_posts", ["organization_id"])
    op.create_index("ix_x_posts_business_id", "x_posts", ["business_id"])
    op.create_index("ix_x_posts_location_id", "x_posts", ["location_id"])
    op.create_index("ix_x_posts_x_account_db_id", "x_posts", ["x_account_db_id"])
    op.create_index("ix_x_posts_status", "x_posts", ["status"])
    op.create_index("ix_x_posts_external_tweet_id", "x_posts", ["external_tweet_id"])
    op.create_index("ix_x_posts_conversation_id", "x_posts", ["conversation_id"])
    op.create_index("ix_x_posts_is_deleted", "x_posts", ["is_deleted"])
    op.create_index("ix_x_posts_status_sched", "x_posts", ["status", "scheduled_at"])
    op.create_index("ix_x_posts_org_idempotency", "x_posts", ["organization_id", "idempotency_key"])
    op.create_index(
        "ix_x_posts_org_created", "x_posts", ["organization_id", sa.text("created_at DESC")]
    )

    # 4. x_media_assets
    op.create_table(
        "x_media_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("x_post_db_id", sa.Uuid(), nullable=True),
        sa.Column("media_category", sa.String(length=32), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("s3_key", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=1500), nullable=True),
        sa.Column("alt_text", sa.String(length=1000), nullable=True),
        sa.Column("external_media_id", sa.String(length=128), nullable=True),
        sa.Column("media_key", sa.String(length=128), nullable=True),
        sa.Column(
            "processing_state", sa.String(length=32), nullable=False, server_default="PENDING"
        ),
        sa.Column("check_after_secs", sa.Integer(), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
        sa.Column(
            "raw_response",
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
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["x_post_db_id"], ["x_posts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_x_media_assets_organization_id", "x_media_assets", ["organization_id"])
    op.create_index("ix_x_media_assets_x_account_db_id", "x_media_assets", ["x_account_db_id"])
    op.create_index("ix_x_media_assets_x_post_db_id", "x_media_assets", ["x_post_db_id"])
    op.create_index("ix_x_media_assets_external_media_id", "x_media_assets", ["external_media_id"])
    op.create_index(
        "ix_x_media_assets_org_created",
        "x_media_assets",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 5. x_post_threads
    op.create_table(
        "x_post_threads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("x_post_id", sa.Uuid(), nullable=False),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "media_ids_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("in_reply_to_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("external_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_error", sa.String(length=500), nullable=True),
        sa.Column(
            "provider_response",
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
        sa.ForeignKeyConstraint(["x_post_id"], ["x_posts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("x_post_id", "segment_index", name="uq_x_post_threads_post_idx"),
    )
    op.create_index("ix_x_post_threads_organization_id", "x_post_threads", ["organization_id"])
    op.create_index("ix_x_post_threads_x_post_id", "x_post_threads", ["x_post_id"])
    op.create_index("ix_x_post_threads_external_tweet_id", "x_post_threads", ["external_tweet_id"])
    op.create_index(
        "ix_x_post_threads_org_created",
        "x_post_threads",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 6. x_mentions_and_replies
    op.create_table(
        "x_mentions_and_replies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("external_tweet_id", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("in_reply_to_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("item_type", sa.String(length=32), nullable=False, server_default="MENTION"),
        sa.Column("author_x_user_id", sa.String(length=64), nullable=False),
        sa.Column("author_username", sa.String(length=64), nullable=False),
        sa.Column("author_name", sa.String(length=255), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("tweet_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("moderation_status", sa.String(length=32), nullable=False, server_default="OPEN"),
        sa.Column("reply_external_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("reply_text", sa.Text(), nullable=True),
        sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replied_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "liked_by_account", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "reposted_by_account", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "public_metrics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "raw_payload",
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
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["replied_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "x_account_db_id",
            "external_tweet_id",
            name="uq_x_mentions_org_acc_tweet",
        ),
    )
    op.create_index(
        "ix_x_mentions_and_replies_organization_id", "x_mentions_and_replies", ["organization_id"]
    )
    op.create_index(
        "ix_x_mentions_and_replies_x_account_db_id", "x_mentions_and_replies", ["x_account_db_id"]
    )
    op.create_index(
        "ix_x_mentions_and_replies_external_tweet_id",
        "x_mentions_and_replies",
        ["external_tweet_id"],
    )
    op.create_index(
        "ix_x_mentions_and_replies_conversation_id",
        "x_mentions_and_replies",
        ["conversation_id"],
    )
    op.create_index(
        "ix_x_mentions_and_replies_moderation_status",
        "x_mentions_and_replies",
        ["moderation_status"],
    )
    op.create_index(
        "ix_x_mentions_org_created",
        "x_mentions_and_replies",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. x_analytics_snapshots
    op.create_table(
        "x_analytics_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("x_post_db_id", sa.Uuid(), nullable=True),
        sa.Column("snapshot_scope", sa.String(length=32), nullable=False, server_default="ACCOUNT"),
        sa.Column("external_tweet_id", sa.String(length=64), nullable=True),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("followers_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("following_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tweet_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("listed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("likes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("replies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reposts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quotes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bookmarks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("url_link_clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("user_profile_clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "includes_non_public_metrics",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "non_public_window_expired",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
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
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["x_post_db_id"], ["x_posts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_x_analytics_snapshots_organization_id", "x_analytics_snapshots", ["organization_id"]
    )
    op.create_index(
        "ix_x_analytics_snapshots_x_account_db_id", "x_analytics_snapshots", ["x_account_db_id"]
    )
    op.create_index(
        "ix_x_analytics_snapshots_x_post_db_id", "x_analytics_snapshots", ["x_post_db_id"]
    )
    op.create_index(
        "ix_x_analytics_snapshots_external_tweet_id",
        "x_analytics_snapshots",
        ["external_tweet_id"],
    )
    op.create_index(
        "ix_x_analytics_org_created",
        "x_analytics_snapshots",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 8. x_search_monitors
    op.create_table(
        "x_search_monitors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column("query_string", sa.String(length=512), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("since_id", sa.String(length=64), nullable=True),
        sa.Column("max_results_per_run", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("daily_read_budget", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("reads_consumed_today", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("budget_reset_date", sa.String(length=16), nullable=True),
        sa.Column("last_executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_results_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "recent_results_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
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
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_x_search_monitors_organization_id", "x_search_monitors", ["organization_id"]
    )
    op.create_index(
        "ix_x_search_monitors_x_account_db_id", "x_search_monitors", ["x_account_db_id"]
    )
    op.create_index("ix_x_search_monitors_business_id", "x_search_monitors", ["business_id"])
    op.create_index(
        "ix_x_search_monitors_org_created",
        "x_search_monitors",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 9. x_sync_logs
    op.create_table(
        "x_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("x_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("sync_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="SUCCESS"),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("api_calls_made", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_read_units", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cursor_value", sa.String(length=255), nullable=True),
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
        sa.ForeignKeyConstraint(["x_account_db_id"], ["x_accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_x_sync_logs_organization_id", "x_sync_logs", ["organization_id"])
    op.create_index("ix_x_sync_logs_x_account_db_id", "x_sync_logs", ["x_account_db_id"])
    op.create_index(
        "ix_x_sync_logs_org_created", "x_sync_logs", ["organization_id", sa.text("created_at DESC")]
    )

    # Enable & Force Row-Level Security on all X tenant-scoped tables
    for table_name in X_RLS_TABLES:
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
    for table_name in reversed(X_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("x_sync_logs")
    op.drop_table("x_search_monitors")
    op.drop_table("x_analytics_snapshots")
    op.drop_table("x_mentions_and_replies")
    op.drop_table("x_post_threads")
    op.drop_table("x_media_assets")
    op.drop_table("x_posts")
    op.drop_table("x_business_mappings")
    op.drop_table("x_accounts")

    op.drop_column("integration_connections", "byok_client_secret_encrypted")
    op.drop_column("integration_connections", "byok_client_id")
    op.drop_column("integration_connections", "credential_source")
    op.drop_column("oauth_authorization_sessions", "byok_client_secret_encrypted")
    op.drop_column("oauth_authorization_sessions", "byok_client_id")
