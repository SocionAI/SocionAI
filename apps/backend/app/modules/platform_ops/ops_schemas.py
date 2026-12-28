"""
Pydantic v2 DTOs for Prompt 38:
Enterprise Control Center, Service & Infrastructure Monitoring, APM, Centralized Logging,
Incident Management, Alert Rules & Notifications, Background Jobs, Integration Health,
Security Operations & Consolidated Audit, Support Comments/Attachments/SLA,
Backup Validation & Restore Safeguards, Operational Configs, Usage Governance & Status Page.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ServiceProbeDTO(BaseModel):
    service_key: str
    service_name: str
    environment_key: str
    status: str  # HEALTHY, DEGRADED, UNHEALTHY, UNAVAILABLE
    available: bool
    response_time_ms: float | None = None
    error_rate_pct: float | None = None
    restart_count: int | None = None
    cpu_pct: float | None = None
    memory_mb: float | None = None
    queue_depth: int | None = None
    details: str
    checked_at: datetime


class ServiceHealthHistoryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    service_key: str
    service_name: str
    status: str
    response_time_ms: float | None = None
    error_rate_pct: float | None = None
    details_json: dict[str, Any] = Field(default_factory=dict)
    checked_at: datetime


class FrontendErrorReportDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    application: str = Field(pattern="^(web-admin|web-customer|mobile)$")
    endpoint: str = Field(min_length=1, max_length=255)
    error_category: str = Field(default="FRONTEND_ERROR", max_length=64)
    message: str = Field(min_length=2, max_length=1000)
    duration_ms: float = Field(default=0.0, ge=0.0)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class OperationalLogCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(default="DEV", pattern="^(DEV|QA|PROD)$")
    log_category: str = Field(
        default="APP",
        pattern="^(APP|API|WORKER|INTEGRATION|AUTH|SECURITY|DEPLOYMENT|DATABASE)$",
    )
    severity: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    service_key: str = Field(min_length=2, max_length=64)
    correlation_id: str | None = Field(default=None, max_length=120)
    message: str = Field(min_length=2, max_length=4000)
    context_json: dict[str, Any] = Field(default_factory=dict)


class OperationalLogDTO(BaseModel):
    id: uuid.UUID | None = None
    environment_key: str
    log_category: str
    severity: str
    service_key: str
    correlation_id: str | None = None
    request_id: str | None = None
    error_group_key: str | None = None
    message: str
    context_json: dict[str, Any] = Field(default_factory=dict)
    recorded_at: datetime


class AlertRuleUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_key: str = Field(min_length=2, max_length=80)
    environment_key: str = Field(default="DEV", pattern="^(DEV|QA|PROD)$")
    name: str = Field(min_length=3, max_length=160)
    category: str = Field(min_length=2, max_length=48)
    condition_type: str = Field(min_length=2, max_length=64)
    threshold_value: float = Field(default=1.0, ge=0.0)
    window_seconds: int = Field(default=300, ge=30, le=86400)
    severity: str = Field(default="WARNING", pattern="^(INFO|WARNING|ERROR|CRITICAL)$")
    cooldown_seconds: int = Field(default=900, ge=60, le=86400)
    channels_json: list[str] = Field(default_factory=lambda: ["IN_APP"])
    escalation_minutes: int = Field(default=30, ge=5, le=1440)
    is_enabled: bool = True


class PlatformAlertRuleDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    rule_key: str
    name: str
    category: str
    condition_type: str
    threshold_value: float
    window_seconds: int
    severity: str
    cooldown_seconds: int
    channels_json: list[str] = Field(default_factory=list)
    escalation_minutes: int
    is_enabled: bool
    updated_at: datetime


class PlatformAlertNotificationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    channel: str
    recipient: str
    status: str
    error_message: str | None = None
    sent_at: datetime


class IncidentCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(default="DEV", pattern="^(DEV|QA|PROD)$")
    title: str = Field(min_length=4, max_length=200)
    category: str = Field(
        default="API_FAILURE",
        pattern="^(APPLICATION_OUTAGE|API_FAILURE|DATABASE_ISSUE|INTEGRATION_FAILURE|SECURITY_INCIDENT|PERFORMANCE_DEGRADATION|BACKGROUND_JOB_FAILURE|EMAIL_DELIVERY_FAILURE|STORAGE_ISSUE|DEPLOYMENT_FAILURE)$",
    )
    severity: str = Field(
        default="SEV3_MEDIUM",
        pattern="^(SEV1_CRITICAL|SEV2_HIGH|SEV3_MEDIUM|SEV4_LOW)$",
    )
    priority: str = Field(default="NORMAL", pattern="^(LOW|NORMAL|HIGH|URGENT)$")
    affected_services: list[str] = Field(default_factory=list, max_length=30)
    dedup_key: str | None = Field(default=None, max_length=120)
    source_alert_id: uuid.UUID | None = None
    assigned_to_user_id: uuid.UUID | None = None
    summary: str = Field(min_length=5, max_length=4000)
    is_customer_visible: bool = False
    customer_summary: str | None = Field(default=None, max_length=1000)


class IncidentUpdateActionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(
        default=None,
        pattern="^(DETECTED|ACKNOWLEDGED|INVESTIGATING|IDENTIFIED|MITIGATING|RESOLVED|CLOSED)$",
    )
    severity: str | None = Field(
        default=None,
        pattern="^(SEV1_CRITICAL|SEV2_HIGH|SEV3_MEDIUM|SEV4_LOW)$",
    )
    priority: str | None = Field(default=None, pattern="^(LOW|NORMAL|HIGH|URGENT)$")
    assigned_to_user_id: uuid.UUID | None = None
    root_cause_analysis: str | None = Field(default=None, max_length=4000)
    resolution_notes: str | None = Field(default=None, max_length=4000)
    post_incident_report: str | None = Field(default=None, max_length=8000)
    is_customer_visible: bool | None = None
    customer_summary: str | None = Field(default=None, max_length=1000)
    comment: str | None = Field(default=None, max_length=4000)
    is_internal_comment: bool = True


class PlatformIncidentUpdateDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    update_type: str
    status_snapshot: str
    body: str
    is_internal: bool
    created_at: datetime


class PlatformIncidentDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_number: str
    environment_key: str
    title: str
    category: str
    severity: str
    priority: str
    status: str
    affected_services_json: list[str] = Field(default_factory=list)
    dedup_key: str | None = None
    owner_user_id: uuid.UUID | None = None
    assigned_to_user_id: uuid.UUID | None = None
    source_alert_id: uuid.UUID | None = None
    summary: str
    root_cause_analysis: str | None = None
    resolution_notes: str | None = None
    post_incident_report: str | None = None
    is_customer_visible: bool
    customer_summary: str | None = None
    detected_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    updates: list[PlatformIncidentUpdateDTO] = Field(default_factory=list)


class BackgroundJobActionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


class SecurityEventCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(default="DEV", pattern="^(DEV|QA|PROD)$")
    event_type: str = Field(min_length=3, max_length=64)
    severity: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    target_user_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    ip_address: str | None = Field(default=None, max_length=64)
    details_json: dict[str, Any] = Field(default_factory=dict)


class PlatformSecurityEventDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    event_type: str
    severity: str
    actor_user_id: uuid.UUID | None = None
    target_user_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    details_json: dict[str, Any] = Field(default_factory=dict)
    related_incident_id: uuid.UUID | None = None
    recorded_at: datetime


class SecurityActionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=4, max_length=1000)
    confirmation_phrase: str | None = Field(default=None, max_length=64)


class SupportCommentCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=4000)
    is_internal: bool = False


class SupportAttachmentCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=3, max_length=120)
    file_size_bytes: int = Field(ge=1, le=26_214_400)
    sha256_digest: str = Field(min_length=16, max_length=128)
    s3_key: str = Field(min_length=3, max_length=500)
    is_internal: bool = False


class SupportCommentDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    ticket_id: uuid.UUID
    author_user_id: uuid.UUID | None = None
    author_role: str
    is_internal: bool
    body: str
    created_at: datetime


class SupportAttachmentDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    ticket_id: uuid.UUID
    uploaded_by_user_id: uuid.UUID | None = None
    filename: str
    content_type: str
    file_size_bytes: int
    sha256_digest: str
    s3_key: str
    scan_status: str
    is_internal: bool
    created_at: datetime


class SupportTicketEnhancedAdminUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(
        default=None,
        pattern="^(OPEN|ASSIGNED|IN_PROGRESS|WAITING_CUSTOMER|ESCALATED|RESOLVED|CLOSED)$",
    )
    priority: str | None = Field(default=None, pattern="^(LOW|NORMAL|HIGH|URGENT)$")
    assigned_admin_user_id: uuid.UUID | None = None
    related_incident_id: uuid.UUID | None = None
    resolution_notes: str | None = Field(default=None, max_length=4000)


class SlaPolicyUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_key: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=160)
    priority: str = Field(pattern="^(LOW|NORMAL|HIGH|URGENT)$")
    first_response_minutes: int = Field(ge=5, le=10080)
    resolution_minutes: int = Field(ge=15, le=43200)
    business_hours_only: bool = True
    business_start_hour: int = Field(default=9, ge=0, le=23)
    business_end_hour: int = Field(default=18, ge=1, le=24)
    timezone: str = Field(default="UTC", min_length=2, max_length=64)
    holidays_json: list[str] = Field(default_factory=list)
    is_active: bool = True


class PlatformSlaPolicyDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    policy_key: str
    name: str
    priority: str
    first_response_minutes: int
    resolution_minutes: int
    business_hours_only: bool
    business_start_hour: int
    business_end_hour: int
    timezone: str
    holidays_json: list[str] = Field(default_factory=list)
    is_active: bool
    updated_at: datetime


class RestoreRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(pattern="^(DEV|QA|PROD)$")
    backup_id: uuid.UUID
    confirmation_phrase: str | None = Field(default=None, max_length=64)
    verification_notes: str = Field(min_length=4, max_length=2000)


class PlatformRestoreRecordDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    backup_id: uuid.UUID
    requested_by_user_id: uuid.UUID | None = None
    approved_by_user_id: uuid.UUID | None = None
    status: str
    confirmation_phrase_verified: bool
    verification_notes: str | None = None
    steps_log_json: list[dict[str, Any]] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime | None = None


class OperationalConfigUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config_key: str = Field(min_length=2, max_length=80)
    environment_key: str = Field(default="DEV", pattern="^(DEV|QA|PROD)$")
    category: str = Field(default="MONITORING", min_length=2, max_length=48)
    value_json: dict[str, Any] = Field(default_factory=dict)
    description: str | None = Field(default=None, max_length=1000)


class PlatformOperationalConfigDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    config_key: str
    environment_key: str
    category: str
    value_json: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None
    is_runtime_safe: bool
    updated_at: datetime


class MaintenanceAnnouncementCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_key: str = Field(default="DEV", pattern="^(DEV|QA|PROD)$")
    title: str = Field(min_length=4, max_length=200)
    message: str = Field(min_length=5, max_length=4000)
    status: str = Field(
        default="SCHEDULED", pattern="^(SCHEDULED|IN_PROGRESS|COMPLETED|CANCELLED)$"
    )
    affected_services: list[str] = Field(default_factory=list, max_length=30)
    scheduled_start_at: datetime
    scheduled_end_at: datetime
    is_public: bool = True


class PlatformMaintenanceAnnouncementDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    title: str
    message: str
    status: str
    affected_services_json: list[str] = Field(default_factory=list)
    scheduled_start_at: datetime
    scheduled_end_at: datetime
    is_public: bool
    created_at: datetime


class UrlThreatAnalyzeRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=4, max_length=2048)
    environment_key: str | None = Field(default=None, pattern="^(DEV|QA|PROD|dev|qa|prod)$")
    organization_id: uuid.UUID | None = None
    engine_mode: str = Field(
        default="hybrid", pattern="^(hybrid|nixguard_ai|socionai_native|gbs_ai_native)$"
    )
    source_channel: str = Field(default="manual", min_length=2, max_length=32)
    auto_escalate: bool = True
    probe_live: bool = True


class UrlThreatWebhookPayloadDTO(BaseModel):
    model_config = ConfigDict(extra="allow")

    url: str = Field(min_length=4, max_length=2048)
    source_channel: str = Field(default="webhook", min_length=2, max_length=32)
    environment_key: str | None = Field(default=None, pattern="^(DEV|QA|PROD|dev|qa|prod)$")
    organization_id: uuid.UUID | None = None
    engine_mode: str = Field(
        default="hybrid", pattern="^(hybrid|nixguard_ai|socionai_native|gbs_ai_native)$"
    )
    auto_escalate: bool = True
    async_mode: bool = False


class UrlThreatAnalysisDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    environment_key: str
    organization_id: uuid.UUID | None = None
    submitted_url: str
    normalized_url: str
    final_url: str | None = None
    source_channel: str
    engine_mode: str
    engine_used: str
    verdict: str
    severity: str
    risk_score: int
    ai_summary: str
    redirect_chain_json: list[dict[str, Any]] = Field(default_factory=list)
    iocs_json: dict[str, Any] = Field(default_factory=dict)
    notified_channels_json: list[str] = Field(default_factory=list)
    status: str
    security_event_id: uuid.UUID | None = None
    related_incident_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
