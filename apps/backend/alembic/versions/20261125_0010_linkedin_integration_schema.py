"""LinkedIn Professional & Organization Integration Schema & PostgreSQL RLS

Revision ID: 20261125_0010
Revises: 20261125_0009
Create Date: 2026-11-25 15:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0010"
down_revision: str | None = "20261125_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LINKEDIN_RLS_TABLES = (
    "linkedin_member_profiles",
    "linkedin_organizations",
    "linkedin_business_mappings",
    "linkedin_posts",
    "linkedin_comments",
    "linkedin_analytics_snapshots",
    "linkedin_sync_logs",
)


def upgrade() -> None:
    # 1. linkedin_member_profiles
    op.create_table(
        "linkedin_member_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("person_urn", sa.String(length=128), nullable=False),
        sa.Column("member_sub", sa.String(length=128), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("headline", sa.String(length=500), nullable=True),
        sa.Column("vanity_name", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("profile_image_url", sa.String(length=1000), nullable=True),
        sa.Column(
            "granted_scopes_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "can_publish_member_posts",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "can_read_member_analytics",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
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
        sa.UniqueConstraint("connection_id", "person_urn", name="uq_li_member_conn_urn"),
    )
    op.create_index(
        "ix_linkedin_member_profiles_organization_id",
        "linkedin_member_profiles",
        ["organization_id"],
    )
    op.create_index(
        "ix_linkedin_member_profiles_connection_id",
        "linkedin_member_profiles",
        ["connection_id"],
    )
    op.create_index(
        "ix_linkedin_member_profiles_external_account_id",
        "linkedin_member_profiles",
        ["external_account_id"],
    )
    op.create_index(
        "ix_linkedin_member_profiles_person_urn",
        "linkedin_member_profiles",
        ["person_urn"],
    )
    op.create_index(
        "ix_li_members_org_created",
        "linkedin_member_profiles",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 2. linkedin_organizations
    op.create_table(
        "linkedin_organizations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("organization_urn", sa.String(length=128), nullable=False),
        sa.Column("linkedin_org_id", sa.String(length=64), nullable=False),
        sa.Column("localized_name", sa.String(length=255), nullable=False),
        sa.Column("vanity_name", sa.String(length=255), nullable=True),
        sa.Column("website_url", sa.String(length=500), nullable=True),
        sa.Column("logo_url", sa.String(length=1000), nullable=True),
        sa.Column(
            "acl_roles_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("acl_state", sa.String(length=32), nullable=False, server_default="APPROVED"),
        sa.Column(
            "can_publish_org_posts",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "can_moderate_org_comments",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "can_read_org_analytics",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("followers_count", sa.Integer(), nullable=True),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="900"),
        sa.Column(
            "webhook_subscribed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("api_tier", sa.String(length=32), nullable=False, server_default="DEVELOPMENT"),
        sa.Column("sync_cursor", sa.String(length=255), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.UniqueConstraint("connection_id", "organization_urn", name="uq_li_org_conn_urn"),
    )
    op.create_index(
        "ix_linkedin_organizations_organization_id",
        "linkedin_organizations",
        ["organization_id"],
    )
    op.create_index(
        "ix_linkedin_organizations_connection_id",
        "linkedin_organizations",
        ["connection_id"],
    )
    op.create_index(
        "ix_linkedin_organizations_external_account_id",
        "linkedin_organizations",
        ["external_account_id"],
    )
    op.create_index(
        "ix_linkedin_organizations_organization_urn",
        "linkedin_organizations",
        ["organization_urn"],
    )
    op.create_index(
        "ix_linkedin_organizations_linkedin_org_id",
        "linkedin_organizations",
        ["linkedin_org_id"],
    )
    op.create_index(
        "ix_li_orgs_org_created",
        "linkedin_organizations",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 3. linkedin_business_mappings
    op.create_table(
        "linkedin_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column(
            "target_type", sa.String(length=32), nullable=False, server_default="ORGANIZATION"
        ),
        sa.Column("linkedin_organization_db_id", sa.Uuid(), nullable=True),
        sa.Column("linkedin_member_profile_db_id", sa.Uuid(), nullable=True),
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
            ["linkedin_organization_db_id"], ["linkedin_organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["linkedin_member_profile_db_id"],
            ["linkedin_member_profiles.id"],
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
        "ix_linkedin_business_mappings_organization_id",
        "linkedin_business_mappings",
        ["organization_id"],
    )
    op.create_index(
        "ix_linkedin_business_mappings_business_id",
        "linkedin_business_mappings",
        ["business_id"],
    )
    op.create_index(
        "ix_linkedin_business_mappings_location_id",
        "linkedin_business_mappings",
        ["location_id"],
    )
    op.create_index(
        "ix_linkedin_business_mappings_li_org_db_id",
        "linkedin_business_mappings",
        ["linkedin_organization_db_id"],
    )
    op.create_index(
        "ix_linkedin_business_mappings_li_member_db_id",
        "linkedin_business_mappings",
        ["linkedin_member_profile_db_id"],
    )
    op.create_index(
        "ix_linkedin_business_mappings_integration_mapping_id",
        "linkedin_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_linkedin_business_mappings_created_by_user_id",
        "linkedin_business_mappings",
        ["created_by_user_id"],
    )
    op.create_index(
        "ix_li_mappings_org_created",
        "linkedin_business_mappings",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 4. linkedin_posts
    op.create_table(
        "linkedin_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column(
            "target_type", sa.String(length=32), nullable=False, server_default="ORGANIZATION"
        ),
        sa.Column("author_urn", sa.String(length=128), nullable=False),
        sa.Column("linkedin_organization_db_id", sa.Uuid(), nullable=True),
        sa.Column("linkedin_member_profile_db_id", sa.Uuid(), nullable=True),
        sa.Column("content_format", sa.String(length=32), nullable=False, server_default="TEXT"),
        sa.Column("commentary", sa.Text(), nullable=False, server_default=""),
        sa.Column("visibility", sa.String(length=32), nullable=False, server_default="PUBLIC"),
        sa.Column("article_url", sa.Text(), nullable=True),
        sa.Column("article_title", sa.String(length=500), nullable=True),
        sa.Column("article_description", sa.Text(), nullable=True),
        sa.Column("article_thumbnail_urn", sa.String(length=255), nullable=True),
        sa.Column(
            "media_items_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "poll_options_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "uploaded_asset_urns_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("workflow_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("external_post_urn", sa.String(length=255), nullable=True),
        sa.Column("permalink", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["linkedin_organization_db_id"], ["linkedin_organizations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["linkedin_member_profile_db_id"],
            ["linkedin_member_profiles.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_li_post_org_idem"),
    )
    op.create_index("ix_linkedin_posts_organization_id", "linkedin_posts", ["organization_id"])
    op.create_index("ix_linkedin_posts_business_id", "linkedin_posts", ["business_id"])
    op.create_index("ix_linkedin_posts_location_id", "linkedin_posts", ["location_id"])
    op.create_index("ix_linkedin_posts_author_urn", "linkedin_posts", ["author_urn"])
    op.create_index(
        "ix_linkedin_posts_li_org_db_id",
        "linkedin_posts",
        ["linkedin_organization_db_id"],
    )
    op.create_index(
        "ix_linkedin_posts_li_member_db_id",
        "linkedin_posts",
        ["linkedin_member_profile_db_id"],
    )
    op.create_index("ix_linkedin_posts_workflow_status", "linkedin_posts", ["workflow_status"])
    op.create_index("ix_linkedin_posts_external_post_urn", "linkedin_posts", ["external_post_urn"])
    op.create_index(
        "ix_linkedin_posts_approved_by_user_id",
        "linkedin_posts",
        ["approved_by_user_id"],
    )
    op.create_index(
        "ix_linkedin_posts_created_by_user_id",
        "linkedin_posts",
        ["created_by_user_id"],
    )
    op.create_index(
        "ix_li_posts_org_sched",
        "linkedin_posts",
        ["organization_id", "workflow_status", "scheduled_for"],
    )
    op.create_index(
        "ix_li_posts_org_created",
        "linkedin_posts",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 5. linkedin_comments
    op.create_table(
        "linkedin_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("linkedin_organization_db_id", sa.Uuid(), nullable=True),
        sa.Column("linkedin_post_db_id", sa.Uuid(), nullable=True),
        sa.Column("target_post_urn", sa.String(length=255), nullable=False),
        sa.Column("external_comment_urn", sa.String(length=255), nullable=False),
        sa.Column("parent_comment_urn", sa.String(length=255), nullable=True),
        sa.Column("actor_urn", sa.String(length=128), nullable=True),
        sa.Column("author_name", sa.String(length=255), nullable=False),
        sa.Column("message_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("likes_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "reactions_summary_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "moderation_status", sa.String(length=32), nullable=False, server_default="ACTIVE"
        ),
        sa.Column("replied_text", sa.Text(), nullable=True),
        sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replied_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "comment_created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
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
        sa.ForeignKeyConstraint(
            ["linkedin_organization_db_id"], ["linkedin_organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["linkedin_post_db_id"], ["linkedin_posts.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["replied_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "external_comment_urn", name="uq_li_comment_org_urn"
        ),
    )
    op.create_index(
        "ix_linkedin_comments_organization_id", "linkedin_comments", ["organization_id"]
    )
    op.create_index(
        "ix_linkedin_comments_li_org_db_id",
        "linkedin_comments",
        ["linkedin_organization_db_id"],
    )
    op.create_index(
        "ix_linkedin_comments_li_post_db_id", "linkedin_comments", ["linkedin_post_db_id"]
    )
    op.create_index(
        "ix_linkedin_comments_target_post_urn", "linkedin_comments", ["target_post_urn"]
    )
    op.create_index(
        "ix_linkedin_comments_external_comment_urn",
        "linkedin_comments",
        ["external_comment_urn"],
    )
    op.create_index(
        "ix_linkedin_comments_replied_by_user_id",
        "linkedin_comments",
        ["replied_by_user_id"],
    )
    op.create_index(
        "ix_li_comments_org_created",
        "linkedin_comments",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 6. linkedin_analytics_snapshots
    op.create_table(
        "linkedin_analytics_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column(
            "target_type", sa.String(length=32), nullable=False, server_default="ORGANIZATION"
        ),
        sa.Column("linkedin_organization_db_id", sa.Uuid(), nullable=True),
        sa.Column("linkedin_member_profile_db_id", sa.Uuid(), nullable=True),
        sa.Column("target_urn", sa.String(length=128), nullable=False),
        sa.Column("post_urn", sa.String(length=255), nullable=True),
        sa.Column(
            "metric_scope", sa.String(length=64), nullable=False, server_default="SHARE_STATS"
        ),
        sa.Column("period_type", sa.String(length=32), nullable=False, server_default="DAY"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unique_impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("likes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comments_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("shares", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("engagement_rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("followers_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("followers_gained", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("page_views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unique_visitors", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "demographics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "raw_metrics",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "captured_at",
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
            ["linkedin_organization_db_id"], ["linkedin_organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["linkedin_member_profile_db_id"],
            ["linkedin_member_profiles.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_linkedin_analytics_snapshots_organization_id",
        "linkedin_analytics_snapshots",
        ["organization_id"],
    )
    op.create_index(
        "ix_linkedin_analytics_snapshots_li_org_db_id",
        "linkedin_analytics_snapshots",
        ["linkedin_organization_db_id"],
    )
    op.create_index(
        "ix_linkedin_analytics_snapshots_li_member_db_id",
        "linkedin_analytics_snapshots",
        ["linkedin_member_profile_db_id"],
    )
    op.create_index(
        "ix_linkedin_analytics_snapshots_target_urn",
        "linkedin_analytics_snapshots",
        ["target_urn"],
    )
    op.create_index(
        "ix_li_analytics_org_created",
        "linkedin_analytics_snapshots",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. linkedin_sync_logs
    op.create_table(
        "linkedin_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("sync_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCEEDED"),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rate_limit_remaining", sa.Integer(), nullable=True),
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
    op.create_index(
        "ix_linkedin_sync_logs_organization_id", "linkedin_sync_logs", ["organization_id"]
    )
    op.create_index("ix_linkedin_sync_logs_connection_id", "linkedin_sync_logs", ["connection_id"])
    op.create_index(
        "ix_li_sync_logs_org_created",
        "linkedin_sync_logs",
        ["organization_id", sa.text("created_at DESC")],
    )

    # Enable & Force Row-Level Security on all LinkedIn tenant-scoped tables
    for table_name in LINKEDIN_RLS_TABLES:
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
    for table_name in reversed(LINKEDIN_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("linkedin_sync_logs")
    op.drop_table("linkedin_analytics_snapshots")
    op.drop_table("linkedin_comments")
    op.drop_table("linkedin_posts")
    op.drop_table("linkedin_business_mappings")
    op.drop_table("linkedin_organizations")
    op.drop_table("linkedin_member_profiles")
