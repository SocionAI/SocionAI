"""YouTube Data API v3 & Analytics API v2 Integration Schema + PostgreSQL RLS

Revision ID: 20261125_0012
Revises: 20261125_0011
Create Date: 2026-11-27 14:55:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0012"
down_revision: str | None = "20261125_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

YOUTUBE_RLS_TABLES = (
    "youtube_channels",
    "youtube_business_mappings",
    "youtube_upload_sessions",
    "youtube_videos",
    "youtube_playlists",
    "youtube_playlist_items",
    "youtube_comments",
    "youtube_analytics_records",
    "youtube_sync_checkpoints",
    "youtube_sync_logs",
)


def upgrade() -> None:
    # 1. youtube_channels
    op.create_table(
        "youtube_channels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("external_account_id", sa.Uuid(), nullable=True),
        sa.Column("google_account_sub", sa.String(length=128), nullable=True),
        sa.Column("google_email", sa.String(length=255), nullable=True),
        sa.Column("google_name", sa.String(length=255), nullable=True),
        sa.Column("channel_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("custom_url", sa.String(length=255), nullable=True),
        sa.Column(
            "thumbnails_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("country", sa.String(length=16), nullable=True),
        sa.Column("default_language", sa.String(length=32), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uploads_playlist_id", sa.String(length=128), nullable=True),
        sa.Column("privacy_status", sa.String(length=32), nullable=True),
        sa.Column(
            "is_linked_brand_account",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_verified_for_custom_thumbnails",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("subscriber_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("video_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("view_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "hidden_subscriber_count",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "statistics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "granted_scopes_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("sync_interval_seconds", sa.Integer(), nullable=False, server_default="900"),
        sa.Column(
            "websub_subscribed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("websub_lease_seconds", sa.Integer(), nullable=True),
        sa.Column("websub_expires_at", sa.DateTime(timezone=True), nullable=True),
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
            "channel_id",
            name="uq_yt_channels_org_conn_chan",
        ),
    )
    op.create_index("ix_youtube_channels_organization_id", "youtube_channels", ["organization_id"])
    op.create_index("ix_youtube_channels_connection_id", "youtube_channels", ["connection_id"])
    op.create_index(
        "ix_youtube_channels_external_account_id", "youtube_channels", ["external_account_id"]
    )
    op.create_index("ix_youtube_channels_channel_id", "youtube_channels", ["channel_id"])
    op.create_index("ix_youtube_channels_is_deleted", "youtube_channels", ["is_deleted"])
    op.create_index(
        "ix_yt_channels_org_created",
        "youtube_channels",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 2. youtube_business_mappings
    op.create_table(
        "youtube_business_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["integration_mapping_id"],
            ["business_integration_mappings.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_youtube_business_mappings_organization_id",
        "youtube_business_mappings",
        ["organization_id"],
    )
    op.create_index(
        "ix_youtube_business_mappings_business_id", "youtube_business_mappings", ["business_id"]
    )
    op.create_index(
        "ix_youtube_business_mappings_location_id", "youtube_business_mappings", ["location_id"]
    )
    op.create_index(
        "ix_youtube_business_mappings_channel_db_id",
        "youtube_business_mappings",
        ["channel_db_id"],
    )
    op.create_index(
        "ix_youtube_business_mappings_integration_mapping_id",
        "youtube_business_mappings",
        ["integration_mapping_id"],
    )
    op.create_index(
        "ix_yt_biz_map_org_created",
        "youtube_business_mappings",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 3. youtube_upload_sessions
    op.create_table(
        "youtube_upload_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
        sa.Column("media_ref_token", sa.String(length=64), nullable=False),
        sa.Column("s3_key", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=1500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=True),
        sa.Column("resumable_session_uri_encrypted", sa.Text(), nullable=True),
        sa.Column("bytes_uploaded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_size_bytes", sa.Integer(), nullable=False, server_default="262144"),
        sa.Column("upload_state", sa.String(length=32), nullable=False, server_default="PRESIGNED"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("media_ref_token", name="uq_yt_upload_sessions_media_ref"),
    )
    op.create_index(
        "ix_youtube_upload_sessions_organization_id",
        "youtube_upload_sessions",
        ["organization_id"],
    )
    op.create_index(
        "ix_youtube_upload_sessions_channel_db_id", "youtube_upload_sessions", ["channel_db_id"]
    )
    op.create_index(
        "ix_youtube_upload_sessions_media_ref_token",
        "youtube_upload_sessions",
        ["media_ref_token"],
    )
    op.create_index(
        "ix_youtube_upload_sessions_upload_state", "youtube_upload_sessions", ["upload_state"]
    )
    op.create_index(
        "ix_yt_upload_sess_org_created",
        "youtube_upload_sessions",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 4. youtube_videos
    op.create_table(
        "youtube_videos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("upload_session_id", sa.Uuid(), nullable=True),
        sa.Column("youtube_video_id", sa.String(length=64), nullable=True),
        sa.Column("watch_url", sa.String(length=500), nullable=True),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "tags_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("category_id", sa.String(length=32), nullable=False, server_default="22"),
        sa.Column("default_language", sa.String(length=32), nullable=True),
        sa.Column("made_for_kids", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "requested_privacy_status",
            sa.String(length=32),
            nullable=False,
            server_default="private",
        ),
        sa.Column("privacy_status", sa.String(length=32), nullable=False, server_default="private"),
        sa.Column("lifecycle_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "use_native_publish_at", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("upload_progress_pct", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "processing_status", sa.String(length=32), nullable=False, server_default="PENDING"
        ),
        sa.Column(
            "processing_progress_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "is_short_candidate", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("aspect_ratio", sa.String(length=16), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("thumbnail_s3_key", sa.String(length=500), nullable=True),
        sa.Column(
            "thumbnail_uploaded", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("thumbnail_url", sa.String(length=1000), nullable=True),
        sa.Column(
            "caption_tracks_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "statistics_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("celery_task_id", sa.String(length=128), nullable=True),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["upload_session_id"], ["youtube_upload_sessions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_youtube_videos_organization_id", "youtube_videos", ["organization_id"])
    op.create_index("ix_youtube_videos_channel_db_id", "youtube_videos", ["channel_db_id"])
    op.create_index("ix_youtube_videos_business_id", "youtube_videos", ["business_id"])
    op.create_index("ix_youtube_videos_location_id", "youtube_videos", ["location_id"])
    op.create_index("ix_youtube_videos_upload_session_id", "youtube_videos", ["upload_session_id"])
    op.create_index("ix_youtube_videos_youtube_video_id", "youtube_videos", ["youtube_video_id"])
    op.create_index("ix_youtube_videos_lifecycle_status", "youtube_videos", ["lifecycle_status"])
    op.create_index("ix_youtube_videos_is_deleted", "youtube_videos", ["is_deleted"])
    op.create_index(
        "ix_yt_videos_status_sched", "youtube_videos", ["lifecycle_status", "scheduled_at"]
    )
    op.create_index(
        "ix_yt_videos_org_idempotency", "youtube_videos", ["organization_id", "idempotency_key"]
    )
    op.create_index(
        "ix_yt_videos_org_created",
        "youtube_videos",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 5. youtube_playlists
    op.create_table(
        "youtube_playlists",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
        sa.Column("youtube_playlist_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("privacy_status", sa.String(length=32), nullable=False, server_default="public"),
        sa.Column("item_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("thumbnail_url", sa.String(length=1000), nullable=True),
        sa.Column("default_language", sa.String(length=32), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "channel_db_id",
            "youtube_playlist_id",
            name="uq_yt_playlists_org_chan_plid",
        ),
    )
    op.create_index(
        "ix_youtube_playlists_organization_id", "youtube_playlists", ["organization_id"]
    )
    op.create_index("ix_youtube_playlists_channel_db_id", "youtube_playlists", ["channel_db_id"])
    op.create_index(
        "ix_youtube_playlists_youtube_playlist_id", "youtube_playlists", ["youtube_playlist_id"]
    )
    op.create_index("ix_youtube_playlists_is_deleted", "youtube_playlists", ["is_deleted"])
    op.create_index(
        "ix_yt_playlists_org_created",
        "youtube_playlists",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 6. youtube_playlist_items
    op.create_table(
        "youtube_playlist_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("playlist_db_id", sa.Uuid(), nullable=False),
        sa.Column("video_db_id", sa.Uuid(), nullable=True),
        sa.Column("youtube_playlist_item_id", sa.String(length=128), nullable=False),
        sa.Column("youtube_video_id", sa.String(length=64), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["playlist_db_id"], ["youtube_playlists.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["video_db_id"], ["youtube_videos.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "playlist_db_id",
            "youtube_playlist_item_id",
            name="uq_yt_playlist_item_pl_extid",
        ),
    )
    op.create_index(
        "ix_youtube_playlist_items_organization_id", "youtube_playlist_items", ["organization_id"]
    )
    op.create_index(
        "ix_youtube_playlist_items_playlist_db_id", "youtube_playlist_items", ["playlist_db_id"]
    )
    op.create_index(
        "ix_youtube_playlist_items_video_db_id", "youtube_playlist_items", ["video_db_id"]
    )
    op.create_index(
        "ix_youtube_playlist_items_youtube_playlist_item_id",
        "youtube_playlist_items",
        ["youtube_playlist_item_id"],
    )
    op.create_index(
        "ix_youtube_playlist_items_youtube_video_id",
        "youtube_playlist_items",
        ["youtube_video_id"],
    )
    op.create_index(
        "ix_yt_playlist_items_org_created",
        "youtube_playlist_items",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 7. youtube_comments
    op.create_table(
        "youtube_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
        sa.Column("video_db_id", sa.Uuid(), nullable=True),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("youtube_video_id", sa.String(length=64), nullable=False),
        sa.Column("youtube_comment_id", sa.String(length=128), nullable=False),
        sa.Column("youtube_thread_id", sa.String(length=128), nullable=True),
        sa.Column("parent_comment_id", sa.String(length=128), nullable=True),
        sa.Column("is_top_level", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("author_display_name", sa.String(length=255), nullable=False),
        sa.Column("author_channel_id", sa.String(length=128), nullable=True),
        sa.Column("author_profile_image_url", sa.String(length=1000), nullable=True),
        sa.Column("text_display", sa.Text(), nullable=False),
        sa.Column("text_original", sa.Text(), nullable=False),
        sa.Column("like_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reply_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "moderation_status", sa.String(length=32), nullable=False, server_default="published"
        ),
        sa.Column("can_reply", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("published_at_remote", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at_remote", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_replied_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("last_replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ai_suggested_reply", sa.Text(), nullable=True),
        sa.Column(
            "raw_payload",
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["video_db_id"], ["youtube_videos.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["last_replied_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "channel_db_id",
            "youtube_comment_id",
            name="uq_yt_comments_org_chan_cid",
        ),
    )
    op.create_index("ix_youtube_comments_organization_id", "youtube_comments", ["organization_id"])
    op.create_index("ix_youtube_comments_channel_db_id", "youtube_comments", ["channel_db_id"])
    op.create_index("ix_youtube_comments_video_db_id", "youtube_comments", ["video_db_id"])
    op.create_index("ix_youtube_comments_business_id", "youtube_comments", ["business_id"])
    op.create_index(
        "ix_youtube_comments_youtube_video_id", "youtube_comments", ["youtube_video_id"]
    )
    op.create_index(
        "ix_youtube_comments_youtube_comment_id", "youtube_comments", ["youtube_comment_id"]
    )
    op.create_index(
        "ix_youtube_comments_youtube_thread_id", "youtube_comments", ["youtube_thread_id"]
    )
    op.create_index(
        "ix_youtube_comments_parent_comment_id", "youtube_comments", ["parent_comment_id"]
    )
    op.create_index(
        "ix_youtube_comments_moderation_status", "youtube_comments", ["moderation_status"]
    )
    op.create_index("ix_youtube_comments_is_deleted", "youtube_comments", ["is_deleted"])
    op.create_index(
        "ix_yt_comments_org_created",
        "youtube_comments",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 8. youtube_analytics_records
    op.create_table(
        "youtube_analytics_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
        sa.Column("video_db_id", sa.Uuid(), nullable=True),
        sa.Column("youtube_video_id", sa.String(length=64), nullable=True),
        sa.Column("report_scope", sa.String(length=32), nullable=False, server_default="CHANNEL"),
        sa.Column("dimension_type", sa.String(length=32), nullable=False, server_default="day"),
        sa.Column("dimension_value", sa.String(length=128), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_minutes_watched", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("average_view_duration", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("average_view_percentage", sa.Float(), nullable=True),
        sa.Column("subscribers_gained", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("subscribers_lost", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("likes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dislikes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("shares", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("videos_added_to_playlists", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "videos_removed_from_playlists", sa.Integer(), nullable=False, server_default="0"
        ),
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
        sa.Column("data_latency_hours", sa.Integer(), nullable=False, server_default="72"),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["video_db_id"], ["youtube_videos.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_youtube_analytics_records_organization_id",
        "youtube_analytics_records",
        ["organization_id"],
    )
    op.create_index(
        "ix_youtube_analytics_records_channel_db_id",
        "youtube_analytics_records",
        ["channel_db_id"],
    )
    op.create_index(
        "ix_youtube_analytics_records_video_db_id", "youtube_analytics_records", ["video_db_id"]
    )
    op.create_index(
        "ix_youtube_analytics_records_youtube_video_id",
        "youtube_analytics_records",
        ["youtube_video_id"],
    )
    op.create_index(
        "ix_yt_analytics_lookup",
        "youtube_analytics_records",
        ["organization_id", "channel_db_id", "report_scope", "period_start", "period_end"],
    )
    op.create_index(
        "ix_yt_analytics_org_created",
        "youtube_analytics_records",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 9. youtube_sync_checkpoints
    op.create_table(
        "youtube_sync_checkpoints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("cursor_token", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "channel_db_id",
            "resource_type",
            name="uq_yt_sync_cp_org_chan_res",
        ),
    )
    op.create_index(
        "ix_youtube_sync_checkpoints_organization_id",
        "youtube_sync_checkpoints",
        ["organization_id"],
    )
    op.create_index(
        "ix_youtube_sync_checkpoints_channel_db_id",
        "youtube_sync_checkpoints",
        ["channel_db_id"],
    )
    op.create_index(
        "ix_yt_sync_cp_org_created",
        "youtube_sync_checkpoints",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 10. youtube_sync_logs
    op.create_table(
        "youtube_sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("channel_db_id", sa.Uuid(), nullable=True),
        sa.Column("sync_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCESS"),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quota_units_consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("upload_calls_consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("api_calls_made", sa.Integer(), nullable=False, server_default="0"),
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
        sa.ForeignKeyConstraint(["channel_db_id"], ["youtube_channels.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_youtube_sync_logs_organization_id", "youtube_sync_logs", ["organization_id"]
    )
    op.create_index("ix_youtube_sync_logs_channel_db_id", "youtube_sync_logs", ["channel_db_id"])
    op.create_index(
        "ix_yt_sync_logs_org_created",
        "youtube_sync_logs",
        ["organization_id", sa.text("created_at DESC")],
    )

    # Enable & Force Row-Level Security on all 10 YouTube tenant-scoped tables
    for table_name in YOUTUBE_RLS_TABLES:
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
    for table_name in reversed(YOUTUBE_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("youtube_sync_logs")
    op.drop_table("youtube_sync_checkpoints")
    op.drop_table("youtube_analytics_records")
    op.drop_table("youtube_comments")
    op.drop_table("youtube_playlist_items")
    op.drop_table("youtube_playlists")
    op.drop_table("youtube_videos")
    op.drop_table("youtube_upload_sessions")
    op.drop_table("youtube_business_mappings")
    op.drop_table("youtube_channels")
