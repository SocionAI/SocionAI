"""
Pydantic v2 DTOs for Enterprise Environment Management, Release Governance,
Change Impact Analysis, Approval-Controlled Promotion, Deployments, Backups,
Test Suites, Monitoring/Alerting, Feature Flags, Admin Governance & Support.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TopBannerConfigDTO(BaseModel):
    banner_enabled: bool = True
    banner_mode: Literal["environment", "notification", "coupon"] = "environment"
    banner_tone: Literal["brand", "warning", "info", "dark"] = "brand"
    banner_badge: str | None = Field(default=None, max_length=32)
    banner_message: str | None = Field(default=None, max_length=280)
    banner_coupon_code: str | None = Field(default=None, max_length=40)
    banner_cta_label: str | None = Field(default=None, max_length=48)
    banner_cta_href: str | None = Field(default=None, max_length=256)
    banner_animated: bool = True


class PublicEnvironmentBannerDTO(BaseModel):
    environment: str
    environment_tier: str
    app_name: str
    app_version: str
    commit_sha: str
    release_id: str | None = None
    release_channel: str
    sandbox_mode: bool
    debug_mode: bool
    feature_flags: dict[str, bool] = Field(default_factory=dict)
    banner: TopBannerConfigDTO | None = None


class PlatformEnvironmentDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    env_key: str
    environment_mode: str
    display_name: str
    branch_name: str
    api_base_url: str
    admin_portal_url: str
    customer_portal_url: str
    mobile_channel: str
    db_identifier: str
    redis_identifier: str
    storage_bucket: str
    sandbox_mode_enabled: bool
    debug_enabled: bool
    requires_manual_approval: bool
    is_deployment_locked: bool
    current_release_id: uuid.UUID | None = None
    current_version: str | None = None
    current_commit_sha: str | None = None
    last_deployed_at: datetime | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class PlatformEnvironmentUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    api_base_url: str | None = Field(default=None, min_length=5, max_length=500)
    admin_portal_url: str | None = Field(default=None, min_length=5, max_length=500)
    customer_portal_url: str | None = Field(default=None, min_length=5, max_length=500)
    requires_manual_approval: bool | None = None
    is_deployment_locked: bool | None = None
    metadata_json: dict[str, Any] | None = None


class ChangeImpactPreviewRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    changed_files: list[str] = Field(default_factory=list, max_length=500)
    migration_revisions: list[str] = Field(default_factory=list, max_length=50)
    destructive_migration_declared: bool = False


class ChangeImpactAnalysisDTO(BaseModel):
    changed_files: list[str]
    impacted_modules: list[str]
    impacted_apps: list[str]
    migration_revisions: list[str]
    requires_migration: bool
    has_destructive_migration_risk: bool
    risk_level: str
    required_test_suites: list[str]
    deployment_strategy: str
    rollback_plan: str
    impact_summary: str


class PlatformReleaseCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    release_tag: str = Field(min_length=2, max_length=80)
    version: str = Field(min_length=1, max_length=48)
    commit_sha: str = Field(min_length=4, max_length=64)
    branch_name: str = Field(default="dev", min_length=1, max_length=80)
    source_env: str = Field(default="DEV", max_length=16)
    target_env: str = Field(default="QA", max_length=16)
    title: str = Field(min_length=3, max_length=200)
    release_notes: str | None = Field(default=None, max_length=4000)
    changed_files: list[str] = Field(default_factory=list, max_length=500)
    migration_revisions: list[str] = Field(default_factory=list, max_length=50)
    destructive_migration_declared: bool = False


class PlatformReleaseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    release_tag: str
    version: str
    commit_sha: str
    branch_name: str
    source_env: str
    target_env: str
    title: str
    release_notes: str | None = None
    changed_files_json: list[str]
    impacted_modules_json: list[str]
    impacted_apps_json: list[str]
    migration_revisions_json: list[str]
    requires_migration: bool
    has_destructive_migration_risk: bool
    risk_level: str
    required_test_suites_json: list[str]
    deployment_strategy: str
    rollback_plan: str
    impact_summary: str
    status: str
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class PromotionRequestCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    release_id: uuid.UUID
    from_env: str = Field(pattern="^(DEV|QA)$")
    to_env: str = Field(pattern="^(QA|PROD)$")
    request_notes: str | None = Field(default=None, max_length=2000)
    change_ticket_ref: str | None = Field(default=None, max_length=80)
    requires_dual_approval: bool = False
    test_run_ids: list[uuid.UUID] = Field(default_factory=list)


class PromotionDecisionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: str = Field(pattern="^(APPROVED|REJECTED|REQUESTED_CHANGES)$")
    comment: str | None = Field(default=None, max_length=2000)
    checklist: dict[str, bool] = Field(default_factory=dict)


class ReleaseApprovalDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    promotion_request_id: uuid.UUID
    release_id: uuid.UUID
    target_env: str
    approver_user_id: uuid.UUID | None = None
    approver_role: str
    decision: str
    comment: str | None = None
    checklist_json: dict[str, bool] = Field(default_factory=dict)
    created_at: datetime


class ReleasePromotionRequestDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    release_id: uuid.UUID
    from_env: str
    to_env: str
    status: str
    requested_by_user_id: uuid.UUID | None = None
    request_notes: str | None = None
    change_ticket_ref: str | None = None
    requires_dual_approval: bool
    backup_verified_before_deploy: bool
    test_gate_passed: bool
    test_run_ids_json: list[str] = Field(default_factory=list)
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    review_decision_notes: str | None = None
    executed_at: datetime | None = None
    created_at: datetime
    approvals: list[ReleaseApprovalDTO] = Field(default_factory=list)


class DeploymentTriggerDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    release_id: uuid.UUID
    promotion_request_id: uuid.UUID | None = None
    deployment_type: str = Field(default="MANUAL_TRIGGER", max_length=32)
    pre_deploy_backup_id: uuid.UUID | None = None
    dispatch_github_workflow: bool = False
    notes: str | None = Field(default=None, max_length=1000)


class RollbackTriggerDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    target_release_id: uuid.UUID
    backup_id: uuid.UUID | None = None
    reason: str = Field(min_length=5, max_length=2000)
    confirmation_phrase: str | None = Field(default=None, max_length=64)


class PlatformDeploymentDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    release_id: uuid.UUID
    promotion_request_id: uuid.UUID | None = None
    deployment_type: str
    status: str
    commit_sha: str
    triggered_by_user_id: uuid.UUID | None = None
    trigger_source: str
    pre_deploy_backup_id: uuid.UUID | None = None
    rollback_from_deployment_id: uuid.UUID | None = None
    steps_log_json: list[dict[str, Any]] = Field(default_factory=list)
    external_run_url: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime


class BackupCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    backup_label: str = Field(min_length=3, max_length=120)
    backup_type: str = Field(default="MANUAL", pattern="^(PRE_DEPLOY|SCHEDULED|MANUAL)$")
    storage_location: str = Field(min_length=3, max_length=500)
    file_size_bytes: int = Field(default=0, ge=0)
    checksum_sha256: str | None = Field(default=None, max_length=128)
    alembic_revision: str | None = Field(default=None, max_length=80)
    mark_verified: bool = True
    notes: str | None = Field(default=None, max_length=1000)


class PlatformBackupRecordDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    backup_label: str
    backup_type: str
    storage_location: str
    file_size_bytes: int
    checksum_sha256: str | None = None
    alembic_revision: str | None = None
    status: str
    created_by_user_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    restored_at: datetime | None = None
    notes: str | None = None
    created_at: datetime


class TestRunCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    release_id: uuid.UUID | None = None
    suite_key: str = Field(min_length=2, max_length=64)
    trigger_type: str = Field(default="MANUAL", max_length=32)
    status: str = Field(default="PASSED", pattern="^(RUNNING|PASSED|FAILED|CANCELLED)$")
    total_tests: int = Field(default=0, ge=0)
    passed_tests: int = Field(default=0, ge=0)
    failed_tests: int = Field(default=0, ge=0)
    skipped_tests: int = Field(default=0, ge=0)
    duration_seconds: float = Field(default=0.0, ge=0.0)
    commit_sha: str = Field(default="local-dev", min_length=2, max_length=64)
    report_path: str | None = Field(default=None, max_length=500)
    summary_json: dict[str, Any] = Field(default_factory=dict)


class PlatformTestRunDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    release_id: uuid.UUID | None = None
    suite_key: str
    trigger_type: str
    status: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    duration_seconds: float
    commit_sha: str
    report_path: str | None = None
    summary_json: dict[str, Any] = Field(default_factory=dict)
    triggered_by_user_id: uuid.UUID | None = None
    completed_at: datetime | None = None
    created_at: datetime


class MonitoringAlertCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    category: str = Field(min_length=2, max_length=48)
    severity: str = Field(default="WARNING", pattern="^(INFO|WARNING|ERROR|CRITICAL)$")
    title: str = Field(min_length=3, max_length=200)
    details_json: dict[str, Any] = Field(default_factory=dict)


class PlatformMonitoringAlertDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    category: str
    severity: str
    title: str
    details_json: dict[str, Any] = Field(default_factory=dict)
    status: str
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class FeatureFlagUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flag_key: str = Field(min_length=2, max_length=80)
    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    display_name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    is_enabled: bool = True
    rollout_percentage: int = Field(default=100, ge=0, le=100)
    config_json: dict[str, Any] = Field(default_factory=dict)


class PlatformFeatureFlagDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    flag_key: str
    environment_key: str
    display_name: str
    description: str | None = None
    is_enabled: bool
    rollout_percentage: int
    config_json: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime


class SupportTicketCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=4, max_length=200)
    category: str = Field(default="TECHNICAL", max_length=48)
    priority: str = Field(default="NORMAL", pattern="^(LOW|NORMAL|HIGH|URGENT)$")
    description: str = Field(min_length=10, max_length=4000)
    related_module: str | None = Field(default=None, max_length=64)
    diagnostics_snapshot_json: dict[str, Any] = Field(default_factory=dict)


class SupportTicketAdminUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(
        default=None,
        pattern="^(OPEN|ASSIGNED|IN_PROGRESS|WAITING_CUSTOMER|ESCALATED|RESOLVED|CLOSED)$",
    )
    priority: str | None = Field(default=None, pattern="^(LOW|NORMAL|HIGH|URGENT)$")
    assigned_admin_user_id: uuid.UUID | None = None
    related_incident_id: uuid.UUID | None = None
    resolution_notes: str | None = Field(default=None, max_length=4000)


class SupportTicketDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    ticket_number: str
    environment_key: str
    subject: str
    category: str
    priority: str
    status: str
    description: str
    diagnostics_snapshot_json: dict[str, Any] = Field(default_factory=dict)
    created_by_user_id: uuid.UUID | None = None
    assigned_admin_user_id: uuid.UUID | None = None
    resolution_notes: str | None = None
    related_module: str | None = None
    related_incident_id: uuid.UUID | None = None
    sla_policy_id: uuid.UUID | None = None
    first_responded_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    reopened_count: int = 0
    satisfaction_rating: int | None = None
    created_at: datetime
    updated_at: datetime


class PlatformOpsAuditLogDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    actor_user_id: uuid.UUID | None = None
    actor_role: str | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    details_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


from app.modules.platform_ops.ops_schemas import (  # noqa: E402, F401
    AlertRuleUpsertDTO,
    BackgroundJobActionDTO,
    FrontendErrorReportDTO,
    IncidentCreateDTO,
    IncidentUpdateActionDTO,
    MaintenanceAnnouncementCreateDTO,
    OperationalConfigUpsertDTO,
    OperationalLogCreateDTO,
    OperationalLogDTO,
    PlatformAlertNotificationDTO,
    PlatformAlertRuleDTO,
    PlatformIncidentDTO,
    PlatformIncidentUpdateDTO,
    PlatformMaintenanceAnnouncementDTO,
    PlatformOperationalConfigDTO,
    PlatformRestoreRecordDTO,
    PlatformSecurityEventDTO,
    PlatformSlaPolicyDTO,
    RestoreRequestDTO,
    SecurityActionDTO,
    SecurityEventCreateDTO,
    ServiceHealthHistoryDTO,
    ServiceProbeDTO,
    SlaPolicyUpsertDTO,
    SupportAttachmentCreateDTO,
    SupportAttachmentDTO,
    SupportCommentCreateDTO,
    SupportCommentDTO,
    SupportTicketEnhancedAdminUpdateDTO,
    UrlThreatAnalysisDTO,
    UrlThreatAnalyzeRequestDTO,
    UrlThreatWebhookPayloadDTO,
)


class PublicContactInquiryDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    topic: Literal["support", "enterprise", "billing", "security"] = "support"
    message: str = Field(min_length=10, max_length=4000)


class PublicContactInquiryResponseDTO(BaseModel):
    inquiry_id: str
    status: Literal["RECEIVED"] = "RECEIVED"
    message: str
