"""
SQLAlchemy 2.0 Models for Enterprise Environment Management, Release Governance,
Approval-Gated Promotions, Deployments, Backups, Test Runs, Monitoring Alerts,
Feature Flags, Tenant Support Diagnostics (RLS-Enforced), and Audit Logs.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class EnvironmentKey(str, enum.Enum):
    DEV = "DEV"
    QA = "QA"
    PROD = "PROD"


class ReleaseRiskLevel(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ReleaseLifecycleStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    DEV_VERIFIED = "DEV_VERIFIED"
    QA_APPROVAL_PENDING = "QA_APPROVAL_PENDING"
    QA_APPROVED = "QA_APPROVED"
    DEPLOYED_QA = "DEPLOYED_QA"
    PROD_APPROVAL_PENDING = "PROD_APPROVAL_PENDING"
    PROD_APPROVED = "PROD_APPROVED"
    DEPLOYED_PROD = "DEPLOYED_PROD"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"


class PromotionRequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DEPLOYED = "DEPLOYED"
    CANCELLED = "CANCELLED"
    ROLLED_BACK = "ROLLED_BACK"


class DeploymentType(str, enum.Enum):
    AUTOMATED_CI = "AUTOMATED_CI"
    MANUAL_TRIGGER = "MANUAL_TRIGGER"
    PROMOTION = "PROMOTION"
    ROLLBACK = "ROLLBACK"


class DeploymentStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    DISPATCHED = "DISPATCHED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"


class BackupStatus(str, enum.Enum):
    CREATED = "CREATED"
    VERIFIED = "VERIFIED"
    RESTORED = "RESTORED"
    EXPIRED = "EXPIRED"
    FAILED = "FAILED"


class TestRunStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    PASSED = "PASSED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class AlertSeverity(str, enum.Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class AlertStatus(str, enum.Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class SupportTicketStatus(str, enum.Enum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_CUSTOMER = "WAITING_CUSTOMER"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class PlatformEnvironment(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Canonical DEV / QA / PROD environment metadata registry (zero raw secrets)."""

    __tablename__ = "platform_environments"
    __table_args__ = (Index("ix_platform_env_key_created", "env_key", desc("created_at")),)

    env_key: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    environment_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    branch_name: Mapped[str] = mapped_column(String(80), nullable=False)
    api_base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    admin_portal_url: Mapped[str] = mapped_column(String(500), nullable=False)
    customer_portal_url: Mapped[str] = mapped_column(String(500), nullable=False)
    mobile_channel: Mapped[str] = mapped_column(String(64), default="development", nullable=False)
    db_identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    redis_identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(160), nullable=False)
    sandbox_mode_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    debug_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_manual_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_deployment_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_release_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "platform_releases.id", ondelete="SET NULL", use_alter=True, name="fk_env_curr_rel"
        ),
        nullable=True,
        index=True,
    )
    current_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    current_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_deployed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class PlatformRelease(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Immutable-SHA tracked release manifest & automated change-impact analysis."""

    __tablename__ = "platform_releases"
    __table_args__ = (Index("ix_platform_release_created", desc("created_at")),)

    release_tag: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    branch_name: Mapped[str] = mapped_column(String(80), nullable=False)
    source_env: Mapped[str] = mapped_column(String(16), default="DEV", nullable=False)
    target_env: Mapped[str] = mapped_column(String(16), default="QA", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    release_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_files_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    impacted_modules_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    impacted_apps_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    migration_revisions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    requires_migration: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_destructive_migration_risk: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    risk_level: Mapped[str] = mapped_column(
        String(24), default=ReleaseRiskLevel.LOW.value, nullable=False, index=True
    )
    required_test_suites_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    deployment_strategy: Mapped[str] = mapped_column(
        String(64), default="ROLLING_STATELESS", nullable=False
    )
    rollback_plan: Mapped[str] = mapped_column(Text, default="", nullable=False)
    impact_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=ReleaseLifecycleStatus.DRAFT.value, nullable=False, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ReleasePromotionRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Approval-gated promotion request across DEV -> QA -> PROD."""

    __tablename__ = "release_promotion_requests"
    __table_args__ = (Index("ix_promo_req_rel_created", "release_id", desc("created_at")),)

    release_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("platform_releases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_env: Mapped[str] = mapped_column(String(16), nullable=False)
    to_env: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default=PromotionRequestStatus.PENDING.value, nullable=False, index=True
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    request_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    change_ticket_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    requires_dual_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    backup_verified_before_deploy: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    test_gate_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    test_run_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReleaseApproval(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable approver decision log attached to a promotion request."""

    __tablename__ = "release_approvals"
    __table_args__ = (
        Index("ix_rel_appr_promo_created", "promotion_request_id", desc("created_at")),
    )

    promotion_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("release_promotion_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    release_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("platform_releases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_env: Mapped[str] = mapped_column(String(16), nullable=False)
    approver_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approver_role: Mapped[str] = mapped_column(String(48), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    checklist_json: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict, nullable=False)


class PlatformBackupRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Verified PostgreSQL backup snapshots supporting safe PROD migrations and rollbacks."""

    __tablename__ = "platform_backup_records"
    __table_args__ = (Index("ix_backup_env_created", "environment_key", desc("created_at")),)

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    backup_label: Mapped[str] = mapped_column(String(120), nullable=False)
    backup_type: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    storage_location: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(String(128), nullable=True)
    alembic_revision: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=BackupStatus.CREATED.value, nullable=False, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    restored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlatformDeployment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Deployment and rollback execution history across DEV, QA, and PROD."""

    __tablename__ = "platform_deployments"
    __table_args__ = (Index("ix_deploy_env_created", "environment_key", desc("created_at")),)

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    release_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("platform_releases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    promotion_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("release_promotion_requests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    deployment_type: Mapped[str] = mapped_column(
        String(32), default=DeploymentType.MANUAL_TRIGGER.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=DeploymentStatus.QUEUED.value, nullable=False, index=True
    )
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    trigger_source: Mapped[str] = mapped_column(String(48), default="ADMIN_CONSOLE", nullable=False)
    pre_deploy_backup_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("platform_backup_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rollback_from_deployment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("platform_deployments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    steps_log_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    external_run_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlatformTestRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Executed automated/regression test suite ledger gating release promotions."""

    __tablename__ = "platform_test_runs"
    __table_args__ = (Index("ix_test_run_env_created", "environment_key", desc("created_at")),)

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    release_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("platform_releases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    suite_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    trigger_type: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=TestRunStatus.PASSED.value, nullable=False, index=True
    )
    total_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    report_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformMonitoringAlert(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Operational monitoring alerts for queues, publish failures, webhooks, AI & SLA breaches."""

    __tablename__ = "platform_monitoring_alerts"
    __table_args__ = (Index("ix_alert_env_created", "environment_key", desc("created_at")),)

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(
        String(24), default=AlertSeverity.WARNING.value, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=AlertStatus.OPEN.value, nullable=False, index=True
    )
    acknowledged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformFeatureFlag(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Environment-scoped platform feature flags & rollout toggles."""

    __tablename__ = "platform_feature_flags"
    __table_args__ = (
        UniqueConstraint("flag_key", "environment_key", name="uq_platform_flag_key_env"),
    )

    flag_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rollout_percentage: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class PlatformSupportTicket(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Multi-tenant support & troubleshooting cases with PostgreSQL FORCE RLS on organization_id."""

    __tablename__ = "platform_support_tickets"
    __table_args__ = (
        Index("ix_support_ticket_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticket_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    environment_key: Mapped[str] = mapped_column(String(16), default="DEV", nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(48), default="TECHNICAL", nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="NORMAL", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=SupportTicketStatus.OPEN.value, nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostics_snapshot_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_admin_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_module: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    related_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("platform_incidents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sla_policy_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("platform_sla_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    first_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopened_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    satisfaction_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PlatformOpsAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log recording all release, approval, deploy, rollback, and config actions."""

    __tablename__ = "platform_ops_audit_logs"
    __table_args__ = (
        Index("ix_platform_audit_env_created", "environment_key", desc("created_at")),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role: Mapped[str | None] = mapped_column(String(48), nullable=True)
    action: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)


from app.modules.platform_ops.ops_models import (  # noqa: E402, F401
    IncidentCategory,
    IncidentSeverity,
    IncidentStatus,
    JobExecutionStatus,
    LogCategory,
    LogSeverity,
    MaintenanceStatus,
    PlatformAlertNotification,
    PlatformAlertRule,
    PlatformApmMetric,
    PlatformIncident,
    PlatformIncidentUpdate,
    PlatformJobExecution,
    PlatformMaintenanceAnnouncement,
    PlatformOperationalConfig,
    PlatformOperationalLog,
    PlatformRestoreRecord,
    PlatformSecurityEvent,
    PlatformServiceHealthHistory,
    PlatformSlaEvent,
    PlatformSlaPolicy,
    PlatformSupportAttachment,
    PlatformSupportComment,
    RestoreStatus,
    ServiceHealthStatus,
    UrlThreatAnalysis,
)
