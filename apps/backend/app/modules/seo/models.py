"""
SQLAlchemy 2.0 Declarative Models for Enterprise SEO & Social Media Optimization (Prompt 36).

All 21 tenant-scoped tables enforce `organization_id` + PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY`,
explicit foreign-key B-tree indexes, composite `(organization_id, created_at DESC)` indexes,
and reuse existing `organizations`, `businesses`, `business_locations`, `integration_connections`,
`google_analytics_properties`, `google_business_locations`, `ai_generated_contents`, and
Prompt 34 `bi_report_*` structures without duplicating upstream tables.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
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
from app.modules.business import models as _business_models  # noqa: F401
from app.modules.identity import models as _identity_models  # noqa: F401
from app.modules.integrations import models as _integrations_models  # noqa: F401
from app.modules.tenancy import models as _tenancy_models  # noqa: F401

# ── Enumerations ──────────────────────────────────────────────────────────────


class PreferredDomainMode(str, enum.Enum):
    HTTPS_WWW = "HTTPS_WWW"
    HTTPS_APEX = "HTTPS_APEX"
    ANY_HTTPS = "ANY_HTTPS"


class DomainVerificationMethod(str, enum.Enum):
    DNS_TXT = "DNS_TXT"
    HTML_FILE = "HTML_FILE"
    META_TAG = "META_TAG"


class DomainVerificationStatus(str, enum.Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class KeywordIntentCategory(str, enum.Enum):
    BRANDED = "BRANDED"
    NON_BRANDED = "NON_BRANDED"
    INFORMATIONAL = "INFORMATIONAL"
    COMMERCIAL = "COMMERCIAL"
    TRANSACTIONAL = "TRANSACTIONAL"
    LOCAL = "LOCAL"
    COMPETITOR = "COMPETITOR"


class KeywordStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    OPPORTUNITY = "OPPORTUNITY"
    ARCHIVED = "ARCHIVED"


class MetricProvenanceType(str, enum.Enum):
    MEASURED = "MEASURED"
    ESTIMATED = "ESTIMATED"
    UNAVAILABLE = "UNAVAILABLE"


class SeoAuditJobStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class SeoIssueCategory(str, enum.Enum):
    TECHNICAL = "TECHNICAL"
    ON_PAGE = "ON_PAGE"
    STRUCTURED_DATA = "STRUCTURED_DATA"
    ACCESSIBILITY_UX = "ACCESSIBILITY_UX"
    LOCAL_SEO = "LOCAL_SEO"
    SMO = "SMO"


class SeoIssueSeverity(str, enum.Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class SeoRecommendationStatus(str, enum.Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class SeoRecommendationPriority(str, enum.Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class SeoAuditScheduleFrequency(str, enum.Enum):
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    BIWEEKLY = "BIWEEKLY"
    MONTHLY = "MONTHLY"


# ── 1. SEO Settings & Backlink Provider Configuration ─────────────────────────


class SeoSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tenant- and admin-governed SEO/SMO configuration, crawler caps & retention."""

    __tablename__ = "seo_settings"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_seo_settings_org"),
        Index("ix_seo_settings_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    default_max_crawl_pages: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    default_max_crawl_depth: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    default_crawl_rate_rps: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), default=Decimal("2.00"), nullable=False
    )
    default_request_timeout_seconds: Mapped[int] = mapped_column(
        Integer, default=10, nullable=False
    )
    default_max_response_bytes: Mapped[int] = mapped_column(
        Integer, default=2_097_152, nullable=False
    )
    respect_robots_txt: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_optimization_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    recommendation_min_severity: Mapped[str] = mapped_column(
        String(20), default=SeoIssueSeverity.LOW.value, nullable=False
    )
    keyword_tracking_provider: Mapped[str] = mapped_column(
        String(64), default="gsc_gbp_ads", nullable=False
    )
    backlink_provider_key: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    data_retention_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False)
    usage_limits_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    audit_config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class SeoBacklinkProviderConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Encrypted configuration for an authorized external backlink or keyword data provider."""

    __tablename__ = "seo_backlink_providers"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider_key", name="uq_seo_bl_provider_org_key"),
        Index("ix_seo_bl_providers_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    api_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    encrypted_api_key: Mapped[bytes | None] = mapped_column(nullable=True)
    key_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    api_key_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="UNCONFIGURED", nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


# ── 2. SEO Projects, Websites & Domain Ownership Verification ─────────────────


class SeoProject(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Logical SEO/SMO workspace associated with a Business and Brand."""

    __tablename__ = "seo_projects"
    __table_args__ = (Index("ix_seo_projects_org_created", "organization_id", desc("created_at")),)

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
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_country: Mapped[str] = mapped_column(String(8), default="US", nullable=False)
    default_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False, index=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class SeoWebsite(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Registered customer website property linked to Business, Locations, GSC & GA4."""

    __tablename__ = "seo_websites"
    __table_args__ = (
        UniqueConstraint("organization_id", "normalized_url", name="uq_seo_websites_org_url"),
        Index("ix_seo_websites_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    website_url: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(500), nullable=False)
    primary_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    preferred_domain_mode: Mapped[str] = mapped_column(
        String(32), default=PreferredDomainMode.HTTPS_WWW.value, nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default=DomainVerificationStatus.PENDING.value, nullable=False, index=True
    )
    gsc_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    gsc_site_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ga4_property_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_analytics_properties.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sitemap_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    robots_txt_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    seo_settings_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_audit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latest_health_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class SeoWebsiteLocationLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Associates a website with multiple BusinessLocations for multi-branch SEO."""

    __tablename__ = "seo_website_locations"
    __table_args__ = (
        UniqueConstraint("website_id", "location_id", name="uq_seo_website_location"),
        Index("ix_seo_website_locs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_page_url: Mapped[str | None] = mapped_column(String(500), nullable=True)


class SeoDomain(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Managed domain properties bound to a website with ownership status."""

    __tablename__ = "seo_domains"
    __table_args__ = (
        UniqueConstraint("organization_id", "domain_name", name="uq_seo_domains_org_name"),
        Index("ix_seo_domains_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preferred_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default=DomainVerificationStatus.PENDING.value, nullable=False, index=True
    )
    verified_method: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SeoDomainVerification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Domain ownership challenge & verification execution attempts."""

    __tablename__ = "seo_domain_verifications"
    __table_args__ = (Index("ix_seo_dom_verif_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_domains.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    challenge_token: Mapped[str] = mapped_column(String(128), nullable=False)
    expected_record_target: Mapped[str] = mapped_column(String(500), nullable=False)
    expected_record_value: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=DomainVerificationStatus.PENDING.value, nullable=False, index=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── 3. Keyword Research, Grouping & Observations ──────────────────────────────


class SeoKeywordGroup(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Logical keyword cluster tied to a website or business."""

    __tablename__ = "seo_keyword_groups"
    __table_args__ = (
        UniqueConstraint("organization_id", "website_id", "name", name="uq_seo_kw_grp_site_name"),
        Index("ix_seo_kw_groups_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    intent_category: Mapped[str] = mapped_column(
        String(32), default=KeywordIntentCategory.NON_BRANDED.value, nullable=False
    )


class SeoKeyword(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tracked SEO keyword with intent, geo/device targets & latest measured/unavailable metrics."""

    __tablename__ = "seo_keywords"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "website_id",
            "keyword_normalized",
            "country_code",
            "device_type",
            name="uq_seo_kw_site_norm_geo_dev",
        ),
        Index("ix_seo_keywords_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword_group_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_keyword_groups.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    keyword_text: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    keyword_normalized: Mapped[str] = mapped_column(String(255), nullable=False)
    intent_category: Mapped[str] = mapped_column(
        String(32), default=KeywordIntentCategory.NON_BRANDED.value, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=KeywordStatus.ACTIVE.value, nullable=False, index=True
    )
    target_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    country_code: Mapped[str] = mapped_column(String(8), default="ALL", nullable=False)
    device_type: Mapped[str] = mapped_column(String(24), default="ALL", nullable=False)
    language_code: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    latest_clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latest_impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latest_ctr: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    latest_avg_position: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    latest_search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latest_difficulty: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    volume_provenance: Mapped[str] = mapped_column(
        String(24), default=MetricProvenanceType.UNAVAILABLE.value, nullable=False
    )
    position_provenance: Mapped[str] = mapped_column(
        String(24), default=MetricProvenanceType.UNAVAILABLE.value, nullable=False
    )
    data_source: Mapped[str] = mapped_column(String(64), default="UNAVAILABLE", nullable=False)
    last_observed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SeoKeywordObservation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Historical keyword performance observations (GSC, GBP, Google Ads, or provider)."""

    __tablename__ = "seo_keyword_observations"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "keyword_id",
            "observed_date",
            "data_source",
            name="uq_seo_kw_obs_daily_src",
        ),
        Index("ix_seo_kw_obs_org_created", "organization_id", desc("created_at")),
        Index("ix_seo_kw_obs_kw_date", "keyword_id", "observed_date"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_keywords.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    observed_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    provenance_type: Mapped[str] = mapped_column(
        String(24), default=MetricProvenanceType.MEASURED.value, nullable=False
    )
    clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ctr: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    avg_position: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    keyword_difficulty: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── 4. Website Crawler, Scheduled Audits, Audit Results & Issues ──────────────


class SeoAuditSchedule(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable recurring website audit schedule."""

    __tablename__ = "seo_audit_schedules"
    __table_args__ = (
        Index("ix_seo_audit_sched_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    frequency: Mapped[str] = mapped_column(
        String(32), default=SeoAuditScheduleFrequency.WEEKLY.value, nullable=False
    )
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    max_pages: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    max_depth: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    respect_robots_txt: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class SeoAuditJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Website crawl & audit execution job."""

    __tablename__ = "seo_audit_jobs"
    __table_args__ = (
        Index("ix_seo_audit_jobs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_audit_schedules.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    trigger_type: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=SeoAuditJobStatus.QUEUED.value, nullable=False, index=True
    )
    seed_url: Mapped[str] = mapped_column(String(500), nullable=False)
    max_pages: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    max_depth: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    respect_robots_txt: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    pages_crawled: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pages_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    issues_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_issues: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    overall_health_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class SeoAuditExecutionLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Structured crawler execution log per URL / event."""

    __tablename__ = "seo_audit_execution_logs"
    __table_args__ = (
        Index("ix_seo_audit_logs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    audit_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_audit_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level: Mapped[str] = mapped_column(String(16), default="INFO", nullable=False)
    event_code: Mapped[str] = mapped_column(String(64), nullable=False)
    target_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SeoAuditResult(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Category-level heuristic SEO audit summary for a completed audit job."""

    __tablename__ = "seo_audit_results"
    __table_args__ = (
        UniqueConstraint("audit_job_id", name="uq_seo_audit_result_job"),
        Index("ix_seo_audit_res_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    audit_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_audit_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    score_disclaimer: Mapped[str] = mapped_column(
        String(300),
        default="SocionAI Heuristic Site Health Score — not an official Google ranking score.",
        nullable=False,
    )
    overall_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    technical_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    on_page_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    structured_data_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accessibility_ux_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    robots_txt_present: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sitemap_present: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    https_enforced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SeoPageSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Crawled page-level metadata, structured data, and on-page SEO inventory."""

    __tablename__ = "seo_page_snapshots"
    __table_args__ = (
        Index("ix_seo_page_snaps_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    audit_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_audit_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    crawl_depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    h1_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    images_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    images_missing_alt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    internal_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    external_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_indexable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    has_viewport_meta: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    open_graph_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    twitter_card_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    structured_data_types_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    analysis_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SeoIssue(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Detected Technical, On-Page, Structured Data, or Accessibility SEO issue."""

    __tablename__ = "seo_issues"
    __table_args__ = (Index("ix_seo_issues_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    audit_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_audit_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rule_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    affected_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    recommended_fix: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── 5. Recommendations & Resolution History ───────────────────────────────────


class SeoRecommendation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Deduplicated actionable SEO/SMO recommendation with operator workflow."""

    __tablename__ = "seo_recommendations"
    __table_args__ = (Index("ix_seo_recs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    affected_resource: Mapped[str] = mapped_column(String(500), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(
        String(16), default=SeoRecommendationPriority.MEDIUM.value, nullable=False, index=True
    )
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=SeoRecommendationStatus.OPEN.value, nullable=False, index=True
    )
    dedup_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SeoRecommendationHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable status/assignment/note audit history for a recommendation."""

    __tablename__ = "seo_recommendation_history"
    __table_args__ = (Index("ix_seo_rec_hist_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_recommendations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_status: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


# ── 6. Competitor Domains, Backlinks & Social Media Optimization (SMO) ────────


class SeoCompetitorDomain(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tracked public competitor domain associated with a business or location."""

    __tablename__ = "seo_competitor_domains"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "business_id", "competitor_domain", name="uq_seo_comp_org_biz_dom"
        ),
        Index("ix_seo_competitors_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    competitor_name: Mapped[str] = mapped_column(String(200), nullable=False)
    competitor_domain: Mapped[str] = mapped_column(String(255), nullable=False)
    competitor_url: Mapped[str] = mapped_column(String(500), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_analyzed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    latest_health_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latest_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SeoCompetitorAuditSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Publicly observed competitor metadata, topics & performance indicator history."""

    __tablename__ = "seo_competitor_snapshots"
    __table_args__ = (
        Index("ix_seo_comp_snaps_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    competitor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_competitor_domains.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_source: Mapped[str] = mapped_column(
        String(64), default="PUBLIC_HTTP_METADATA", nullable=False
    )
    limitations_note: Mapped[str] = mapped_column(
        String(400),
        default="Includes publicly accessible metadata and page indicators only; private competitor analytics are unavailable.",
        nullable=False,
    )
    page_title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    content_topics_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    structured_data_types_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    heuristic_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    indicators_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SeoBacklinkObservation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Backlink records supplied strictly by an authorized backlink provider adapter."""

    __tablename__ = "seo_backlink_observations"
    __table_args__ = (Index("ix_seo_backlinks_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    website_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("seo_websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    referring_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    target_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    anchor_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    link_type: Mapped[str] = mapped_column(String(32), default="DOFOLLOW", nullable=False)
    link_status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SeoSocialOptimizationReport(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Platform-specific Social Media Optimization (SMO) profile & content health snapshot."""

    __tablename__ = "seo_social_optimization_reports"
    __table_args__ = (
        Index("ix_seo_smo_reports_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    account_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    profile_completeness_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    publishing_consistency_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    discoverability_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    posts_last_30d: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engagement_rate_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    bio_recommendations_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    hashtag_suggestions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    media_recommendations_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    link_optimization_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    findings_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    limitations_note: Mapped[str] = mapped_column(
        String(400),
        default="Evaluated from verified connected account metadata and observed publishing/engagement data; no private algorithm weights or reach guarantees claimed.",
        nullable=False,
    )


class SeoAuditLog(Base, UUIDPrimaryKeyMixin):
    """Immutable SEO/SMO domain audit log."""

    __tablename__ = "seo_audit_logs"
    __table_args__ = (Index("ix_seo_audit_log_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
