"""
SQLAlchemy 2.0 Declarative Models for Google Analytics 4 (GA4) Integration.
All 8 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS),
explicit B-tree FK indexes, composite (organization_id, created_at DESC) indexes,
UTC timestamps, high-precision numeric metrics, currency isolation, and freshness tracking.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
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

# ── Enumerations ──────────────────────────────────────────────────────────────


class GA4ServiceLevel(str, enum.Enum):
    STANDARD = "GOOGLE_ANALYTICS_STANDARD"
    ANALYTICS_360 = "GOOGLE_ANALYTICS_360"


class GA4PropertyAccessStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    UNAVAILABLE = "UNAVAILABLE"
    DISCONNECTED = "DISCONNECTED"


class GA4StreamType(str, enum.Enum):
    WEB_DATA_STREAM = "WEB_DATA_STREAM"
    IOS_APP_DATA_STREAM = "IOS_APP_DATA_STREAM"
    ANDROID_APP_DATA_STREAM = "ANDROID_APP_DATA_STREAM"


class GA4ReportCategory(str, enum.Enum):
    STANDARD = "STANDARD"
    ACQUISITION = "ACQUISITION"
    ENGAGEMENT = "ENGAGEMENT"
    BEHAVIOR = "BEHAVIOR"
    CONVERSIONS = "CONVERSIONS"
    ECOMMERCE = "ECOMMERCE"
    REALTIME = "REALTIME"
    CUSTOM = "CUSTOM"
    GOOGLE_ADS_ATTRIBUTION = "GOOGLE_ADS_ATTRIBUTION"


class GA4ReportExecutionStatus(str, enum.Enum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    QUOTA_LIMITED = "QUOTA_LIMITED"
    PERMISSION_DENIED = "PERMISSION_DENIED"


class GA4ScheduleFrequency(str, enum.Enum):
    MANUAL = "MANUAL"
    HOURLY = "HOURLY"
    DAILY = "DAILY"


# ── Models ────────────────────────────────────────────────────────────────────


class GoogleAnalyticsAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Discovered GA4 account accessible via Google Analytics Admin API v1beta."""

    __tablename__ = "google_analytics_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "account_id", name="uq_ga4_acct_org_aid"),
        Index("ix_ga4_accounts_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("external_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    account_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    region_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class GoogleAnalyticsProperty(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Connected GA4 Property with Admin metadata, quotas, currency/timezone & freshness."""

    __tablename__ = "google_analytics_properties"
    __table_args__ = (
        UniqueConstraint("organization_id", "property_id", name="uq_ga4_prop_org_pid"),
        Index("ix_ga4_props_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_analytics_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(128), nullable=False)
    parent_account_id: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    property_type: Mapped[str] = mapped_column(
        String(64), default="PROPERTY_TYPE_ORDINARY", nullable=False
    )
    service_level: Mapped[str] = mapped_column(
        String(64), default=GA4ServiceLevel.STANDARD.value, nullable=False
    )
    time_zone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    currency_code: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    industry_category: Mapped[str | None] = mapped_column(String(128), nullable=True)
    property_create_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ecommerce_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    google_signals_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_insufficient_permissions: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    access_status: Mapped[str] = mapped_column(
        String(40), default=GA4PropertyAccessStatus.ACTIVE.value, nullable=False
    )
    data_retention_event_ttl: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_data_freshness_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    freshness_lag_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    custom_dimensions_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    custom_metrics_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    key_events_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    google_ads_links_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class GoogleAnalyticsBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a GA4 Property to a SocionAI Business, optional Branch, website URL or mobile app."""

    __tablename__ = "google_analytics_business_mappings"
    __table_args__ = (Index("ix_ga4_biz_map_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    google_analytics_property_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    website_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    app_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mapping_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class GoogleAnalyticsDataStream(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """GA4 Web, iOS, or Android Data Stream discovered via Admin API v1beta."""

    __tablename__ = "google_analytics_data_streams"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_analytics_property_db_id",
            "stream_id",
            name="uq_ga4_stream_org_prop_sid",
        ),
        Index("ix_ga4_streams_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_analytics_property_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stream_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(160), nullable=False)
    stream_type: Mapped[str] = mapped_column(
        String(40), default=GA4StreamType.WEB_DATA_STREAM.value, nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    measurement_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    firebase_app_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    default_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    enhanced_measurement_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    stream_create_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class GoogleAnalyticsReportDefinition(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Reusable, compatibility-verified saved GA4 custom/scheduled report definition."""

    __tablename__ = "google_analytics_report_definitions"
    __table_args__ = (Index("ix_ga4_rep_defs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_analytics_property_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_category: Mapped[str] = mapped_column(
        String(40), default=GA4ReportCategory.CUSTOM.value, nullable=False
    )
    dimensions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    metrics_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    date_range_start: Mapped[str] = mapped_column(String(32), nullable=False)
    date_range_end: Mapped[str] = mapped_column(String(32), nullable=False)
    dimension_filter_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    order_bys_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    row_limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    compatibility_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    compatibility_warnings_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    is_scheduled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    schedule_frequency: Mapped[str] = mapped_column(
        String(32), default=GA4ScheduleFrequency.MANUAL.value, nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    last_executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class GoogleAnalyticsReportExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Audit and quota telemetry ledger for every Data API historical/realtime run."""

    __tablename__ = "google_analytics_report_executions"
    __table_args__ = (Index("ix_ga4_rep_exec_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_analytics_property_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_definition_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_report_definitions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    execution_mode: Mapped[str] = mapped_column(
        String(40), default=GA4ReportCategory.STANDARD.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=GA4ReportExecutionStatus.COMPLETED.value, nullable=False
    )
    date_range_start: Mapped[str | None] = mapped_column(String(32), nullable=True)
    date_range_end: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dimensions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    metrics_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    core_tokens_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    core_tokens_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    realtime_tokens_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    realtime_tokens_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subject_to_thresholding: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_sampled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    data_loss_from_other_row: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    data_freshness_note: Mapped[str] = mapped_column(
        String(255),
        default="GA4 standard historical reports carry 24-48h processing latency.",
        nullable=False,
    )
    property_timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    property_currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    executed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class GoogleAnalyticsMetricRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized GA4 fact records preserving source, property, business/branch, currency & freshness."""

    __tablename__ = "google_analytics_metric_records"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_analytics_property_db_id",
            "report_category",
            "metric_name",
            "reporting_period_start",
            "reporting_period_end",
            "dimension_fingerprint",
            "is_realtime",
            name="uq_ga4_metric_idempotent_row",
        ),
        Index("ix_ga4_metrics_org_created", "organization_id", desc("created_at")),
        Index("ix_ga4_metrics_prop_cat", "google_analytics_property_db_id", "report_category"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_analytics_property_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_report_executions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider_key: Mapped[str] = mapped_column(
        String(32), default="google_analytics", nullable=False
    )
    property_id: Mapped[str] = mapped_column(String(64), nullable=False)
    report_category: Mapped[str] = mapped_column(
        String(40), default=GA4ReportCategory.STANDARD.value, nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    dimensions_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    dimension_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    reporting_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    reporting_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_realtime: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    currency_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    data_source: Mapped[str] = mapped_column(
        String(64), default="GA4_DATA_API_V1BETA", nullable=False
    )
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    freshness_note: Mapped[str] = mapped_column(
        String(255),
        default="GA4 standard historical reports carry 24-48h processing latency.",
        nullable=False,
    )
    is_thresholded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class GoogleAnalyticsSyncCheckpoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Quota-aware synchronization checkpoint per GA4 property and sync scope."""

    __tablename__ = "google_analytics_sync_checkpoints"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_analytics_property_db_id",
            "sync_scope",
            name="uq_ga4_sync_ckpt",
        ),
        Index("ix_ga4_ckpt_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_analytics_property_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("google_analytics_properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sync_scope: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="READY", nullable=False)
    last_synced_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    core_tokens_used_today: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    core_tokens_limit_daily: Mapped[int] = mapped_column(Integer, default=200000, nullable=False)
    realtime_tokens_used_hour: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    backoff_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
