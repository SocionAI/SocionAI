"""Meta (Facebook & Instagram) Business Integration Schema & PostgreSQL RLS

Revision ID: 20261125_0009
Revises: 20261125_0008
Create Date: 2026-11-25 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0009"
down_revision: str | None = "20261125_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

META_RLS_TABLES = (
    "meta_facebook_pages",
    "meta_instagram_accounts",
    "meta_business_mappings",
    "meta_social_posts",
    "meta_social_post_targets",
    "meta_social_comments",
    "meta_insight_snapshots",
    "meta_sync_logs",
)


def upgrade() -> None:
    # 1. meta_facebook_pages
    op.create_table(
        "meta_facebook_pages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("page_id", sa.String(length=128), nullable=False),
        sa.Column("page_name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=255), nullable=True),
        sa.Column("about", sa.Text(), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column(
            "tasks_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "has_create_content_task",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("has_manage_task", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "has_moderate_task", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("page_access_token_encrypted", sa.Text(), nullable=True),
        sa.Column("token_key_version", sa.String(length=32), nullable=True),
        sa.Column(
            "has_linked_instagram", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("linked_ig_user_id", sa.String(length=128), nullable=True),
        sa.Column(
            "webhook_subscribed", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "webhook_fields_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("profile_image_url", sa.String(length=1000), nullable=True),
        sa.Column("followers_count", sa.Integer(), nullable=True),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("sync_cursor", sa.String(length=255), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_discovered_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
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
        sa.UniqueConstraint("connection_id", "page_id", name="uq_meta_fb_conn_page"),
    )
    op.create_index("ix_meta_fb_pages_organization_id", "meta_facebook_pages", ["organization_id"])
    op.create_index("ix_meta_fb_pages_connection_id", "meta_facebook_pages", ["connection_id"])
    op.create_index(
        "ix_meta_fb_pages_external_account_id", "meta_facebook_pages", ["external_account_id"]
    )
    op.create_index("ix_meta_fb_pages_page_id", "meta_facebook_pages", ["page_id"])
    op.create_index(
        "ix_meta_fb_pages_org_created",
        "meta_facebook_pages",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 2. meta_instagram_accounts
    op.create_table(
        "meta_instagram_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("linked_facebook_page_db_id", sa.Uuid(), nullable=True),
        sa.Column("ig_user_id", sa.String(length=128), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("account_type", sa.String(length=32), nullable=False, server_default="BUSINESS"),
        sa.Column(
            "auth_flow_type",
            sa.String(length=32),
            nullable=False,
            server_default="FACEBOOK_LOGIN",
        ),
        sa.Column("linked_facebook_page_id", sa.String(length=128), nullable=True),
        sa.Column("profile_image_url", sa.String(length=1000), nullable=True),
        sa.Column("biography", sa.Text(), nullable=True),
        sa.Column("followers_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("follows_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("media_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("daily_publish_quota_total", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("daily_publish_quota_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "webhook_subscribed", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("sync_cursor", sa.String(length=255), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_discovered_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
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
        sa.ForeignKeyConstraint(
            ["linked_facebook_page_db_id"], ["meta_facebook_pages.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("connection_id", "ig_user_id", name="uq_meta_ig_conn_user"),
    )
    op.create_index(
        "ix_meta_ig_accounts_organization_id", "meta_instagram_accounts", ["organization_id"]
    )
    op.create_index(
        "ix_meta_ig_accounts_connection_id", "meta_instagram_accounts", ["connection_id"]
    )
    op.create_index(
        "ix_meta_ig_accounts_external_account_id",
        "meta_instagram_accounts",
        ["external_account_id"],
    )
    op.create_index(
        "ix_meta_ig_accounts_linked_fb_db_id",
        "meta_instagram_accounts",
        ["linked_facebook_page_db_id"],
    )
    op.create_index("ix_meta_ig_accounts_ig_user_id", "meta_instagram_accounts", ["ig_user_id"])
    op.create_index(
        "ix_meta_ig_accounts_org_created",
        "meta_instagram_accounts",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 3. meta_business_mappings
    op.create_table(
        "meta_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("facebook_page_db_id", sa.Uuid(), nullable=True),
        sa.Column("instagram_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("integration_mapping_id", sa.Uuid(), nullable=True),
        sa.Column("mapping_fingerprint", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
            ["facebook_page_db_id"], ["meta_facebook_pages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["instagram_account_db_id"], ["meta_instagram_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["external_account_id"], ["external_accounts.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["integration_mapping_id"],
            ["business_integration_mappings.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "mapping_fingerprint",
            name="uq_meta_org_mapping_fingerprint",
        ),
    )
    op.create_index(
        "ix_meta_mappings_organization_id", "meta_business_mappings", ["organization_id"]
    )
    op.create_index("ix_meta_mappings_business_id", "meta_business_mappings", ["business_id"])
    op.create_index("ix_meta_mappings_location_id", "meta_business_mappings", ["location_id"])
    op.create_index("ix_meta_mappings_platform", "meta_business_mappings", ["platform"])
    op.create_index(
        "ix_meta_mappings_facebook_page_db_id", "meta_business_mappings", ["facebook_page_db_id"]
    )
    op.create_index(
        "ix_meta_mappings_instagram_account_db_id",
        "meta_business_mappings",
        ["instagram_account_db_id"],
    )
    op.create_index(
        "ix_meta_mappings_external_account_id", "meta_business_mappings", ["external_account_id"]
    )
    op.create_index(
        "ix_meta_mappings_integration_mapping_id",
        "meta_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_meta_mappings_created_by_user_id", "meta_business_mappings", ["created_by_user_id"]
    )
    op.create_index(
        "ix_meta_mappings_org_created",
        "meta_business_mappings",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 4. meta_social_posts
    op.create_table(
        "meta_social_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("campaign_label", sa.String(length=120), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("caption", sa.Text(), nullable=False, server_default=""),
        sa.Column("link_url", sa.Text(), nullable=True),
        sa.Column(
            "media_items_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "targeting_platforms_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_meta_post_org_idem"),
    )
    op.create_index("ix_meta_posts_organization_id", "meta_social_posts", ["organization_id"])
    op.create_index("ix_meta_posts_business_id", "meta_social_posts", ["business_id"])
    op.create_index("ix_meta_posts_location_id", "meta_social_posts", ["location_id"])
    op.create_index("ix_meta_posts_workflow_status", "meta_social_posts", ["workflow_status"])
    op.create_index("ix_meta_posts_created_by_user_id", "meta_social_posts", ["created_by_user_id"])
    op.create_index(
        "ix_meta_posts_org_sched",
        "meta_social_posts",
        ["organization_id", "workflow_status", "scheduled_for"],
    )
    op.create_index(
        "ix_meta_posts_org_created",
        "meta_social_posts",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 5. meta_social_post_targets
    op.create_table(
        "meta_social_post_targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("social_post_id", sa.Uuid(), nullable=False),
        sa.Column("target_platform", sa.String(length=32), nullable=False),
        sa.Column("facebook_page_db_id", sa.Uuid(), nullable=True),
        sa.Column("instagram_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("destination_media_type", sa.String(length=32), nullable=False),
        sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("ig_container_id", sa.String(length=128), nullable=True),
        sa.Column(
            "ig_child_container_ids_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "ig_container_status",
            sa.String(length=32),
            nullable=False,
            server_default="NOT_APPLICABLE",
        ),
        sa.Column("external_post_id", sa.String(length=255), nullable=True),
        sa.Column("permalink", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["social_post_id"], ["meta_social_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["facebook_page_db_id"], ["meta_facebook_pages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["instagram_account_db_id"], ["meta_instagram_accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_meta_post_targets_organization_id", "meta_social_post_targets", ["organization_id"]
    )
    op.create_index(
        "ix_meta_post_targets_social_post_id", "meta_social_post_targets", ["social_post_id"]
    )
    op.create_index(
        "ix_meta_post_targets_target_platform", "meta_social_post_targets", ["target_platform"]
    )
    op.create_index(
        "ix_meta_post_targets_facebook_page_db_id",
        "meta_social_post_targets",
        ["facebook_page_db_id"],
    )
    op.create_index(
        "ix_meta_post_targets_instagram_account_db_id",
        "meta_social_post_targets",
        ["instagram_account_db_id"],
    )
    op.create_index(
        "ix_meta_post_targets_workflow_status", "meta_social_post_targets", ["workflow_status"]
    )
    op.create_index(
        "ix_meta_post_targets_external_post_id", "meta_social_post_targets", ["external_post_id"]
    )
    op.create_index(
        "ix_meta_post_targets_org_created",
        "meta_social_post_targets",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 6. meta_social_comments
    op.create_table(
        "meta_social_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("facebook_page_db_id", sa.Uuid(), nullable=True),
        sa.Column("instagram_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("external_comment_id", sa.String(length=255), nullable=False),
        sa.Column("external_post_id", sa.String(length=255), nullable=False),
        sa.Column("parent_comment_id", sa.String(length=255), nullable=True),
        sa.Column("author_id", sa.String(length=128), nullable=True),
        sa.Column("author_name", sa.String(length=255), nullable=True),
        sa.Column("author_username", sa.String(length=255), nullable=True),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_hidden", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "is_deleted_remote", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("reply_status", sa.String(length=32), nullable=False, server_default="UNREPLIED"),
        sa.Column("replied_message", sa.Text(), nullable=True),
        sa.Column("external_reply_id", sa.String(length=255), nullable=True),
        sa.Column("replied_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("moderated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("commented_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["facebook_page_db_id"], ["meta_facebook_pages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["instagram_account_db_id"], ["meta_instagram_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["replied_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["moderated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "platform",
            "external_comment_id",
            name="uq_meta_comment_org_plat_ext",
        ),
    )
    op.create_index("ix_meta_comments_organization_id", "meta_social_comments", ["organization_id"])
    op.create_index("ix_meta_comments_platform", "meta_social_comments", ["platform"])
    op.create_index(
        "ix_meta_comments_facebook_page_db_id", "meta_social_comments", ["facebook_page_db_id"]
    )
    op.create_index(
        "ix_meta_comments_instagram_account_db_id",
        "meta_social_comments",
        ["instagram_account_db_id"],
    )
    op.create_index("ix_meta_comments_business_id", "meta_social_comments", ["business_id"])
    op.create_index("ix_meta_comments_location_id", "meta_social_comments", ["location_id"])
    op.create_index(
        "ix_meta_comments_external_comment_id", "meta_social_comments", ["external_comment_id"]
    )
    op.create_index(
        "ix_meta_comments_external_post_id", "meta_social_comments", ["external_post_id"]
    )
    op.create_index(
        "ix_meta_comments_org_created",
        "meta_social_comments",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. meta_insight_snapshots
    op.create_table(
        "meta_insight_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("facebook_page_db_id", sa.Uuid(), nullable=True),
        sa.Column("instagram_account_db_id", sa.Uuid(), nullable=True),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("subject_type", sa.String(length=32), nullable=False),
        sa.Column("external_subject_id", sa.String(length=255), nullable=False),
        sa.Column("metric_name", sa.String(length=128), nullable=False),
        sa.Column("metric_period", sa.String(length=32), nullable=False, server_default="day"),
        sa.Column("snapshot_date_key", sa.String(length=32), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "breakdowns_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("metric_end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("api_availability_note", sa.String(length=255), nullable=True),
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
            ["facebook_page_db_id"], ["meta_facebook_pages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["instagram_account_db_id"], ["meta_instagram_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "platform",
            "external_subject_id",
            "metric_name",
            "metric_period",
            "snapshot_date_key",
            name="uq_meta_insight_bucket",
        ),
    )
    op.create_index(
        "ix_meta_insights_organization_id", "meta_insight_snapshots", ["organization_id"]
    )
    op.create_index("ix_meta_insights_platform", "meta_insight_snapshots", ["platform"])
    op.create_index(
        "ix_meta_insights_facebook_page_db_id", "meta_insight_snapshots", ["facebook_page_db_id"]
    )
    op.create_index(
        "ix_meta_insights_instagram_account_db_id",
        "meta_insight_snapshots",
        ["instagram_account_db_id"],
    )
    op.create_index("ix_meta_insights_business_id", "meta_insight_snapshots", ["business_id"])
    op.create_index(
        "ix_meta_insights_external_subject_id",
        "meta_insight_snapshots",
        ["external_subject_id"],
    )
    op.create_index("ix_meta_insights_metric_name", "meta_insight_snapshots", ["metric_name"])
    op.create_index(
        "ix_meta_insights_org_created",
        "meta_insight_snapshots",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 8. meta_sync_logs
    op.create_table(
        "meta_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=True),
        sa.Column("sync_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCEEDED"),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "details_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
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
            ["connection_id"], ["integration_connections.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meta_sync_logs_organization_id", "meta_sync_logs", ["organization_id"])
    op.create_index("ix_meta_sync_logs_connection_id", "meta_sync_logs", ["connection_id"])
    op.create_index(
        "ix_meta_sync_logs_org_created",
        "meta_sync_logs",
        ["organization_id", sa.text("created_at DESC")],
    )

    # Enable & Force Row-Level Security on all Meta tenant-scoped tables
    for table_name in META_RLS_TABLES:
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
    for table_name in reversed(META_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("meta_sync_logs")
    op.drop_table("meta_insight_snapshots")
    op.drop_table("meta_social_comments")
    op.drop_table("meta_social_post_targets")
    op.drop_table("meta_social_posts")
    op.drop_table("meta_business_mappings")
    op.drop_table("meta_instagram_accounts")
    op.drop_table("meta_facebook_pages")
