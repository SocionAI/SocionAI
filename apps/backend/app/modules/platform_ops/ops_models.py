"""
SQLAlchemy 2.0 Models for Prompt 38:
Service Health History, APM Metrics, Centralized Operational Logs, Alert Rules &
Notifications, Incident Management, Background Job Executions, Security Operations Events,
Support Comments/Attachments (RLS), SLA Policies/Events (RLS), Restore Records,
Operational Configurations, and Customer-Facing Maintenance Announcements.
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


class ServiceHealthStatus(str, enum.Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    UNAVAILABLE = "UNAVAILABLE"


class IncidentCategory(str, enum.Enum):
    APPLICATION_OUTAGE = "APPLICATION_OUTAGE"
    API_FAILURE = "API_FAILURE"
    DATABASE_ISSUE = "DATABASE_ISSUE"
    INTEGRATION_FAILURE = "INTEGRATION_FAILURE"
    SECURITY_INCIDENT = "SECURITY_INCIDENT"
    PERFORMANCE_DEGRADATION = "PERFORMANCE_DEGRADATION"
    BACKGROUND_JOB_FAILURE = "BACKGROUND_JOB_FAILURE"
    EMAIL_DELIVERY_FAILURE = "EMAIL_DELIVERY_FAILURE"
    STORAGE_ISSUE = "STORAGE_ISSUE"
    DEPLOYMENT_FAILURE = "DEPLOYMENT_FAILURE"


class IncidentSeverity(str, enum.Enum):
    SEV1_CRITICAL = "SEV1_CRITICAL"
    SEV2_HIGH = "SEV2_HIGH"
    SEV3_MEDIUM = "SEV3_MEDIUM"
    SEV4_LOW = "SEV4_LOW"


class IncidentStatus(str, enum.Enum):
    DETECTED = "DETECTED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    INVESTIGATING = "INVESTIGATING"
    IDENTIFIED = "IDENTIFIED"
    MITIGATING = "MITIGATING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class LogCategory(str, enum.Enum):
    APP = "APP"
    API = "API"
    WORKER = "WORKER"
    INTEGRATION = "INTEGRATION"
    AUTH = "AUTH"
    SECURITY = "SECURITY"
    DEPLOYMENT = "DEPLOYMENT"
    DATABASE = "DATABASE"


class LogSeverity(str, enum.Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class JobExecutionStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRIED = "RETRIED"
    CANCELLED = "CANCELLED"


class RestoreStatus(str, enum.Enum):
    REQUESTED = "REQUESTED"
    VALIDATING = "VALIDATING"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class MaintenanceStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class PlatformServiceHealthHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Historical service health & availability probes across repository services."""

    __tablename__ = "platform_service_health_history"
    __table_args__ = (
        Index("ix_svc_health_key_checked", "service_key", desc("checked_at")),
        Index("ix_svc_health_env_checked", "environment_key", desc("checked_at")),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    service_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    service_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ServiceHealthStatus.UNAVAILABLE.value, nullable=False, index=True
    )
    response_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_rate_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformApmMetric(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Sanitized Application Performance Monitoring (APM) request/job/frontend latency events."""

    __tablename__ = "platform_apm_metrics"
    __table_args__ = (
        Index("ix_apm_env_recorded", "environment_key", desc("recorded_at")),
        Index("ix_apm_service_recorded", "service_key", desc("recorded_at")),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    application: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    service_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    http_method: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class PlatformOperationalLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Centralized, secret-redacted operational log records with correlation and error grouping."""

    __tablename__ = "platform_operational_logs"
    __table_args__ = (
        Index("ix_oplog_env_recorded", "environment_key", desc("recorded_at")),
        Index("ix_oplog_cat_sev", "log_category", "severity", desc("recorded_at")),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    log_category: Mapped[str] = mapped_column(
        String(32), default=LogCategory.APP.value, nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(
        String(16), default=LogSeverity.INFO.value, nullable=False, index=True
    )
    service_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    correlation_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    request_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    error_group_key: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    context_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformAlertRule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Configurable alert rules with thresholds, deduplication cooldowns, and escalation."""

    __tablename__ = "platform_alert_rules"
    __table_args__ = (
        UniqueConstraint("rule_key", "environment_key", name="uq_alert_rule_key_env"),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    condition_type: Mapped[str] = mapped_column(String(64), nullable=False)
    threshold_value: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    window_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="WARNING", nullable=False)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=900, nullable=False)
    channels_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    escalation_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class PlatformAlertNotification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Notification delivery history for operational alerts (prevents alert storms)."""

    __tablename__ = "platform_alert_notifications"
    __table_args__ = (Index("ix_alert_notif_alert_sent", "alert_id", desc("sent_at")),)

    alert_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("platform_monitoring_alerts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="SENT", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformIncident(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Enterprise Incident Management lifecycle entity."""

    __tablename__ = "platform_incidents"
    __table_args__ = (
        Index("ix_incident_env_created", "environment_key", desc("created_at")),
        Index("ix_incident_dedup", "dedup_key", "status"),
    )

    incident_number: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(
        String(48), default=IncidentCategory.API_FAILURE.value, nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(
        String(24), default=IncidentSeverity.SEV3_MEDIUM.value, nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(String(24), default="NORMAL", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=IncidentStatus.DETECTED.value, nullable=False, index=True
    )
    affected_services_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    dedup_key: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_alert_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("platform_monitoring_alerts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    root_cause_analysis: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    post_incident_report: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_customer_visible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    customer_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformIncidentUpdate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Chronological incident timeline, internal notes, RCA, and customer-safe updates."""

    __tablename__ = "platform_incident_updates"
    __table_args__ = (Index("ix_inc_upd_incident_created", "incident_id", desc("created_at")),)

    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("platform_incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    update_type: Mapped[str] = mapped_column(String(32), default="COMMENT", nullable=False)
    status_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PlatformJobExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracked Celery background job execution history without sensitive task payloads."""

    __tablename__ = "platform_job_executions"
    __table_args__ = (
        Index("ix_job_exec_status_created", "status", desc("created_at")),
        Index("ix_job_exec_queue_created", "queue_name", desc("created_at")),
    )

    task_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    queue_name: Mapped[str] = mapped_column(
        String(64), default="default", nullable=False, index=True
    )
    environment_key: Mapped[str] = mapped_column(
        String(16), default="DEV", nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default=JobExecutionStatus.QUEUED.value, nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    module_name: Mapped[str] = mapped_column(String(64), default="core", nullable=False, index=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    safe_metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformSecurityEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Security Operations Center (SOC) event stream for auth anomalies, lockouts & actions."""

    __tablename__ = "platform_security_events"
    __table_args__ = (
        Index("ix_sec_evt_env_recorded", "environment_key", desc("recorded_at")),
        Index("ix_sec_evt_type_sev", "event_type", "severity", desc("recorded_at")),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    related_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("platform_incidents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformSupportComment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """RLS-enforced support ticket comments separating internal notes from customer replies."""

    __tablename__ = "platform_support_comments"
    __table_args__ = (
        Index("ix_sup_comm_org_created", "organization_id", desc("created_at")),
        Index("ix_sup_comm_ticket_created", "ticket_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("platform_support_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    author_role: Mapped[str] = mapped_column(String(48), default="CUSTOMER", nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)


class PlatformSupportAttachment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """RLS-enforced support ticket attachment metadata backed by private S3 storage."""

    __tablename__ = "platform_support_attachments"
    __table_args__ = (Index("ix_sup_att_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("platform_support_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    s3_key: Mapped[str] = mapped_column(String(500), nullable=False)
    scan_status: Mapped[str] = mapped_column(
        String(48), default="SCAN_SKIPPED_UNCONFIGURED", nullable=False
    )
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PlatformSlaPolicy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Configurable Support SLA policies supporting business hours and holiday calendars."""

    __tablename__ = "platform_sla_policies"

    policy_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    first_response_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    resolution_minutes: Mapped[int] = mapped_column(Integer, default=480, nullable=False)
    business_hours_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    business_start_hour: Mapped[int] = mapped_column(Integer, default=9, nullable=False)
    business_end_hour: Mapped[int] = mapped_column(Integer, default=18, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    holidays_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class PlatformSlaEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """RLS-enforced SLA evaluation events per support ticket."""

    __tablename__ = "platform_sla_events"
    __table_args__ = (Index("ix_sla_evt_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("platform_support_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sla_policy_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("platform_sla_policies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    target_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    elapsed_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_breached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class PlatformRestoreRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Guarded backup restore readiness and execution ledger."""

    __tablename__ = "platform_restore_records"
    __table_args__ = (Index("ix_restore_env_created", "environment_key", desc("created_at")),)

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    backup_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("platform_backup_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default=RestoreStatus.REQUESTED.value, nullable=False, index=True
    )
    confirmation_phrase_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    steps_log_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformOperationalConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Audited runtime operational configuration separated from infrastructure secrets."""

    __tablename__ = "platform_operational_configs"
    __table_args__ = (
        UniqueConstraint("config_key", "environment_key", name="uq_op_config_key_env"),
    )

    config_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    category: Mapped[str] = mapped_column(
        String(48), default="MONITORING", nullable=False, index=True
    )
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_runtime_safe: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class PlatformMaintenanceAnnouncement(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Customer-safe scheduled maintenance announcements published to the Status Page."""

    __tablename__ = "platform_maintenance_announcements"
    __table_args__ = (Index("ix_maint_env_start", "environment_key", desc("scheduled_start_at")),)

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=MaintenanceStatus.SCHEDULED.value, nullable=False, index=True
    )
    affected_services_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    scheduled_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class UrlThreatAnalysis(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Automated URL phishing & threat analysis records with IOCs and SOAR routing."""

    __tablename__ = "url_threat_analyses"
    __table_args__ = (
        Index("ix_url_threat_org_created", "organization_id", desc("created_at")),
        Index("ix_url_threat_env_sev", "environment_key", "severity", desc("created_at")),
    )

    environment_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    submitted_url: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_url: Mapped[str] = mapped_column(Text, nullable=False)
    final_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_channel: Mapped[str] = mapped_column(
        String(32), default="manual", nullable=False, index=True
    )
    engine_mode: Mapped[str] = mapped_column(String(32), default="hybrid", nullable=False)
    engine_used: Mapped[str] = mapped_column(String(32), default="socionai_native", nullable=False)
    verdict: Mapped[str] = mapped_column(String(24), default="SAFE", nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="LOW", nullable=False, index=True)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    redirect_chain_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    iocs_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    notified_channels_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="COMPLETED", nullable=False, index=True)
    security_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("platform_security_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    related_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("platform_incidents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
