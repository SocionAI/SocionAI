"""Enterprise Environment Management, Release Governance & Control Plane Schema

Revision ID: 20261125_0021
Revises: 20261125_0020
Create Date: 2026-11-28 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0021"
down_revision: str | None = "20261125_0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_RLS_TABLES = ("platform_support_tickets",)


def upgrade() -> None:
    # 1. Additive RBAC & AI Platform Admin Vault Columns
    op.add_column("users", sa.Column("platform_role", sa.String(length=48), nullable=True))

    op.add_column("ai_providers", sa.Column("platform_api_key_encrypted", sa.Text(), nullable=True))
    op.add_column(
        "ai_providers", sa.Column("platform_api_key_masked", sa.String(length=64), nullable=True)
    )
    op.add_column(
        "ai_providers", sa.Column("platform_key_version", sa.String(length=20), nullable=True)
    )
    op.add_column(
        "ai_providers",
        sa.Column("default_rate_limit_rpm", sa.Integer(), nullable=False, server_default="60"),
    )
    op.add_column("ai_providers", sa.Column("updated_by_user_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_ai_providers_updated_by",
        "ai_providers",
        "users",
        ["updated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_ai_providers_updated_by", "ai_providers", ["updated_by_user_id"])

    # 2. platform_releases (created first; fk from platform_environments added after)
    op.create_table(
        "platform_releases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("release_tag", sa.String(length=80), nullable=False),
        sa.Column("version", sa.String(length=48), nullable=False),
        sa.Column("commit_sha", sa.String(length=64), nullable=False),
        sa.Column("branch_name", sa.String(length=80), nullable=False),
        sa.Column("source_env", sa.String(length=16), nullable=False, server_default="DEV"),
        sa.Column("target_env", sa.String(length=16), nullable=False, server_default="QA"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("release_notes", sa.Text(), nullable=True),
        sa.Column("changed_files_json", sa.JSON(), nullable=False),
        sa.Column("impacted_modules_json", sa.JSON(), nullable=False),
        sa.Column("impacted_apps_json", sa.JSON(), nullable=False),
        sa.Column("migration_revisions_json", sa.JSON(), nullable=False),
        sa.Column("requires_migration", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "has_destructive_migration_risk", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column("risk_level", sa.String(length=24), nullable=False, server_default="LOW"),
        sa.Column("required_test_suites_json", sa.JSON(), nullable=False),
        sa.Column(
            "deployment_strategy",
            sa.String(length=64),
            nullable=False,
            server_default="ROLLING_STATELESS",
        ),
        sa.Column("rollback_plan", sa.Text(), nullable=False, server_default=""),
        sa.Column("impact_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("release_tag", name="uq_platform_release_tag"),
    )
    op.create_index("ix_platform_releases_tag", "platform_releases", ["release_tag"])
    op.create_index("ix_platform_releases_ver", "platform_releases", ["version"])
    op.create_index("ix_platform_releases_sha", "platform_releases", ["commit_sha"])
    op.create_index("ix_platform_releases_risk", "platform_releases", ["risk_level"])
    op.create_index("ix_platform_releases_status", "platform_releases", ["status"])
    op.create_index("ix_platform_releases_actor", "platform_releases", ["created_by_user_id"])
    op.create_index(
        "ix_platform_release_created", "platform_releases", [sa.text("created_at DESC")]
    )

    # 3. platform_environments
    op.create_table(
        "platform_environments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("env_key", sa.String(length=16), nullable=False),
        sa.Column("environment_mode", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("branch_name", sa.String(length=80), nullable=False),
        sa.Column("api_base_url", sa.String(length=500), nullable=False),
        sa.Column("admin_portal_url", sa.String(length=500), nullable=False),
        sa.Column("customer_portal_url", sa.String(length=500), nullable=False),
        sa.Column(
            "mobile_channel", sa.String(length=64), nullable=False, server_default="development"
        ),
        sa.Column("db_identifier", sa.String(length=120), nullable=False),
        sa.Column("redis_identifier", sa.String(length=120), nullable=False),
        sa.Column("storage_bucket", sa.String(length=160), nullable=False),
        sa.Column("sandbox_mode_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("debug_enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("requires_manual_approval", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_deployment_locked", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("current_release_id", sa.Uuid(), nullable=True),
        sa.Column("current_version", sa.String(length=64), nullable=True),
        sa.Column("current_commit_sha", sa.String(length=64), nullable=True),
        sa.Column("last_deployed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["current_release_id"],
            ["platform_releases.id"],
            name="fk_env_curr_rel",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("env_key", name="uq_platform_env_key"),
    )
    op.create_index("ix_platform_env_key", "platform_environments", ["env_key"])
    op.create_index("ix_platform_env_curr_rel", "platform_environments", ["current_release_id"])
    op.create_index(
        "ix_platform_env_key_created",
        "platform_environments",
        ["env_key", sa.text("created_at DESC")],
    )

    # 4. release_promotion_requests
    op.create_table(
        "release_promotion_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("release_id", sa.Uuid(), nullable=False),
        sa.Column("from_env", sa.String(length=16), nullable=False),
        sa.Column("to_env", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("request_notes", sa.Text(), nullable=True),
        sa.Column("change_ticket_ref", sa.String(length=80), nullable=True),
        sa.Column("requires_dual_approval", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "backup_verified_before_deploy", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column("test_gate_passed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("test_run_ids_json", sa.JSON(), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_decision_notes", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["release_id"], ["platform_releases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_promo_req_rel", "release_promotion_requests", ["release_id"])
    op.create_index("ix_promo_req_to_env", "release_promotion_requests", ["to_env"])
    op.create_index("ix_promo_req_status", "release_promotion_requests", ["status"])
    op.create_index(
        "ix_promo_req_requester", "release_promotion_requests", ["requested_by_user_id"]
    )
    op.create_index("ix_promo_req_reviewer", "release_promotion_requests", ["reviewed_by_user_id"])
    op.create_index(
        "ix_promo_req_rel_created",
        "release_promotion_requests",
        ["release_id", sa.text("created_at DESC")],
    )

    # 5. release_approvals
    op.create_table(
        "release_approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("promotion_request_id", sa.Uuid(), nullable=False),
        sa.Column("release_id", sa.Uuid(), nullable=False),
        sa.Column("target_env", sa.String(length=16), nullable=False),
        sa.Column("approver_user_id", sa.Uuid(), nullable=True),
        sa.Column("approver_role", sa.String(length=48), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("checklist_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["promotion_request_id"], ["release_promotion_requests.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["release_id"], ["platform_releases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approver_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rel_appr_promo", "release_approvals", ["promotion_request_id"])
    op.create_index("ix_rel_appr_rel", "release_approvals", ["release_id"])
    op.create_index("ix_rel_appr_user", "release_approvals", ["approver_user_id"])
    op.create_index(
        "ix_rel_appr_promo_created",
        "release_approvals",
        ["promotion_request_id", sa.text("created_at DESC")],
    )

    # 6. platform_backup_records
    op.create_table(
        "platform_backup_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False),
        sa.Column("backup_label", sa.String(length=120), nullable=False),
        sa.Column("backup_type", sa.String(length=32), nullable=False, server_default="MANUAL"),
        sa.Column("storage_location", sa.String(length=500), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("checksum_sha256", sa.String(length=128), nullable=True),
        sa.Column("alembic_revision", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="CREATED"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("restored_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_backup_env", "platform_backup_records", ["environment_key"])
    op.create_index("ix_backup_status", "platform_backup_records", ["status"])
    op.create_index("ix_backup_actor", "platform_backup_records", ["created_by_user_id"])
    op.create_index(
        "ix_backup_env_created",
        "platform_backup_records",
        ["environment_key", sa.text("created_at DESC")],
    )

    # 7. platform_deployments
    op.create_table(
        "platform_deployments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False),
        sa.Column("release_id", sa.Uuid(), nullable=False),
        sa.Column("promotion_request_id", sa.Uuid(), nullable=True),
        sa.Column(
            "deployment_type", sa.String(length=32), nullable=False, server_default="MANUAL_TRIGGER"
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCEEDED"),
        sa.Column("commit_sha", sa.String(length=64), nullable=False),
        sa.Column("triggered_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "trigger_source", sa.String(length=48), nullable=False, server_default="ADMIN_CONSOLE"
        ),
        sa.Column("pre_deploy_backup_id", sa.Uuid(), nullable=True),
        sa.Column("rollback_from_deployment_id", sa.Uuid(), nullable=True),
        sa.Column("steps_log_json", sa.JSON(), nullable=False),
        sa.Column("external_run_url", sa.String(length=500), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["release_id"], ["platform_releases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["promotion_request_id"], ["release_promotion_requests.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["pre_deploy_backup_id"], ["platform_backup_records.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["rollback_from_deployment_id"], ["platform_deployments.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_deploy_env", "platform_deployments", ["environment_key"])
    op.create_index("ix_deploy_rel", "platform_deployments", ["release_id"])
    op.create_index("ix_deploy_promo", "platform_deployments", ["promotion_request_id"])
    op.create_index("ix_deploy_status", "platform_deployments", ["status"])
    op.create_index("ix_deploy_actor", "platform_deployments", ["triggered_by_user_id"])
    op.create_index("ix_deploy_backup", "platform_deployments", ["pre_deploy_backup_id"])
    op.create_index(
        "ix_deploy_rollback_src", "platform_deployments", ["rollback_from_deployment_id"]
    )
    op.create_index(
        "ix_deploy_env_created",
        "platform_deployments",
        ["environment_key", sa.text("created_at DESC")],
    )

    # 8. platform_test_runs
    op.create_table(
        "platform_test_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False),
        sa.Column("release_id", sa.Uuid(), nullable=True),
        sa.Column("suite_key", sa.String(length=64), nullable=False),
        sa.Column("trigger_type", sa.String(length=32), nullable=False, server_default="MANUAL"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PASSED"),
        sa.Column("total_tests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("passed_tests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_tests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_tests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("commit_sha", sa.String(length=64), nullable=False),
        sa.Column("report_path", sa.String(length=500), nullable=True),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.Column("triggered_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["release_id"], ["platform_releases.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_test_run_env", "platform_test_runs", ["environment_key"])
    op.create_index("ix_test_run_rel", "platform_test_runs", ["release_id"])
    op.create_index("ix_test_run_suite", "platform_test_runs", ["suite_key"])
    op.create_index("ix_test_run_status", "platform_test_runs", ["status"])
    op.create_index("ix_test_run_actor", "platform_test_runs", ["triggered_by_user_id"])
    op.create_index(
        "ix_test_run_env_created",
        "platform_test_runs",
        ["environment_key", sa.text("created_at DESC")],
    )

    # 9. platform_monitoring_alerts
    op.create_table(
        "platform_monitoring_alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False, server_default="WARNING"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("acknowledged_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["acknowledged_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alert_env", "platform_monitoring_alerts", ["environment_key"])
    op.create_index("ix_alert_cat", "platform_monitoring_alerts", ["category"])
    op.create_index("ix_alert_sev", "platform_monitoring_alerts", ["severity"])
    op.create_index("ix_alert_status", "platform_monitoring_alerts", ["status"])
    op.create_index("ix_alert_ack_user", "platform_monitoring_alerts", ["acknowledged_by_user_id"])
    op.create_index("ix_alert_res_user", "platform_monitoring_alerts", ["resolved_by_user_id"])
    op.create_index(
        "ix_alert_env_created",
        "platform_monitoring_alerts",
        ["environment_key", sa.text("created_at DESC")],
    )

    # 10. platform_feature_flags
    op.create_table(
        "platform_feature_flags",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("flag_key", sa.String(length=80), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("rollout_percentage", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("flag_key", "environment_key", name="uq_platform_flag_key_env"),
    )
    op.create_index("ix_flag_key", "platform_feature_flags", ["flag_key"])
    op.create_index("ix_flag_env", "platform_feature_flags", ["environment_key"])
    op.create_index("ix_flag_actor", "platform_feature_flags", ["updated_by_user_id"])

    # 11. platform_support_tickets (Tenant-Scoped + FORCE RLS)
    op.create_table(
        "platform_support_tickets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("ticket_number", sa.String(length=32), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False, server_default="DEV"),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False, server_default="TECHNICAL"),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="NORMAL"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="OPEN"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("diagnostics_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_admin_user_id", sa.Uuid(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_admin_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_number", name="uq_support_ticket_number"),
    )
    op.create_index("ix_support_ticket_org", "platform_support_tickets", ["organization_id"])
    op.create_index("ix_support_ticket_num", "platform_support_tickets", ["ticket_number"])
    op.create_index("ix_support_ticket_status", "platform_support_tickets", ["status"])
    op.create_index("ix_support_ticket_creator", "platform_support_tickets", ["created_by_user_id"])
    op.create_index(
        "ix_support_ticket_assignee", "platform_support_tickets", ["assigned_admin_user_id"]
    )
    op.create_index(
        "ix_support_ticket_org_created",
        "platform_support_tickets",
        ["organization_id", sa.text("created_at DESC")],
    )

    # 12. platform_ops_audit_logs
    op.create_table(
        "platform_ops_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("environment_key", sa.String(length=16), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("actor_role", sa.String(length=48), nullable=True),
        sa.Column("action", sa.String(length=96), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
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
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_platform_audit_env", "platform_ops_audit_logs", ["environment_key"])
    op.create_index("ix_platform_audit_actor", "platform_ops_audit_logs", ["actor_user_id"])
    op.create_index("ix_platform_audit_action", "platform_ops_audit_logs", ["action"])
    op.create_index(
        "ix_platform_audit_env_created",
        "platform_ops_audit_logs",
        ["environment_key", sa.text("created_at DESC")],
    )

    # Enforce PostgreSQL Row-Level Security on tenant-scoped platform_support_tickets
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

    op.drop_table("platform_ops_audit_logs")
    op.drop_table("platform_support_tickets")
    op.drop_table("platform_feature_flags")
    op.drop_table("platform_monitoring_alerts")
    op.drop_table("platform_test_runs")
    op.drop_table("platform_deployments")
    op.drop_table("platform_backup_records")
    op.drop_table("release_approvals")
    op.drop_table("release_promotion_requests")
    op.drop_table("platform_environments")
    op.drop_table("platform_releases")

    op.drop_index("ix_ai_providers_updated_by", table_name="ai_providers")
    op.drop_constraint("fk_ai_providers_updated_by", "ai_providers", type_="foreignkey")
    op.drop_column("ai_providers", "updated_by_user_id")
    op.drop_column("ai_providers", "default_rate_limit_rpm")
    op.drop_column("ai_providers", "platform_key_version")
    op.drop_column("ai_providers", "platform_api_key_masked")
    op.drop_column("ai_providers", "platform_api_key_encrypted")
    op.drop_column("users", "platform_role")
