"""Content Approval Workflows, Collaborations, Schedule Revisions & RLS Migration

Revision ID: 20261125_0019
Revises: 20261125_0018
Create Date: 2026-11-28 15:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0019"
down_revision: str | None = "20261125_0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APPROVAL_TENANT_RLS_TABLES = (
    "approval_workflows",
    "approval_workflow_versions",
    "approval_workflow_stages",
    "content_schedule_revisions",
    "approval_instances",
    "approval_delegations",
    "approval_tasks",
    "approval_decisions",
    "approval_comments",
    "approval_audit_logs",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. approval_workflows
    op.create_table(
        "approval_workflows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("template_key", sa.String(length=80), nullable=True),
        sa.Column(
            "applicable_content_types_json",
            sa.JSON(),
            nullable=False,
            server_default='["*"]',
        ),
        sa.Column(
            "applicable_platforms_json",
            sa.JSON(),
            nullable=False,
            server_default='["*"]',
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("active_version_id", sa.Uuid(), nullable=True),
        sa.Column("allow_self_approval", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("allow_bulk_approval", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("auto_invalidate_on_edit", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "rejection_behavior",
            sa.String(length=32),
            nullable=False,
            server_default="STOP_WORKFLOW",
        ),
        sa.Column(
            "revision_behavior",
            sa.String(length=32),
            nullable=False,
            server_default="RESET_ALL_STAGES",
        ),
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
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_wf_org_id", "approval_workflows", ["organization_id"])
    op.create_index("ix_appr_wf_biz_id", "approval_workflows", ["business_id"])
    op.create_index("ix_appr_wf_loc_id", "approval_workflows", ["location_id"])
    op.create_index("ix_appr_wf_created_by", "approval_workflows", ["created_by_user_id"])
    op.create_index("ix_appr_wf_updated_by", "approval_workflows", ["updated_by_user_id"])
    op.create_index("ix_appr_wf_active_ver_id", "approval_workflows", ["active_version_id"])
    op.create_index("ix_appr_wf_slug", "approval_workflows", ["slug"])
    op.create_index("ix_appr_wf_is_active", "approval_workflows", ["is_active"])
    op.create_index("ix_appr_wf_is_default", "approval_workflows", ["is_default"])
    op.create_index(
        "ix_appr_wf_org_scope",
        "approval_workflows",
        ["organization_id", "business_id", "location_id", "is_active"],
    )
    _create_org_created_index("ix_appr_wf_org_created", "approval_workflows")

    # 2. approval_workflow_versions
    op.create_table(
        "approval_workflow_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("change_summary", sa.String(length=500), nullable=True),
        sa.Column("definition_snapshot_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default="true"),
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
        sa.ForeignKeyConstraint(["workflow_id"], ["approval_workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_id", "version_number", name="uq_appr_wf_ver_num"),
    )
    op.create_index("ix_appr_wf_ver_org_id", "approval_workflow_versions", ["organization_id"])
    op.create_index("ix_appr_wf_ver_wf_id", "approval_workflow_versions", ["workflow_id"])
    op.create_index("ix_appr_wf_ver_user_id", "approval_workflow_versions", ["created_by_user_id"])
    _create_org_created_index("ix_appr_wf_ver_org_created", "approval_workflow_versions")

    op.create_foreign_key(
        "fk_approval_workflows_active_version",
        "approval_workflows",
        "approval_workflow_versions",
        ["active_version_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 3. approval_workflow_stages
    op.create_table(
        "approval_workflow_stages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_version_id", sa.Uuid(), nullable=False),
        sa.Column("mandatory_final_approver_user_id", sa.Uuid(), nullable=True),
        sa.Column("stage_order", sa.Integer(), nullable=False),
        sa.Column("stage_key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("stage_type", sa.String(length=32), nullable=False, server_default="SEQUENTIAL"),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "approval_rule", sa.String(length=32), nullable=False, server_default="ALL_REVIEWERS"
        ),
        sa.Column("required_approvals_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("condition_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("reviewer_targets_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("sla_hours", sa.Integer(), nullable=True),
        sa.Column("reminder_hours_before_due", sa.Integer(), nullable=True),
        sa.Column("allow_delegation", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("allow_reassignment", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("allow_bulk", sa.Boolean(), nullable=False, server_default="true"),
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
        sa.ForeignKeyConstraint(["workflow_id"], ["approval_workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workflow_version_id"], ["approval_workflow_versions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["mandatory_final_approver_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_version_id", "stage_order", name="uq_appr_stage_ver_order"),
    )
    op.create_index("ix_appr_stage_org_id", "approval_workflow_stages", ["organization_id"])
    op.create_index("ix_appr_stage_wf_id", "approval_workflow_stages", ["workflow_id"])
    op.create_index("ix_appr_stage_wf_ver_id", "approval_workflow_stages", ["workflow_version_id"])
    op.create_index(
        "ix_appr_stage_final_user_id",
        "approval_workflow_stages",
        ["mandatory_final_approver_user_id"],
    )
    _create_org_created_index("ix_appr_stage_org_created", "approval_workflow_stages")

    # 4. content_schedule_revisions
    op.create_table(
        "content_schedule_revisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("schedule_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("edit_action", sa.String(length=48), nullable=False, server_default="CREATED"),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("base_body", sa.Text(), nullable=False, server_default=""),
        sa.Column("link_url", sa.String(length=2048), nullable=True),
        sa.Column("hashtags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("media_asset_ids_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("targets_snapshot_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("ai_content_version_number", sa.Integer(), nullable=True),
        sa.Column("content_snapshot_hash", sa.String(length=128), nullable=False),
        sa.Column("change_summary", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("schedule_id", "revision_number", name="uq_pub_sched_rev_num"),
    )
    op.create_index("ix_sched_rev_org_id", "content_schedule_revisions", ["organization_id"])
    op.create_index("ix_sched_rev_sched_id", "content_schedule_revisions", ["schedule_id"])
    op.create_index("ix_sched_rev_user_id", "content_schedule_revisions", ["created_by_user_id"])
    _create_org_created_index("ix_sched_rev_org_created", "content_schedule_revisions")

    # 5. approval_instances
    op.create_table(
        "approval_instances",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_version_id", sa.Uuid(), nullable=False),
        sa.Column("content_schedule_id", sa.Uuid(), nullable=True),
        sa.Column("ai_content_id", sa.Uuid(), nullable=True),
        sa.Column("submitted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "target_type",
            sa.String(length=32),
            nullable=False,
            server_default="CONTENT_SCHEDULE",
        ),
        sa.Column("channel_provider_key", sa.String(length=48), nullable=True),
        sa.Column("channel_entity_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("submitted_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("approved_version_number", sa.Integer(), nullable=True),
        sa.Column("content_snapshot_hash", sa.String(length=128), nullable=False),
        sa.Column("content_snapshot_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "status", sa.String(length=32), nullable=False, server_default="PENDING_APPROVAL"
        ),
        sa.Column("current_stage_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("total_stages", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="NORMAL"),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("invalidated_reason", sa.String(length=500), nullable=True),
        sa.Column("submission_notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["workflow_id"], ["approval_workflows.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["workflow_version_id"], ["approval_workflow_versions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["content_schedule_id"], ["content_schedules.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["ai_content_id"], ["ai_generated_contents.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_inst_org_id", "approval_instances", ["organization_id"])
    op.create_index("ix_appr_inst_biz_id", "approval_instances", ["business_id"])
    op.create_index("ix_appr_inst_loc_id", "approval_instances", ["location_id"])
    op.create_index("ix_appr_inst_wf_id", "approval_instances", ["workflow_id"])
    op.create_index("ix_appr_inst_wf_ver_id", "approval_instances", ["workflow_version_id"])
    op.create_index("ix_appr_inst_sched_id", "approval_instances", ["content_schedule_id"])
    op.create_index("ix_appr_inst_ai_id", "approval_instances", ["ai_content_id"])
    op.create_index("ix_appr_inst_sub_user_id", "approval_instances", ["submitted_by_user_id"])
    op.create_index("ix_appr_inst_target_type", "approval_instances", ["target_type"])
    op.create_index("ix_appr_inst_ch_prov", "approval_instances", ["channel_provider_key"])
    op.create_index("ix_appr_inst_ch_ent", "approval_instances", ["channel_entity_id"])
    op.create_index("ix_appr_inst_status", "approval_instances", ["status"])
    op.create_index("ix_appr_inst_due_at", "approval_instances", ["due_at"])
    op.create_index("ix_appr_inst_org_status", "approval_instances", ["organization_id", "status"])
    _create_org_created_index("ix_appr_inst_org_created", "approval_instances")

    # 6. approval_delegations
    op.create_table(
        "approval_delegations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("delegator_user_id", sa.Uuid(), nullable=False),
        sa.Column("delegate_user_id", sa.Uuid(), nullable=False),
        sa.Column("authorized_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
        sa.Column("allow_subdelegation", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("reason", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["workflow_id"], ["approval_workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["delegator_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["delegate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["authorized_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_del_org_id", "approval_delegations", ["organization_id"])
    op.create_index("ix_appr_del_biz_id", "approval_delegations", ["business_id"])
    op.create_index("ix_appr_del_wf_id", "approval_delegations", ["workflow_id"])
    op.create_index("ix_appr_del_delegator", "approval_delegations", ["delegator_user_id"])
    op.create_index("ix_appr_del_delegate", "approval_delegations", ["delegate_user_id"])
    op.create_index("ix_appr_del_auth_by", "approval_delegations", ["authorized_by_user_id"])
    op.create_index("ix_appr_del_status", "approval_delegations", ["status"])
    op.create_index(
        "ix_appr_del_active_lookup",
        "approval_delegations",
        ["organization_id", "delegator_user_id", "status"],
    )
    _create_org_created_index("ix_appr_del_org_created", "approval_delegations")

    # 7. approval_tasks
    op.create_table(
        "approval_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("instance_id", sa.Uuid(), nullable=False),
        sa.Column("stage_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_team_id", sa.Uuid(), nullable=True),
        sa.Column("original_assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("delegated_to_user_id", sa.Uuid(), nullable=True),
        sa.Column("delegation_id", sa.Uuid(), nullable=True),
        sa.Column("acted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reassigned_from_task_id", sa.Uuid(), nullable=True),
        sa.Column("stage_order", sa.Integer(), nullable=False),
        sa.Column("stage_key", sa.String(length=64), nullable=False),
        sa.Column("stage_name", sa.String(length=160), nullable=False),
        sa.Column("assignment_type", sa.String(length=32), nullable=False, server_default="USER"),
        sa.Column("assigned_role", sa.String(length=64), nullable=True),
        sa.Column("is_optional_reviewer", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_mandatory_final", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminder_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("overdue_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_comment", sa.Text(), nullable=True),
        sa.Column("content_version_number", sa.Integer(), nullable=False, server_default="1"),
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
        sa.ForeignKeyConstraint(["instance_id"], ["approval_instances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stage_id"], ["approval_workflow_stages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_team_id"], ["teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["original_assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["delegated_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["delegation_id"], ["approval_delegations.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["acted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["reassigned_from_task_id"], ["approval_tasks.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_task_org_id", "approval_tasks", ["organization_id"])
    op.create_index("ix_appr_task_biz_id", "approval_tasks", ["business_id"])
    op.create_index("ix_appr_task_loc_id", "approval_tasks", ["location_id"])
    op.create_index("ix_appr_task_inst_id", "approval_tasks", ["instance_id"])
    op.create_index("ix_appr_task_stage_id", "approval_tasks", ["stage_id"])
    op.create_index("ix_appr_task_ass_user", "approval_tasks", ["assigned_user_id"])
    op.create_index("ix_appr_task_ass_team", "approval_tasks", ["assigned_team_id"])
    op.create_index("ix_appr_task_orig_user", "approval_tasks", ["original_assigned_user_id"])
    op.create_index("ix_appr_task_del_user", "approval_tasks", ["delegated_to_user_id"])
    op.create_index("ix_appr_task_del_id", "approval_tasks", ["delegation_id"])
    op.create_index("ix_appr_task_acted_user", "approval_tasks", ["acted_by_user_id"])
    op.create_index("ix_appr_task_reass_from", "approval_tasks", ["reassigned_from_task_id"])
    op.create_index("ix_appr_task_status", "approval_tasks", ["status"])
    op.create_index("ix_appr_task_due_at", "approval_tasks", ["due_at"])
    op.create_index(
        "ix_appr_task_inbox", "approval_tasks", ["organization_id", "assigned_user_id", "status"]
    )
    op.create_index("ix_appr_task_due", "approval_tasks", ["organization_id", "status", "due_at"])
    _create_org_created_index("ix_appr_task_org_created", "approval_tasks")

    # 8. approval_decisions
    op.create_table(
        "approval_decisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("instance_id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("on_behalf_of_user_id", sa.Uuid(), nullable=True),
        sa.Column("delegation_id", sa.Uuid(), nullable=True),
        sa.Column("stage_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("stage_key", sa.String(length=64), nullable=False, server_default="stage_1"),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("content_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("snapshot_hash", sa.String(length=128), nullable=False, server_default=""),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["instance_id"], ["approval_instances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["approval_tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["on_behalf_of_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["delegation_id"], ["approval_delegations.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_dec_org_id", "approval_decisions", ["organization_id"])
    op.create_index("ix_appr_dec_biz_id", "approval_decisions", ["business_id"])
    op.create_index("ix_appr_dec_loc_id", "approval_decisions", ["location_id"])
    op.create_index("ix_appr_dec_inst_id", "approval_decisions", ["instance_id"])
    op.create_index("ix_appr_dec_task_id", "approval_decisions", ["task_id"])
    op.create_index("ix_appr_dec_actor", "approval_decisions", ["actor_user_id"])
    op.create_index("ix_appr_dec_behalf", "approval_decisions", ["on_behalf_of_user_id"])
    op.create_index("ix_appr_dec_del_id", "approval_decisions", ["delegation_id"])
    op.create_index("ix_appr_dec_action", "approval_decisions", ["action"])
    _create_org_created_index("ix_appr_dec_org_created", "approval_decisions")

    # 9. approval_comments
    op.create_table(
        "approval_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("instance_id", sa.Uuid(), nullable=True),
        sa.Column("content_schedule_id", sa.Uuid(), nullable=True),
        sa.Column("ai_content_id", sa.Uuid(), nullable=True),
        sa.Column("parent_comment_id", sa.Uuid(), nullable=True),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("comment_type", sa.String(length=24), nullable=False, server_default="GENERAL"),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("mentions_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("content_version_number", sa.Integer(), nullable=True),
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("edit_history_json", sa.JSON(), nullable=False, server_default="[]"),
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
        sa.ForeignKeyConstraint(["instance_id"], ["approval_instances.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["content_schedule_id"], ["content_schedules.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["ai_content_id"], ["ai_generated_contents.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["parent_comment_id"], ["approval_comments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_cmt_org_id", "approval_comments", ["organization_id"])
    op.create_index("ix_appr_cmt_biz_id", "approval_comments", ["business_id"])
    op.create_index("ix_appr_cmt_loc_id", "approval_comments", ["location_id"])
    op.create_index("ix_appr_cmt_inst_id", "approval_comments", ["instance_id"])
    op.create_index("ix_appr_cmt_sched_id", "approval_comments", ["content_schedule_id"])
    op.create_index("ix_appr_cmt_ai_id", "approval_comments", ["ai_content_id"])
    op.create_index("ix_appr_cmt_parent_id", "approval_comments", ["parent_comment_id"])
    op.create_index("ix_appr_cmt_author", "approval_comments", ["author_user_id"])
    op.create_index("ix_appr_cmt_resolved_by", "approval_comments", ["resolved_by_user_id"])
    op.create_index("ix_appr_cmt_type", "approval_comments", ["comment_type"])
    op.create_index("ix_appr_cmt_resolved", "approval_comments", ["is_resolved"])
    _create_org_created_index("ix_appr_cmt_org_created", "approval_comments")

    # 10. approval_audit_logs
    op.create_table(
        "approval_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("instance_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["instance_id"], ["approval_instances.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["approval_workflows.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appr_audit_org_id", "approval_audit_logs", ["organization_id"])
    op.create_index("ix_appr_audit_biz_id", "approval_audit_logs", ["business_id"])
    op.create_index("ix_appr_audit_loc_id", "approval_audit_logs", ["location_id"])
    op.create_index("ix_appr_audit_actor", "approval_audit_logs", ["actor_user_id"])
    op.create_index("ix_appr_audit_inst", "approval_audit_logs", ["instance_id"])
    op.create_index("ix_appr_audit_wf", "approval_audit_logs", ["workflow_id"])
    op.create_index("ix_appr_audit_action", "approval_audit_logs", ["action"])
    _create_org_created_index("ix_appr_audit_org_created", "approval_audit_logs")

    # Additive approval linkage columns on existing publishing & AI studio tables
    op.add_column(
        "content_schedules",
        sa.Column("current_version_number", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "content_schedules",
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="NONE"),
    )
    op.add_column(
        "content_schedules",
        sa.Column("active_approval_instance_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "content_schedules",
        sa.Column("approved_version_number", sa.Integer(), nullable=True),
    )
    op.add_column(
        "content_schedules",
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "content_schedules",
        sa.Column("reserved_publish_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_content_schedules_active_approval_instance",
        "content_schedules",
        "approval_instances",
        ["active_approval_instance_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_pub_sched_approval_status", "content_schedules", ["approval_status"])
    op.create_index(
        "ix_pub_sched_active_appr_inst", "content_schedules", ["active_approval_instance_id"]
    )

    op.add_column(
        "ai_generated_contents",
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="NONE"),
    )
    op.add_column(
        "ai_generated_contents",
        sa.Column("active_approval_instance_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "ai_generated_contents",
        sa.Column("approved_version_number", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_ai_contents_active_approval_instance",
        "ai_generated_contents",
        "approval_instances",
        ["active_approval_instance_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_ai_content_approval_status", "ai_generated_contents", ["approval_status"])
    op.create_index(
        "ix_ai_content_active_appr_inst",
        "ai_generated_contents",
        ["active_approval_instance_id"],
    )

    op.add_column(
        "publishing_notifications",
        sa.Column("approval_instance_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "publishing_notifications",
        sa.Column("comment_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_pub_notif_approval_instance",
        "publishing_notifications",
        "approval_instances",
        ["approval_instance_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_pub_notif_approval_comment",
        "publishing_notifications",
        "approval_comments",
        ["comment_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_pub_notif_appr_inst_id", "publishing_notifications", ["approval_instance_id"]
    )
    op.create_index("ix_pub_notif_comment_id", "publishing_notifications", ["comment_id"])

    op.add_column(
        "publishing_audit_logs",
        sa.Column("approval_instance_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "publishing_audit_logs",
        sa.Column("comment_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_pub_audit_approval_instance",
        "publishing_audit_logs",
        "approval_instances",
        ["approval_instance_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_pub_audit_approval_comment",
        "publishing_audit_logs",
        "approval_comments",
        ["comment_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_pub_audit_appr_inst_id", "publishing_audit_logs", ["approval_instance_id"])
    op.create_index("ix_pub_audit_comment_id", "publishing_audit_logs", ["comment_id"])

    # Enforce PostgreSQL Row-Level Security across all 10 approval tenant tables
    for table_name in APPROVAL_TENANT_RLS_TABLES:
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
    for table_name in reversed(APPROVAL_TENANT_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_index("ix_pub_audit_comment_id", table_name="publishing_audit_logs")
    op.drop_index("ix_pub_audit_appr_inst_id", table_name="publishing_audit_logs")
    op.drop_constraint("fk_pub_audit_approval_comment", "publishing_audit_logs", type_="foreignkey")
    op.drop_constraint(
        "fk_pub_audit_approval_instance", "publishing_audit_logs", type_="foreignkey"
    )
    op.drop_column("publishing_audit_logs", "comment_id")
    op.drop_column("publishing_audit_logs", "approval_instance_id")

    op.drop_index("ix_pub_notif_comment_id", table_name="publishing_notifications")
    op.drop_index("ix_pub_notif_appr_inst_id", table_name="publishing_notifications")
    op.drop_constraint(
        "fk_pub_notif_approval_comment", "publishing_notifications", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_pub_notif_approval_instance", "publishing_notifications", type_="foreignkey"
    )
    op.drop_column("publishing_notifications", "comment_id")
    op.drop_column("publishing_notifications", "approval_instance_id")

    op.drop_index("ix_ai_content_active_appr_inst", table_name="ai_generated_contents")
    op.drop_index("ix_ai_content_approval_status", table_name="ai_generated_contents")
    op.drop_constraint(
        "fk_ai_contents_active_approval_instance", "ai_generated_contents", type_="foreignkey"
    )
    op.drop_column("ai_generated_contents", "approved_version_number")
    op.drop_column("ai_generated_contents", "active_approval_instance_id")
    op.drop_column("ai_generated_contents", "approval_status")

    op.drop_index("ix_pub_sched_active_appr_inst", table_name="content_schedules")
    op.drop_index("ix_pub_sched_approval_status", table_name="content_schedules")
    op.drop_constraint(
        "fk_content_schedules_active_approval_instance", "content_schedules", type_="foreignkey"
    )
    op.drop_column("content_schedules", "reserved_publish_at")
    op.drop_column("content_schedules", "approved_at")
    op.drop_column("content_schedules", "approved_version_number")
    op.drop_column("content_schedules", "active_approval_instance_id")
    op.drop_column("content_schedules", "approval_status")
    op.drop_column("content_schedules", "current_version_number")

    op.drop_constraint(
        "fk_approval_workflows_active_version", "approval_workflows", type_="foreignkey"
    )

    op.drop_table("approval_audit_logs")
    op.drop_table("approval_comments")
    op.drop_table("approval_decisions")
    op.drop_table("approval_tasks")
    op.drop_table("approval_delegations")
    op.drop_table("approval_instances")
    op.drop_table("content_schedule_revisions")
    op.drop_table("approval_workflow_stages")
    op.drop_table("approval_workflow_versions")
    op.drop_table("approval_workflows")
