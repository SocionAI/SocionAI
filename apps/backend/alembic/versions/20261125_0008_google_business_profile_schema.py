"""Google Business Profile Domain Tables & PostgreSQL RLS Schema

Revision ID: 20261125_0008
Revises: 20261125_0007
Create Date: 2026-11-25 08:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0008"
down_revision: str | None = "20261125_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GBP_RLS_TABLES = (
    "google_business_accounts",
    "google_business_locations",
    "google_business_location_mappings",
    "google_business_reviews",
    "google_business_posts",
    "google_business_media",
    "google_business_sync_logs",
)


def upgrade() -> None:
    # 1. google_business_accounts
    op.create_table(
        "google_business_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("google_account_name", sa.String(length=255), nullable=False),
        sa.Column("account_number", sa.String(length=128), nullable=True),
        sa.Column("account_name", sa.String(length=255), nullable=False),
        sa.Column("account_type", sa.String(length=64), nullable=False, server_default="PERSONAL"),
        sa.Column("role", sa.String(length=64), nullable=True),
        sa.Column("verification_state", sa.String(length=64), nullable=True),
        sa.Column("vetted_state", sa.String(length=64), nullable=True),
        sa.Column("permission_level", sa.String(length=64), nullable=True),
        sa.Column("primary_owner", sa.String(length=255), nullable=True),
        sa.Column(
            "raw_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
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
        sa.UniqueConstraint(
            "connection_id", "google_account_name", name="uq_gbp_conn_account_name"
        ),
    )
    op.create_index(
        "ix_gbp_accounts_organization_id", "google_business_accounts", ["organization_id"]
    )
    op.create_index("ix_gbp_accounts_connection_id", "google_business_accounts", ["connection_id"])
    op.create_index(
        "ix_gbp_accounts_external_account_id", "google_business_accounts", ["external_account_id"]
    )
    op.create_index(
        "ix_gbp_accounts_google_account_name", "google_business_accounts", ["google_account_name"]
    )
    op.create_index(
        "ix_gbp_accounts_org_created",
        "google_business_accounts",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 2. google_business_locations
    op.create_table(
        "google_business_locations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("gbp_account_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("google_location_name", sa.String(length=255), nullable=False),
        sa.Column("google_v4_location_path", sa.String(length=255), nullable=True),
        sa.Column("place_id", sa.String(length=255), nullable=True),
        sa.Column("store_code", sa.String(length=100), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("language_code", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("primary_phone", sa.String(length=64), nullable=True),
        sa.Column(
            "additional_phones",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("website_uri", sa.String(length=1000), nullable=True),
        sa.Column("profile_description", sa.Text(), nullable=True),
        sa.Column(
            "address_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "latlng_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "regular_hours_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "special_hours_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "categories_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "service_items_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "attributes_payload",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("maps_uri", sa.String(length=1000), nullable=True),
        sa.Column("new_review_uri", sa.String(length=1000), nullable=True),
        sa.Column(
            "verification_status", sa.String(length=64), nullable=False, server_default="UNVERIFIED"
        ),
        sa.Column(
            "voice_of_merchant_state",
            sa.String(length=64),
            nullable=False,
            server_default="UNKNOWN",
        ),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_suspended", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("can_modify_info", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("can_reply_reviews", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("can_publish_posts", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("has_pending_edits", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "raw_snapshot",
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
            ["gbp_account_id"], ["google_business_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["external_account_id"], ["external_accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "connection_id", "google_location_name", name="uq_gbp_conn_location_name"
        ),
    )
    op.create_index(
        "ix_gbp_locations_organization_id", "google_business_locations", ["organization_id"]
    )
    op.create_index(
        "ix_gbp_locations_connection_id", "google_business_locations", ["connection_id"]
    )
    op.create_index(
        "ix_gbp_locations_gbp_account_id", "google_business_locations", ["gbp_account_id"]
    )
    op.create_index(
        "ix_gbp_locations_external_account_id", "google_business_locations", ["external_account_id"]
    )
    op.create_index(
        "ix_gbp_locations_google_location_name",
        "google_business_locations",
        ["google_location_name"],
    )
    op.create_index("ix_gbp_locations_place_id", "google_business_locations", ["place_id"])
    op.create_index(
        "ix_gbp_locations_verification_status",
        "google_business_locations",
        ["verification_status"],
    )
    op.create_index("ix_gbp_locations_is_verified", "google_business_locations", ["is_verified"])
    op.create_index("ix_gbp_locations_is_suspended", "google_business_locations", ["is_suspended"])
    op.create_index(
        "ix_gbp_locations_org_created",
        "google_business_locations",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 3. google_business_location_mappings
    op.create_table(
        "google_business_location_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("gbp_location_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("business_integration_mapping_id", sa.Uuid(), nullable=True),
        sa.Column("mapped_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "sync_direction", sa.String(length=40), nullable=False, server_default="BIDIRECTIONAL"
        ),
        sa.Column(
            "conflict_policy", sa.String(length=40), nullable=False, server_default="MANUAL_REVIEW"
        ),
        sa.Column("auto_sync_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("unmapped_at", sa.DateTime(timezone=True), nullable=True),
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
            ["gbp_location_id"], ["google_business_locations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["business_integration_mapping_id"],
            ["business_integration_mappings.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["mapped_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gbp_map_organization_id", "google_business_location_mappings", ["organization_id"]
    )
    op.create_index(
        "ix_gbp_map_gbp_location_id", "google_business_location_mappings", ["gbp_location_id"]
    )
    op.create_index("ix_gbp_map_business_id", "google_business_location_mappings", ["business_id"])
    op.create_index("ix_gbp_map_location_id", "google_business_location_mappings", ["location_id"])
    op.create_index(
        "ix_gbp_map_bim_id",
        "google_business_location_mappings",
        ["business_integration_mapping_id"],
    )
    op.create_index("ix_gbp_map_is_active", "google_business_location_mappings", ["is_active"])
    op.create_index(
        "ix_gbp_map_org_created",
        "google_business_location_mappings",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "uq_active_gbp_location_mapping",
        "google_business_location_mappings",
        ["gbp_location_id"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    # 4. google_business_reviews
    op.create_table(
        "google_business_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("gbp_location_id", sa.Uuid(), nullable=False),
        sa.Column("google_review_name", sa.String(length=500), nullable=False),
        sa.Column("review_id", sa.String(length=255), nullable=False),
        sa.Column("reviewer_display_name", sa.String(length=255), nullable=True),
        sa.Column("reviewer_profile_photo_url", sa.String(length=1000), nullable=True),
        sa.Column("is_anonymous", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("star_rating", sa.String(length=16), nullable=False),
        sa.Column("numeric_rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("review_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reply_comment", sa.Text(), nullable=True),
        sa.Column("reply_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reply_author_user_id", sa.Uuid(), nullable=True),
        sa.Column("has_reply", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("reply_status", sa.String(length=32), nullable=False, server_default="UNREPLIED"),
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
        sa.CheckConstraint(
            "numeric_rating >= 1 AND numeric_rating <= 5", name="ck_gbp_review_rating_1_5"
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["gbp_location_id"], ["google_business_locations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["reply_author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("gbp_location_id", "review_id", name="uq_gbp_location_review_id"),
    )
    op.create_index(
        "ix_gbp_reviews_organization_id", "google_business_reviews", ["organization_id"]
    )
    op.create_index(
        "ix_gbp_reviews_gbp_location_id", "google_business_reviews", ["gbp_location_id"]
    )
    op.create_index("ix_gbp_reviews_review_id", "google_business_reviews", ["review_id"])
    op.create_index(
        "ix_gbp_reviews_review_created_at", "google_business_reviews", ["review_created_at"]
    )
    op.create_index("ix_gbp_reviews_has_reply", "google_business_reviews", ["has_reply"])
    op.create_index("ix_gbp_reviews_reply_status", "google_business_reviews", ["reply_status"])
    op.create_index(
        "ix_gbp_reviews_org_created",
        "google_business_reviews",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 5. google_business_posts
    op.create_table(
        "google_business_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("gbp_location_id", sa.Uuid(), nullable=False),
        sa.Column("local_post_name", sa.String(length=500), nullable=True),
        sa.Column("remote_post_id", sa.String(length=255), nullable=True),
        sa.Column("topic_type", sa.String(length=32), nullable=False, server_default="STANDARD"),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("language_code", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("call_to_action", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("event_payload", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("offer_payload", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "media_items",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("search_url", sa.String(length=1000), nullable=True),
        sa.Column("state", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("failure_code", sa.String(length=100), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
            ["gbp_location_id"], ["google_business_locations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_gbp_posts_organization_id", "google_business_posts", ["organization_id"])
    op.create_index("ix_gbp_posts_gbp_location_id", "google_business_posts", ["gbp_location_id"])
    op.create_index("ix_gbp_posts_remote_post_id", "google_business_posts", ["remote_post_id"])
    op.create_index("ix_gbp_posts_scheduled_for", "google_business_posts", ["scheduled_for"])
    op.create_index("ix_gbp_posts_published_at", "google_business_posts", ["published_at"])
    op.create_index("ix_gbp_posts_status", "google_business_posts", ["status"])
    op.create_index("ix_gbp_posts_idempotency_key", "google_business_posts", ["idempotency_key"])
    op.create_index(
        "ix_gbp_posts_org_created",
        "google_business_posts",
        ["organization_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "uq_gbp_post_remote_name",
        "google_business_posts",
        ["gbp_location_id", "local_post_name"],
        unique=True,
        postgresql_where=sa.text("local_post_name IS NOT NULL"),
    )
    op.create_index(
        "uq_gbp_post_org_idempotency",
        "google_business_posts",
        ["organization_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    # 6. google_business_media
    op.create_table(
        "google_business_media",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("gbp_location_id", sa.Uuid(), nullable=False),
        sa.Column("google_media_name", sa.String(length=500), nullable=True),
        sa.Column("media_format", sa.String(length=20), nullable=False, server_default="PHOTO"),
        sa.Column("category", sa.String(length=40), nullable=False, server_default="ADDITIONAL"),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("silo_object_key", sa.String(length=500), nullable=True),
        sa.Column("google_url", sa.String(length=1000), nullable=True),
        sa.Column("thumbnail_url", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
            ["gbp_location_id"], ["google_business_locations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_gbp_media_organization_id", "google_business_media", ["organization_id"])
    op.create_index("ix_gbp_media_gbp_location_id", "google_business_media", ["gbp_location_id"])
    op.create_index("ix_gbp_media_status", "google_business_media", ["status"])
    op.create_index(
        "ix_gbp_media_org_created",
        "google_business_media",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. google_business_sync_logs
    op.create_table(
        "google_business_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("gbp_location_id", sa.Uuid(), nullable=True),
        sa.Column("sync_job_id", sa.Uuid(), nullable=True),
        sa.Column("sync_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("items_discovered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conflicts_detected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column(
            "details",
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
            ["gbp_location_id"], ["google_business_locations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["sync_job_id"], ["sync_jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gbp_synclog_organization_id", "google_business_sync_logs", ["organization_id"]
    )
    op.create_index("ix_gbp_synclog_connection_id", "google_business_sync_logs", ["connection_id"])
    op.create_index(
        "ix_gbp_synclog_gbp_location_id", "google_business_sync_logs", ["gbp_location_id"]
    )
    op.create_index("ix_gbp_synclog_sync_job_id", "google_business_sync_logs", ["sync_job_id"])
    op.create_index("ix_gbp_synclog_status", "google_business_sync_logs", ["status"])
    op.create_index(
        "ix_gbp_synclog_org_created",
        "google_business_sync_logs",
        ["organization_id", sa.text("created_at DESC")],
    )

    # Enable & Force Row-Level Security on all GBP tenant-scoped tables
    for table_name in GBP_RLS_TABLES:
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
    for table_name in reversed(GBP_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("google_business_sync_logs")
    op.drop_table("google_business_media")
    op.execute("DROP INDEX IF EXISTS uq_gbp_post_org_idempotency;")
    op.execute("DROP INDEX IF EXISTS uq_gbp_post_remote_name;")
    op.drop_table("google_business_posts")
    op.drop_table("google_business_reviews")
    op.execute("DROP INDEX IF EXISTS uq_active_gbp_location_mapping;")
    op.drop_table("google_business_location_mappings")
    op.drop_table("google_business_locations")
    op.drop_table("google_business_accounts")
