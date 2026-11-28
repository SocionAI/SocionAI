"""Content Calendar & Omnichannel Publishing Scheduler Schema + PostgreSQL RLS

Revision ID: 20261125_0018
Revises: 20261125_0017
Create Date: 2026-11-28 06:25:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0018"
down_revision: str | None = "20261125_0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PUBLISHING_TENANT_RLS_TABLES = (
    "publishing_media_assets",
    "content_schedules",
    "publishing_targets",
    "publishing_attempts",
    "publishing_notifications",
    "publishing_audit_logs",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. publishing_media_assets
    op.create_table(
        "publishing_media_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("ai_media_asset_id", sa.Uuid(), nullable=True),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("media_kind", sa.String(length=24), nullable=False, server_default="IMAGE"),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("byte_length", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("aspect_ratio", sa.Float(), nullable=True),
        sa.Column("s3_key", sa.String(length=512), nullable=False),
        sa.Column("media_ref_token", sa.String(length=128), nullable=False),
        sa.Column("upload_state", sa.String(length=24), nullable=False, server_default="PRESIGNED"),
        sa.Column("sha256_checksum", sa.String(length=128), nullable=True),
        sa.Column("is_ai_generated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(
            ["ai_media_asset_id"], ["ai_generated_media_assets.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "media_ref_token", name="uq_pub_media_org_token"),
    )
    op.create_index("ix_pub_media_org_id", "publishing_media_assets", ["organization_id"])
    op.create_index("ix_pub_media_biz_id", "publishing_media_assets", ["business_id"])
    op.create_index("ix_pub_media_loc_id", "publishing_media_assets", ["location_id"])
    op.create_index("ix_pub_media_ai_id", "publishing_media_assets", ["ai_media_asset_id"])
    op.create_index("ix_pub_media_user_id", "publishing_media_assets", ["uploaded_by_user_id"])
    op.create_index("ix_pub_media_ref_token", "publishing_media_assets", ["media_ref_token"])
    op.create_index("ix_pub_media_state", "publishing_media_assets", ["upload_state"])
    _create_org_created_index("ix_pub_media_org_created", "publishing_media_assets")

    # 2. content_schedules
    op.create_table(
        "content_schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("ai_content_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("base_body", sa.Text(), nullable=False, server_default=""),
        sa.Column("link_url", sa.String(length=2048), nullable=True),
        sa.Column("hashtags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("media_asset_ids_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column(
            "content_type", sa.String(length=48), nullable=False, server_default="SOCIAL_POST"
        ),
        sa.Column(
            "content_category", sa.String(length=64), nullable=False, server_default="GENERAL"
        ),
        sa.Column("campaign_label", sa.String(length=120), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("scheduled_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_local_iso", sa.String(length=64), nullable=True),
        sa.Column("is_immediate", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("aggregate_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("source_mode", sa.String(length=32), nullable=False, server_default="MANUAL"),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(
            ["ai_content_id"], ["ai_generated_contents.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reservation_id"], ["usage_reservations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_pub_sched_org_idemp"),
    )
    op.create_index("ix_pub_sched_org_id", "content_schedules", ["organization_id"])
    op.create_index("ix_pub_sched_biz_id", "content_schedules", ["business_id"])
    op.create_index("ix_pub_sched_loc_id", "content_schedules", ["location_id"])
    op.create_index("ix_pub_sched_ai_id", "content_schedules", ["ai_content_id"])
    op.create_index("ix_pub_sched_assigned_id", "content_schedules", ["assigned_user_id"])
    op.create_index("ix_pub_sched_creator_id", "content_schedules", ["created_by_user_id"])
    op.create_index("ix_pub_sched_updater_id", "content_schedules", ["updated_by_user_id"])
    op.create_index("ix_pub_sched_res_id", "content_schedules", ["reservation_id"])
    op.create_index("ix_pub_sched_type", "content_schedules", ["content_type"])
    op.create_index("ix_pub_sched_cat", "content_schedules", ["content_category"])
    op.create_index("ix_pub_sched_camp", "content_schedules", ["campaign_label"])
    op.create_index("ix_pub_sched_status", "content_schedules", ["aggregate_status"])
    op.create_index(
        "ix_pub_sched_org_utc", "content_schedules", ["organization_id", "scheduled_at_utc"]
    )
    _create_org_created_index("ix_pub_sched_org_created", "content_schedules")

    # 3. publishing_targets
    op.create_table(
        "publishing_targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("schedule_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("integration_connection_id", sa.Uuid(), nullable=True),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("external_account_ref_id", sa.String(length=128), nullable=False),
        sa.Column("destination_label", sa.String(length=200), nullable=False),
        sa.Column("account_type", sa.String(length=64), nullable=True),
        sa.Column("platform_variant_payload_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("media_asset_ids_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("warning_flags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("scheduled_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_post_id", sa.String(length=255), nullable=True),
        sa.Column("external_post_url", sa.String(length=1024), nullable=True),
        sa.Column("downstream_entity_type", sa.String(length=64), nullable=True),
        sa.Column("downstream_entity_id", sa.String(length=100), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=80), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("ambiguous_provider_state", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("provider_response_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["schedule_id"], ["content_schedules.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["integration_connection_id"],
            ["integration_connections.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["reservation_id"], ["usage_reservations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pub_target_org_id", "publishing_targets", ["organization_id"])
    op.create_index("ix_pub_target_sched_id", "publishing_targets", ["schedule_id"])
    op.create_index("ix_pub_target_biz_id", "publishing_targets", ["business_id"])
    op.create_index("ix_pub_target_loc_id", "publishing_targets", ["location_id"])
    op.create_index("ix_pub_target_conn_id", "publishing_targets", ["integration_connection_id"])
    op.create_index("ix_pub_target_res_id", "publishing_targets", ["reservation_id"])
    op.create_index("ix_pub_target_prov_key", "publishing_targets", ["provider_key"])
    op.create_index("ix_pub_target_acct_ref", "publishing_targets", ["external_account_ref_id"])
    op.create_index("ix_pub_target_status", "publishing_targets", ["status"])
    op.create_index("ix_pub_target_ext_id", "publishing_targets", ["external_post_id"])
    op.create_index(
        "ix_pub_target_due_scan",
        "publishing_targets",
        ["organization_id", "status", "scheduled_at_utc"],
    )
    _create_org_created_index("ix_pub_target_org_created", "publishing_targets")

    # 4. publishing_attempts
    op.create_table(
        "publishing_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("schedule_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column(
            "execution_mode",
            sa.String(length=32),
            nullable=False,
            server_default="SCHEDULED_WORKER",
        ),
        sa.Column("celery_task_id", sa.String(length=128), nullable=True),
        sa.Column("worker_lock_token", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="RUNNING"),
        sa.Column("request_summary_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("provider_response_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("external_post_id", sa.String(length=255), nullable=True),
        sa.Column("external_post_url", sa.String(length=1024), nullable=True),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_category", sa.String(length=48), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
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
        sa.ForeignKeyConstraint(["target_id"], ["publishing_targets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["schedule_id"], ["content_schedules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pub_attempt_org_id", "publishing_attempts", ["organization_id"])
    op.create_index("ix_pub_attempt_target_id", "publishing_attempts", ["target_id"])
    op.create_index("ix_pub_attempt_sched_id", "publishing_attempts", ["schedule_id"])
    op.create_index("ix_pub_attempt_status", "publishing_attempts", ["status"])
    op.create_index(
        "ix_pub_attempt_target_num", "publishing_attempts", ["target_id", "attempt_number"]
    )
    _create_org_created_index("ix_pub_attempt_org_created", "publishing_attempts")

    # 5. publishing_notifications
    op.create_table(
        "publishing_notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("recipient_user_id", sa.Uuid(), nullable=True),
        sa.Column("schedule_id", sa.Uuid(), nullable=True),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column(
            "notification_type",
            sa.String(length=48),
            nullable=False,
            server_default="POST_PUBLISHED",
        ),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="INFO"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("dedup_key", sa.String(length=160), nullable=True),
        sa.Column(
            "email_delivery_status",
            sa.String(length=32),
            nullable=False,
            server_default="NOT_REQUESTED",
        ),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["recipient_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["schedule_id"], ["content_schedules.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_id"], ["publishing_targets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "dedup_key", name="uq_pub_notif_org_dedup"),
    )
    op.create_index("ix_pub_notif_org_id", "publishing_notifications", ["organization_id"])
    op.create_index("ix_pub_notif_biz_id", "publishing_notifications", ["business_id"])
    op.create_index("ix_pub_notif_user_id", "publishing_notifications", ["recipient_user_id"])
    op.create_index("ix_pub_notif_sched_id", "publishing_notifications", ["schedule_id"])
    op.create_index("ix_pub_notif_target_id", "publishing_notifications", ["target_id"])
    op.create_index("ix_pub_notif_type", "publishing_notifications", ["notification_type"])
    op.create_index("ix_pub_notif_is_read", "publishing_notifications", ["is_read"])
    _create_org_created_index("ix_pub_notif_org_created", "publishing_notifications")

    # 6. publishing_audit_logs
    op.create_table(
        "publishing_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("schedule_id", sa.Uuid(), nullable=True),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=100), nullable=True),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default="INFO"),
        sa.Column("details_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["schedule_id"], ["content_schedules.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_id"], ["publishing_targets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pub_audit_org_id", "publishing_audit_logs", ["organization_id"])
    op.create_index("ix_pub_audit_biz_id", "publishing_audit_logs", ["business_id"])
    op.create_index("ix_pub_audit_loc_id", "publishing_audit_logs", ["location_id"])
    op.create_index("ix_pub_audit_user_id", "publishing_audit_logs", ["actor_user_id"])
    op.create_index("ix_pub_audit_sched_id", "publishing_audit_logs", ["schedule_id"])
    op.create_index("ix_pub_audit_target_id", "publishing_audit_logs", ["target_id"])
    op.create_index("ix_pub_audit_action", "publishing_audit_logs", ["action"])
    _create_org_created_index("ix_pub_audit_org_created", "publishing_audit_logs")

    # Enforce PostgreSQL Row-Level Security across all 6 publishing tenant tables
    for table_name in PUBLISHING_TENANT_RLS_TABLES:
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
    for table_name in reversed(PUBLISHING_TENANT_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("publishing_audit_logs")
    op.drop_table("publishing_notifications")
    op.drop_table("publishing_attempts")
    op.drop_table("publishing_targets")
    op.drop_table("content_schedules")
    op.drop_table("publishing_media_assets")
