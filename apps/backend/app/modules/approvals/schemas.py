"""
Pydantic v2 Contracts & Schemas for Content Approval Workflows & Collaboration.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReviewerTargetSpecDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_type: str = Field(
        min_length=2,
        max_length=32,
        description="USER, ROLE, TEAM, BUSINESS_MANAGER, or BRANCH_MANAGER",
    )
    target_id: uuid.UUID | None = None
    role: str | None = Field(default=None, max_length=64)
    label: str | None = Field(default=None, max_length=160)
    is_optional: bool = False
    is_mandatory_final: bool = False


class StageConditionSpecDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platforms: list[str] = Field(default_factory=list)
    content_types: list[str] = Field(default_factory=list)
    ai_generated_only: bool | None = None
    requires_keywords: list[str] = Field(default_factory=list)
    min_targets: int | None = Field(default=None, ge=1, le=100)
    schedule_mode: str | None = Field(default=None, max_length=24)


class ApprovalWorkflowStageCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_order: int = Field(ge=1, le=50)
    stage_key: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    stage_type: str = Field(default="SEQUENTIAL", max_length=32)
    is_mandatory: bool = True
    approval_rule: str = Field(default="ALL_REVIEWERS", max_length=32)
    required_approvals_count: int = Field(default=1, ge=1, le=50)
    mandatory_final_approver_user_id: uuid.UUID | None = None
    condition: StageConditionSpecDTO = Field(default_factory=StageConditionSpecDTO)
    reviewer_targets: list[ReviewerTargetSpecDTO] = Field(default_factory=list)
    sla_hours: int | None = Field(default=None, ge=1, le=720)
    reminder_hours_before_due: int | None = Field(default=None, ge=1, le=360)
    allow_delegation: bool = True
    allow_reassignment: bool = True
    allow_bulk: bool = True


class ApprovalWorkflowCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    template_key: str | None = Field(default=None, max_length=80)
    applicable_content_types: list[str] = Field(default_factory=lambda: ["*"])
    applicable_platforms: list[str] = Field(default_factory=lambda: ["*"])
    is_active: bool = True
    is_default: bool = False
    priority: int = Field(default=100, ge=1, le=10000)
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    allow_self_approval: bool = False
    allow_bulk_approval: bool = True
    auto_invalidate_on_edit: bool = True
    rejection_behavior: str = Field(default="STOP_WORKFLOW", max_length=32)
    revision_behavior: str = Field(default="RESET_ALL_STAGES", max_length=32)
    change_summary: str | None = Field(default="Initial workflow version", max_length=500)
    stages: list[ApprovalWorkflowStageCreateDTO] = Field(min_length=1)


class ApprovalWorkflowUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    applicable_content_types: list[str] | None = None
    applicable_platforms: list[str] | None = None
    is_active: bool | None = None
    is_default: bool | None = None
    priority: int | None = Field(default=None, ge=1, le=10000)
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    allow_self_approval: bool | None = None
    allow_bulk_approval: bool | None = None
    auto_invalidate_on_edit: bool | None = None
    rejection_behavior: str | None = Field(default=None, max_length=32)
    revision_behavior: str | None = Field(default=None, max_length=32)
    change_summary: str | None = Field(default=None, max_length=500)
    stages: list[ApprovalWorkflowStageCreateDTO] | None = None


class ApprovalWorkflowStageDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    stage_order: int
    stage_key: str
    name: str
    description: str | None = None
    stage_type: str
    is_mandatory: bool
    approval_rule: str
    required_approvals_count: int
    mandatory_final_approver_user_id: uuid.UUID | None = None
    condition_json: dict[str, Any]
    reviewer_targets_json: list[dict[str, Any]]
    sla_hours: int | None = None
    reminder_hours_before_due: int | None = None
    allow_delegation: bool
    allow_reassignment: bool
    allow_bulk: bool


class ApprovalWorkflowVersionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    version_number: int
    change_summary: str | None = None
    is_published: bool
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
    stages: list[ApprovalWorkflowStageDTO] = Field(default_factory=list)


class ApprovalWorkflowResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    name: str
    slug: str
    description: str | None = None
    template_key: str | None = None
    applicable_content_types_json: list[str]
    applicable_platforms_json: list[str]
    is_active: bool
    is_default: bool
    priority: int
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    current_version_number: int
    active_version_id: uuid.UUID | None = None
    allow_self_approval: bool
    allow_bulk_approval: bool
    auto_invalidate_on_edit: bool
    rejection_behavior: str
    revision_behavior: str
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
    stages: list[ApprovalWorkflowStageDTO] = Field(default_factory=list)


class WorkflowTemplateDTO(BaseModel):
    template_key: str
    name: str
    description: str
    category: str
    applicable_content_types: list[str]
    applicable_platforms: list[str]
    allow_self_approval: bool
    allow_bulk_approval: bool
    rejection_behavior: str
    revision_behavior: str
    stages: list[ApprovalWorkflowStageCreateDTO]


class InstantiateTemplateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    is_default: bool = False
    is_active: bool = True
    default_reviewer_user_id: uuid.UUID | None = None


class WorkflowValidationResultDTO(BaseModel):
    is_valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ApprovalDelegationCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delegator_user_id: uuid.UUID | None = None
    delegate_user_id: uuid.UUID
    business_id: uuid.UUID | None = None
    workflow_id: uuid.UUID | None = None
    starts_at: datetime
    ends_at: datetime
    reason: str | None = Field(default=None, max_length=1000)


class ApprovalDelegationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    workflow_id: uuid.UUID | None = None
    delegator_user_id: uuid.UUID
    delegator_name: str | None = None
    delegator_email: str | None = None
    delegate_user_id: uuid.UUID
    delegate_name: str | None = None
    delegate_email: str | None = None
    authorized_by_user_id: uuid.UUID | None = None
    starts_at: datetime
    ends_at: datetime
    status: str
    allow_subdelegation: bool
    reason: str | None = None
    created_at: datetime


class ApprovalSubmitRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_type: str = Field(
        default="CONTENT_SCHEDULE",
        max_length=32,
        description="CONTENT_SCHEDULE, AI_CONTENT, or CHANNEL_POST",
    )
    content_schedule_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    channel_provider_key: str | None = Field(default=None, max_length=48)
    channel_entity_id: uuid.UUID | None = None
    workflow_id: uuid.UUID | None = None
    priority: str = Field(default="NORMAL", max_length=24)
    due_at: datetime | None = None
    submission_notes: str | None = Field(default=None, max_length=2000)
    reserve_scheduled_slot: bool = True


class ApprovalActionRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(
        min_length=3,
        max_length=32,
        description="APPROVE, REJECT, or REQUEST_REVISION",
    )
    task_id: uuid.UUID | None = None
    comment: str | None = Field(default=None, max_length=4000)
    expected_version_number: int | None = Field(default=None, ge=1)


class ApprovalReassignRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: uuid.UUID
    new_assigned_user_id: uuid.UUID | None = None
    new_assigned_team_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=1000)


class ApprovalReviewerModifyDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_order: int = Field(ge=1)
    user_id: uuid.UUID | None = None
    team_id: uuid.UUID | None = None
    is_optional: bool = True
    due_at: datetime | None = None
    reason: str | None = Field(default=None, max_length=1000)


class ApprovalWithdrawRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=1000)


class ApprovalResubmitRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_notes: str | None = Field(default=None, max_length=2000)
    priority: str | None = Field(default=None, max_length=24)


class ApprovalDecisionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    instance_id: uuid.UUID
    task_id: uuid.UUID | None = None
    stage_order: int
    stage_key: str
    action: str
    actor_user_id: uuid.UUID | None = None
    actor_name: str | None = None
    actor_email: str | None = None
    on_behalf_of_user_id: uuid.UUID | None = None
    on_behalf_of_name: str | None = None
    delegation_id: uuid.UUID | None = None
    comment: str | None = None
    content_version_number: int
    snapshot_hash: str
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ApprovalTaskResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    business_name: str | None = None
    location_id: uuid.UUID | None = None
    location_name: str | None = None
    instance_id: uuid.UUID
    stage_id: uuid.UUID | None = None
    stage_order: int
    stage_key: str
    stage_name: str
    assignment_type: str
    assigned_user_id: uuid.UUID | None = None
    assigned_user_name: str | None = None
    assigned_role: str | None = None
    assigned_team_id: uuid.UUID | None = None
    assigned_team_name: str | None = None
    original_assigned_user_id: uuid.UUID | None = None
    delegated_to_user_id: uuid.UUID | None = None
    delegation_id: uuid.UUID | None = None
    is_optional_reviewer: bool
    is_mandatory_final: bool
    status: str
    due_at: datetime | None = None
    is_overdue: bool = False
    acted_by_user_id: uuid.UUID | None = None
    acted_at: datetime | None = None
    decision_comment: str | None = None
    content_version_number: int
    # Enriched content context for centralized task inbox
    content_title: str = ""
    content_type: str = "SOCIAL_POST"
    target_platforms: list[str] = Field(default_factory=list)
    creator_user_id: uuid.UUID | None = None
    creator_name: str | None = None
    submitted_at: datetime | None = None
    approval_status: str = "PENDING_APPROVAL"
    priority: str = "NORMAL"
    latest_comment: str | None = None
    created_at: datetime


class ApprovalInstanceSummaryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    business_name: str | None = None
    location_id: uuid.UUID | None = None
    location_name: str | None = None
    workflow_id: uuid.UUID
    workflow_name: str | None = None
    workflow_version_id: uuid.UUID
    workflow_version_number: int
    target_type: str
    content_schedule_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    channel_provider_key: str | None = None
    channel_entity_id: uuid.UUID | None = None
    submitted_version_number: int
    approved_version_number: int | None = None
    current_content_version_number: int = 1
    version_is_current: bool = True
    content_snapshot_hash: str
    content_snapshot_json: dict[str, Any] = Field(default_factory=dict)
    status: str
    current_stage_order: int
    total_stages: int
    priority: str
    submitted_by_user_id: uuid.UUID | None = None
    submitted_by_name: str | None = None
    submitted_at: datetime
    due_at: datetime | None = None
    is_overdue: bool = False
    completed_at: datetime | None = None
    last_activity_at: datetime
    invalidated_reason: str | None = None
    submission_notes: str | None = None
    created_at: datetime


class ApprovalCommentCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instance_id: uuid.UUID | None = None
    content_schedule_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    parent_comment_id: uuid.UUID | None = None
    comment_type: str = Field(default="GENERAL", max_length=24)
    body: str = Field(min_length=1, max_length=5000)
    mentioned_user_ids: list[uuid.UUID] = Field(default_factory=list)


class ApprovalCommentUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=5000)


class ApprovalCommentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    instance_id: uuid.UUID | None = None
    content_schedule_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    parent_comment_id: uuid.UUID | None = None
    author_user_id: uuid.UUID | None = None
    author_name: str | None = None
    author_email: str | None = None
    comment_type: str
    body: str
    mentions_json: list[dict[str, Any]] = Field(default_factory=list)
    content_version_number: int | None = None
    is_resolved: bool
    resolved_by_user_id: uuid.UUID | None = None
    resolved_at: datetime | None = None
    edit_history_json: list[dict[str, Any]] = Field(default_factory=list)
    is_deleted: bool
    created_at: datetime
    updated_at: datetime


class ContentVersionItemDTO(BaseModel):
    version_number: int
    edit_action: str
    title: str
    body_text: str
    hashtags: list[str] = Field(default_factory=list)
    link_url: str | None = None
    media_asset_ids: list[str] = Field(default_factory=list)
    targets_snapshot: list[dict[str, Any]] = Field(default_factory=list)
    snapshot_hash: str
    change_summary: str | None = None
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime


class ContentDiffFieldDTO(BaseModel):
    field: str
    from_value: Any
    to_value: Any
    changed: bool
    unified_diff: list[str] = Field(default_factory=list)


class ContentVersionDiffResponseDTO(BaseModel):
    from_version: int
    to_version: int
    has_changes: bool
    fields: list[ContentDiffFieldDTO]


class ApprovalTimelineEventDTO(BaseModel):
    event_id: str
    event_type: str
    title: str
    description: str
    actor_user_id: uuid.UUID | None = None
    actor_name: str | None = None
    content_version_number: int | None = None
    timestamp: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class ApprovalInstanceDetailDTO(ApprovalInstanceSummaryDTO):
    tasks: list[ApprovalTaskResponseDTO] = Field(default_factory=list)
    decisions: list[ApprovalDecisionDTO] = Field(default_factory=list)
    comments: list[ApprovalCommentResponseDTO] = Field(default_factory=list)
    versions: list[ContentVersionItemDTO] = Field(default_factory=list)
    timeline: list[ApprovalTimelineEventDTO] = Field(default_factory=list)
    publish_gate_allowed: bool = False
    publish_gate_reason: str | None = None


class ApprovalBulkActionRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    action: str = Field(
        min_length=3, max_length=32, description="APPROVE or REJECT or REQUEST_REVISION"
    )
    comment: str | None = Field(default=None, max_length=2000)


class ApprovalBulkActionItemResultDTO(BaseModel):
    task_id: uuid.UUID
    instance_id: uuid.UUID | None = None
    success: bool
    status: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class ApprovalBulkActionResponseDTO(BaseModel):
    total_requested: int
    succeeded_count: int
    failed_count: int
    results: list[ApprovalBulkActionItemResultDTO]


class ApprovalAuditLogDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    instance_id: uuid.UUID | None = None
    workflow_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    severity: str
    details_json: dict[str, Any]
    created_at: datetime


class ApprovalMetricsResponseDTO(BaseModel):
    total_instances: int
    pending_count: int
    in_review_count: int
    revision_requested_count: int
    approved_count: int
    rejected_count: int
    withdrawn_count: int
    overdue_tasks_count: int
    average_turnaround_hours: float
    approval_rate_percent: float
    rejection_rate_percent: float
    revision_rate_percent: float
    bottleneck_stages: list[dict[str, Any]] = Field(default_factory=list)


class ApprovalMentionCandidateDTO(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    business_role: str | None = None
