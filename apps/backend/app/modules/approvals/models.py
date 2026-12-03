"""
SQLAlchemy 2.0 Models for Content Approval Workflows, Stages, Tasks,
Delegations, Immutable Decisions, Threaded Comments, Schedule Revisions & Audit Logs.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class ApprovalLifecycleStatus(str, enum.Enum):
    """Canonical approval lifecycle states."""

    DRAFT = "DRAFT"
    SUBMITTED_FOR_REVIEW = "SUBMITTED_FOR_REVIEW"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    IN_REVIEW = "IN_REVIEW"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    RESUBMITTED = "RESUBMITTED"
    PARTIALLY_APPROVED = "PARTIALLY_APPROVED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ApprovalTaskStatus(str, enum.Enum):
    """Reviewer assignment task statuses."""

    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    SKIPPED = "SKIPPED"
    REASSIGNED = "REASSIGNED"
    DELEGATED = "DELEGATED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ApprovalStageType(str, enum.Enum):
    SINGLE = "SINGLE"
    SEQUENTIAL = "SEQUENTIAL"
    PARALLEL = "PARALLEL"
    CONDITIONAL = "CONDITIONAL"
    OPTIONAL = "OPTIONAL"


class ApprovalStageRule(str, enum.Enum):
    ALL_REVIEWERS = "ALL_REVIEWERS"
    ANY_ONE = "ANY_ONE"
    MIN_COUNT = "MIN_COUNT"
    SPECIFIC_REVIEWER = "SPECIFIC_REVIEWER"
    MANDATORY_FINAL = "MANDATORY_FINAL"


class ApprovalTargetType(str, enum.Enum):
    CONTENT_SCHEDULE = "CONTENT_SCHEDULE"
    AI_CONTENT = "AI_CONTENT"
    CHANNEL_POST = "CHANNEL_POST"
    INBOX_REPLY = "INBOX_REPLY"
    CAMPAIGN = "CAMPAIGN"
    AUTOMATION_STEP = "AUTOMATION_STEP"
    CREATIVE_DOCUMENT = "CREATIVE_DOCUMENT"
    BRAND_ASSET = "BRAND_ASSET"
    DESIGN_TEMPLATE = "DESIGN_TEMPLATE"


class RejectionBehavior(str, enum.Enum):
    STOP_WORKFLOW = "STOP_WORKFLOW"
    RETURN_TO_CREATOR = "RETURN_TO_CREATOR"


class RevisionBehavior(str, enum.Enum):
    RESET_ALL_STAGES = "RESET_ALL_STAGES"
    RESET_CURRENT_STAGE = "RESET_CURRENT_STAGE"


class ReviewerTargetType(str, enum.Enum):
    USER = "USER"
    ROLE = "ROLE"
    TEAM = "TEAM"
    BUSINESS_MANAGER = "BUSINESS_MANAGER"
    BRANCH_MANAGER = "BRANCH_MANAGER"


class DelegationStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class ApprovalCommentType(str, enum.Enum):
    GENERAL = "GENERAL"
    REVIEW = "REVIEW"
    REVISION = "REVISION"


class ApprovalPriority(str, enum.Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


class ApprovalWorkflow(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable tenant/business/branch approval workflow definition."""

    __tablename__ = "approval_workflows"
    __table_args__ = (
        Index("ix_appr_wf_org_created", "organization_id", desc("created_at")),
        Index("ix_appr_wf_org_scope", "organization_id", "business_id", "location_id", "is_active"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_key: Mapped[str | None] = mapped_column(String(80), nullable=True)

    applicable_content_types_json: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["*"], nullable=False
    )
    applicable_platforms_json: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["*"], nullable=False
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)

    effective_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    active_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_workflow_versions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_approval_workflows_active_version",
        ),
        nullable=True,
        index=True,
    )

    allow_self_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_bulk_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_invalidate_on_edit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rejection_behavior: Mapped[str] = mapped_column(
        String(32), default=RejectionBehavior.STOP_WORKFLOW.value, nullable=False
    )
    revision_behavior: Mapped[str] = mapped_column(
        String(32), default=RevisionBehavior.RESET_ALL_STAGES.value, nullable=False
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    versions: Mapped[list[ApprovalWorkflowVersion]] = relationship(
        "ApprovalWorkflowVersion",
        back_populates="workflow",
        foreign_keys="ApprovalWorkflowVersion.workflow_id",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class ApprovalWorkflowVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable snapshot of a workflow configuration & stage graph."""

    __tablename__ = "approval_workflow_versions"
    __table_args__ = (
        UniqueConstraint("workflow_id", "version_number", name="uq_appr_wf_ver_num"),
        Index("ix_appr_wf_ver_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("approval_workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    definition_snapshot_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    workflow: Mapped[ApprovalWorkflow] = relationship(
        "ApprovalWorkflow",
        back_populates="versions",
        foreign_keys=[workflow_id],
    )
    stages: Mapped[list[ApprovalWorkflowStage]] = relationship(
        "ApprovalWorkflowStage",
        back_populates="workflow_version",
        cascade="all, delete-orphan",
        order_by="ApprovalWorkflowStage.stage_order",
        lazy="selectin",
    )


class ApprovalWorkflowStage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Ordered stage within a workflow version supporting sequential, parallel, conditional & optional rules."""

    __tablename__ = "approval_workflow_stages"
    __table_args__ = (
        UniqueConstraint("workflow_version_id", "stage_order", name="uq_appr_stage_ver_order"),
        Index("ix_appr_stage_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("approval_workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("approval_workflow_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mandatory_final_approver_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_key: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    stage_type: Mapped[str] = mapped_column(
        String(32), default=ApprovalStageType.SEQUENTIAL.value, nullable=False
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approval_rule: Mapped[str] = mapped_column(
        String(32), default=ApprovalStageRule.ALL_REVIEWERS.value, nullable=False
    )
    required_approvals_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    condition_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reviewer_targets_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )

    sla_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reminder_hours_before_due: Mapped[int | None] = mapped_column(Integer, nullable=True)
    allow_delegation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_reassignment: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_bulk: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    workflow_version: Mapped[ApprovalWorkflowVersion] = relationship(
        "ApprovalWorkflowVersion", back_populates="stages"
    )


class ContentScheduleRevision(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable version snapshot for ContentSchedule enabling diff comparisons & version-bound approvals."""

    __tablename__ = "content_schedule_revisions"
    __table_args__ = (
        UniqueConstraint("schedule_id", "revision_number", name="uq_pub_sched_rev_num"),
        Index("ix_sched_rev_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    edit_action: Mapped[str] = mapped_column(String(48), default="CREATED", nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    base_body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    hashtags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    media_asset_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    targets_snapshot_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    ai_content_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_snapshot_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)


class ApprovalInstance(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Stateful execution of an approval workflow bound to an exact submitted content version."""

    __tablename__ = "approval_instances"
    __table_args__ = (
        Index("ix_appr_inst_org_created", "organization_id", desc("created_at")),
        Index("ix_appr_inst_org_status", "organization_id", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("approval_workflows.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    workflow_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("approval_workflow_versions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    content_schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="CASCADE"), nullable=True, index=True
    )
    ai_content_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_generated_contents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    target_type: Mapped[str] = mapped_column(
        String(32), default=ApprovalTargetType.CONTENT_SCHEDULE.value, nullable=False, index=True
    )
    channel_provider_key: Mapped[str | None] = mapped_column(String(48), nullable=True, index=True)
    channel_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)

    workflow_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    submitted_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approved_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_snapshot_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    content_snapshot_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(32),
        default=ApprovalLifecycleStatus.PENDING_APPROVAL.value,
        nullable=False,
        index=True,
    )
    current_stage_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    total_stages: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    priority: Mapped[str] = mapped_column(
        String(24), default=ApprovalPriority.NORMAL.value, nullable=False
    )

    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    invalidated_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    tasks: Mapped[list[ApprovalTask]] = relationship(
        "ApprovalTask",
        back_populates="instance",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    decisions: Mapped[list[ApprovalDecision]] = relationship(
        "ApprovalDecision",
        back_populates="instance",
        cascade="all, delete-orphan",
        order_by="ApprovalDecision.created_at",
        lazy="selectin",
    )


class ApprovalDelegation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Explicitly authorized bounded reviewer delegation preventing unauthorized chains."""

    __tablename__ = "approval_delegations"
    __table_args__ = (
        Index("ix_appr_del_org_created", "organization_id", desc("created_at")),
        Index("ix_appr_del_active_lookup", "organization_id", "delegator_user_id", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_workflows.id", ondelete="CASCADE"), nullable=True, index=True
    )
    delegator_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    delegate_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    authorized_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=DelegationStatus.ACTIVE.value, nullable=False, index=True
    )
    allow_subdelegation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ApprovalTask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Actionable reviewer task within an approval stage."""

    __tablename__ = "approval_tasks"
    __table_args__ = (
        Index("ix_appr_task_org_created", "organization_id", desc("created_at")),
        Index("ix_appr_task_inbox", "organization_id", "assigned_user_id", "status"),
        Index("ix_appr_task_due", "organization_id", "status", "due_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("approval_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("approval_workflow_stages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    original_assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    delegated_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    delegation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_delegations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    acted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reassigned_from_task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )

    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_key: Mapped[str] = mapped_column(String(64), nullable=False)
    stage_name: Mapped[str] = mapped_column(String(160), nullable=False)
    assignment_type: Mapped[str] = mapped_column(
        String(32), default=ReviewerTargetType.USER.value, nullable=False
    )
    assigned_role: Mapped[str | None] = mapped_column(String(64), nullable=True)

    is_optional_reviewer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_mandatory_final: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=ApprovalTaskStatus.PENDING.value, nullable=False, index=True
    )
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    overdue_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    acted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    instance: Mapped[ApprovalInstance] = relationship("ApprovalInstance", back_populates="tasks")


class ApprovalDecision(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable per-action decision record tied to content version and stage."""

    __tablename__ = "approval_decisions"
    __table_args__ = (Index("ix_appr_dec_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("approval_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    on_behalf_of_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    delegation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_delegations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    stage_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    stage_key: Mapped[str] = mapped_column(String(64), default="stage_1", nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    instance: Mapped[ApprovalInstance] = relationship(
        "ApprovalInstance", back_populates="decisions"
    )


class ApprovalComment(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Content-scoped threaded review/general/revision comments with authorized @mentions & edit history."""

    __tablename__ = "approval_comments"
    __table_args__ = (Index("ix_appr_cmt_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_instances.id", ondelete="SET NULL"), nullable=True, index=True
    )
    content_schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="CASCADE"), nullable=True, index=True
    )
    ai_content_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_generated_contents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    parent_comment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_comments.id", ondelete="CASCADE"), nullable=True, index=True
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    comment_type: Mapped[str] = mapped_column(
        String(24), default=ApprovalCommentType.GENERAL.value, nullable=False, index=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    mentions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    content_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    edit_history_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )


class ApprovalAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable compliance & collaboration audit log for approvals, workflows & publish gate blocks."""

    __tablename__ = "approval_audit_logs"
    __table_args__ = (Index("ix_appr_audit_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_instances.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_workflows.id", ondelete="SET NULL"), nullable=True, index=True
    )

    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
