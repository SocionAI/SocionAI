"""
SQLAlchemy 2.0 ORM Models for Consolidated Analytics, BI & Enterprise Reporting (Prompt 34).

Global Catalog Tables:
  - analytics_metric_definitions
  - bi_report_templates

Tenant-Scoped Tables (PostgreSQL ENABLE + FORCE ROW LEVEL SECURITY on organization_id):
  - analytics_daily_rollups
  - analytics_sync_runs
  - analytics_settings
  - bi_report_definitions
  - bi_report_executions
  - bi_scheduled_reports
  - bi_report_recipients
  - analytics_ai_insights
  - analytics_audit_logs
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class AnalyticsMetricDefinition(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized enterprise analytics metric catalog across all connected platforms."""

    __tablename__ = "analytics_metric_definitions"
    __table_args__ = (UniqueConstraint("metric_key", name="uq_analytics_metric_def_key"),)

    metric_key: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(32), default="count", nullable=False)
    aggregation_type: Mapped[str] = mapped_column(String(32), default="SUM", nullable=False)
    supported_providers_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_financial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_advertising: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class BiReportTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Reusable enterprise report template definitions (system & curated)."""

    __tablename__ = "bi_report_templates"
    __table_args__ = (UniqueConstraint("template_key", name="uq_bi_report_template_key"),)

    template_key: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AnalyticsDailyRollup(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Timezone-aware, currency-safe daily metric rollups keyed idempotently per scope.
    Reuses upstream provider data without duplicating full raw tables.
    """

    __tablename__ = "analytics_daily_rollups"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "provider_key",
            "scope_key",
            "metric_key",
            "rollup_date",
            name="uq_analytics_rollup_idempotent",
        ),
        Index("ix_analytics_rollups_org_created", "organization_id", desc("created_at")),
        Index(
            "ix_analytics_rollups_query",
            "organization_id",
            "provider_key",
            "metric_key",
            "rollup_date",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider_key: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    external_account_id: Mapped[str] = mapped_column(String(160), default="org", nullable=False)
    scope_key: Mapped[str] = mapped_column(String(255), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    rollup_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    currency_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    metric_value: Mapped[Decimal] = mapped_column(
        Numeric(20, 6), default=Decimal("0"), nullable=False
    )
    numerator_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    denominator_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    availability_status: Mapped[str] = mapped_column(
        String(40), default="AVAILABLE", nullable=False
    )
    freshness_status: Mapped[str] = mapped_column(String(32), default="FRESH", nullable=False)
    source_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dimensions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AnalyticsSyncRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-organization, per-provider incremental analytics sync & freshness audit history."""

    __tablename__ = "analytics_sync_runs"
    __table_args__ = (
        Index("ix_analytics_sync_runs_org_created", "organization_id", desc("created_at")),
        Index("ix_analytics_sync_runs_lookup", "organization_id", "provider_key", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_key: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_account_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="SUCCEEDED", nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rate_limit_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    freshness_lag_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnalyticsSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tenant-level analytics governance & AI Insights opt-in/out configuration."""

    __tablename__ = "analytics_settings"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_analytics_settings_org"),
        Index("ix_analytics_settings_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ai_insights_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    default_currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class BiReportDefinition(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Saved custom BI report configurations built from templates or custom sections."""

    __tablename__ = "bi_report_definitions"
    __table_args__ = (
        Index("ix_bi_report_defs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    template_key: Mapped[str | None] = mapped_column(String(96), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class BiScheduledReport(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Recurring scheduled report delivery definitions with idempotency tracking."""

    __tablename__ = "bi_scheduled_reports"
    __table_args__ = (
        Index("ix_bi_sched_reports_org_created", "organization_id", desc("created_at")),
        Index("ix_bi_sched_reports_due", "is_active", "next_run_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_definition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bi_report_definitions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    frequency: Mapped[str] = mapped_column(String(32), default="WEEKLY", nullable=False)
    cron_expression: Mapped[str | None] = mapped_column(String(64), nullable=True)
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), default="PDF", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    idempotency_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class BiReportRecipient(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Authorized recipients for scheduled BI report email delivery."""

    __tablename__ = "bi_report_recipients"
    __table_args__ = (
        UniqueConstraint(
            "scheduled_report_id",
            "email",
            name="uq_bi_report_recipient_email",
        ),
        Index("ix_bi_report_recips_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scheduled_report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bi_scheduled_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recipient_type: Mapped[str] = mapped_column(String(32), default="USER", nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BiReportExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Execution history & private S3 artifact metadata for generated BI reports."""

    __tablename__ = "bi_report_executions"
    __table_args__ = (
        Index("ix_bi_report_execs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_definition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bi_report_definitions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scheduled_report_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bi_scheduled_reports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    export_format: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnalyticsAiInsight(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Grounded AI-assisted BI summaries and observations with FinOps usage metering."""

    __tablename__ = "analytics_ai_insights"
    __table_args__ = (
        Index("ix_analytics_ai_insights_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider_key: Mapped[str | None] = mapped_column(String(48), nullable=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    observations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    recommendations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    supporting_metrics_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    ai_provider_key: Mapped[str] = mapped_column(String(48), default="sandbox", nullable=False)
    model_key: Mapped[str] = mapped_column(String(96), default="sandbox-bi-v1", nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class AnalyticsAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable tenant-scoped audit trail for BI reports, schedules, exports, and AI insights."""

    __tablename__ = "analytics_audit_logs"
    __table_args__ = (
        Index("ix_analytics_audit_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(96), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
