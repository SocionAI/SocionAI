"""
SQLAlchemy 2.0 Declarative Models for Enterprise CRM, Lead Management & Customer Lifecycle (Prompt 35).

All 26 tenant-scoped tables enforce `organization_id` + PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY`,
explicit foreign-key B-tree indexes, composite `(organization_id, created_at DESC)` indexes,
and reuse existing `organizations`, `businesses`, `business_locations`, `business_product_services`,
`users`, `teams`, `campaigns`, `inbox_contacts`, `inbox_conversations`, `whatsapp_contacts`,
`whatsapp_messages`, and `email_delivery_logs` without duplicating core platform tables.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, timezone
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
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.business import models as _business_models  # noqa: F401
from app.modules.campaigns import models as _campaigns_models  # noqa: F401
from app.modules.identity import email_models as _email_models  # noqa: F401
from app.modules.identity import models as _identity_models  # noqa: F401
from app.modules.inbox import models as _inbox_models  # noqa: F401
from app.modules.integrations.whatsapp import models as _whatsapp_models  # noqa: F401
from app.modules.tenancy import models as _tenancy_models  # noqa: F401

# ── Enumerations ──────────────────────────────────────────────────────────────


class CrmLeadStatus(str, enum.Enum):
    NEW = "NEW"
    UNQUALIFIED = "UNQUALIFIED"
    QUALIFIED = "QUALIFIED"
    HIGH_PRIORITY = "HIGH_PRIORITY"
    NURTURING = "NURTURING"
    CONVERTED = "CONVERTED"
    LOST = "LOST"


class CrmCustomerStatus(str, enum.Enum):
    PROSPECT = "PROSPECT"
    CUSTOMER = "CUSTOMER"
    ACTIVE = "ACTIVE"
    REPEAT = "REPEAT"
    AT_RISK = "AT_RISK"
    INACTIVE = "INACTIVE"
    CHURNED = "CHURNED"


class CrmConsentStatus(str, enum.Enum):
    OPTED_IN = "OPTED_IN"
    OPTED_OUT = "OPTED_OUT"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"
    REVOKED = "REVOKED"


class CrmConsentChannel(str, enum.Enum):
    EMAIL = "EMAIL"
    WHATSAPP = "WHATSAPP"
    SMS = "SMS"
    SOCIAL = "SOCIAL"
    PHONE = "PHONE"
    MARKETING = "MARKETING"


class CrmLeadSourceChannel(str, enum.Enum):
    WEBSITE_FORM = "WEBSITE_FORM"
    LANDING_PAGE = "LANDING_PAGE"
    CAMPAIGN = "CAMPAIGN"
    FACEBOOK_LEAD_FORM = "FACEBOOK_LEAD_FORM"
    INSTAGRAM_LEAD_FORM = "INSTAGRAM_LEAD_FORM"
    WHATSAPP = "WHATSAPP"
    SOCIAL = "SOCIAL"
    GOOGLE_ADS = "GOOGLE_ADS"
    GBP = "GBP"
    MANUAL = "MANUAL"
    CSV_IMPORT = "CSV_IMPORT"
    API = "API"


class CrmScoringRuleType(str, enum.Enum):
    RULE = "RULE"
    ENGAGEMENT = "ENGAGEMENT"
    CAMPAIGN = "CAMPAIGN"
    COMPLETENESS = "COMPLETENESS"
    SOURCE_QUALITY = "SOURCE_QUALITY"
    CUSTOM = "CUSTOM"


class CrmPipelineStageType(str, enum.Enum):
    OPEN = "OPEN"
    WON = "WON"
    LOST = "LOST"


class CrmOpportunityStatus(str, enum.Enum):
    OPEN = "OPEN"
    WON = "WON"
    LOST = "LOST"


class CrmActivityType(str, enum.Enum):
    CALL = "CALL"
    MEETING = "MEETING"
    EMAIL = "EMAIL"
    WHATSAPP = "WHATSAPP"
    FOLLOW_UP = "FOLLOW_UP"
    TASK = "TASK"
    NOTE = "NOTE"
    REMINDER = "REMINDER"
    CUSTOM = "CUSTOM"


class CrmActivityStatus(str, enum.Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class CrmPriority(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class CrmSegmentMode(str, enum.Enum):
    DYNAMIC = "DYNAMIC"
    STATIC = "STATIC"


class CrmCustomFieldEntityType(str, enum.Enum):
    CONTACT = "CONTACT"
    COMPANY = "COMPANY"
    LEAD = "LEAD"
    OPPORTUNITY = "OPPORTUNITY"


class CrmCustomFieldType(str, enum.Enum):
    TEXT = "TEXT"
    NUMBER = "NUMBER"
    BOOLEAN = "BOOLEAN"
    DATE = "DATE"
    SELECT = "SELECT"
    MULTI_SELECT = "MULTI_SELECT"


class CrmJobStatus(str, enum.Enum):
    PENDING = "PENDING"
    VALIDATED = "VALIDATED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS"
    FAILED = "FAILED"


# ── Default Seed Definitions ──────────────────────────────────────────────────

DEFAULT_LIFECYCLE_STAGES: tuple[tuple[str, str, int], ...] = (
    ("VISITOR", "Visitor", 1),
    ("LEAD", "Lead", 2),
    ("MQL", "Marketing Qualified Lead", 3),
    ("SQL", "Sales Qualified Lead", 4),
    ("OPPORTUNITY", "Opportunity", 5),
    ("CUSTOMER", "Customer", 6),
    ("ACTIVE_CUSTOMER", "Active Customer", 7),
    ("REPEAT_CUSTOMER", "Repeat Customer", 8),
    ("AT_RISK", "At Risk", 9),
    ("INACTIVE", "Inactive", 10),
    ("CHURNED", "Churned", 11),
)

DEFAULT_AI_CAPABILITIES: dict[str, bool] = {
    "lead_summary": True,
    "interaction_summary": True,
    "suggested_actions": True,
    "draft_email": True,
    "draft_whatsapp": True,
    "lead_qualification": True,
    "opportunity_summary": True,
    "sentiment_analysis": True,
    "meeting_prep": True,
    "retention_suggestions": True,
}

DEFAULT_PIPELINE_STAGES: tuple[tuple[str, str, int, int, str, str], ...] = (
    ("PROSPECTING", "Prospecting", 1, 10, "OPEN", "#64748B"),
    ("QUALIFICATION", "Qualification", 2, 25, "OPEN", "#2563EB"),
    ("PROPOSAL", "Proposal", 3, 50, "OPEN", "#D97706"),
    ("NEGOTIATION", "Negotiation", 4, 75, "OPEN", "#EA580C"),
    ("CLOSED_WON", "Closed Won", 5, 100, "WON", "#16A34A"),
    ("CLOSED_LOST", "Closed Lost", 6, 0, "LOST", "#DC2626"),
)


# ── 1. Configuration, Lifecycle, Tags & Custom Fields ─────────────────────────


class CrmSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Organization-scoped CRM configuration, scoring thresholds, AI toggles & retention."""

    __tablename__ = "crm_settings"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_crm_settings_org"),
        Index("ix_crm_settings_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    default_currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    auto_create_lead_from_inbox: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    inactive_customer_days: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    qualified_score_threshold: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    high_priority_score_threshold: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    duplicate_match_fields_json: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["email", "phone_e164"], nullable=False
    )
    ai_capabilities_json: Mapped[dict[str, bool]] = mapped_column(
        JSON, default=lambda: dict(DEFAULT_AI_CAPABILITIES), nullable=False
    )
    enabled_lead_statuses_json: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: [s.value for s in CrmLeadStatus], nullable=False
    )
    enabled_activity_types_json: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: [a.value for a in CrmActivityType], nullable=False
    )
    import_max_rows: Mapped[int] = mapped_column(Integer, default=5000, nullable=False)
    export_expiry_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    data_retention_days: Mapped[int] = mapped_column(Integer, default=1095, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CrmLifecycleStage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Configurable customer lifecycle stages per tenant."""

    __tablename__ = "crm_lifecycle_stages"
    __table_args__ = (
        UniqueConstraint("organization_id", "stage_key", name="uq_crm_lifecycle_org_key"),
        Index("ix_crm_lifecycle_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stage_key: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CrmTag(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tenant-scoped CRM tags shared across contacts, leads, and opportunities."""

    __tablename__ = "crm_tags"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_crm_tags_org_slug"),
        Index("ix_crm_tags_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    color_hex: Mapped[str] = mapped_column(String(16), default="#E32200", nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


class CrmCustomFieldDefinition(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable custom field definitions per CRM entity type."""

    __tablename__ = "crm_custom_field_definitions"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "entity_type", "field_key", name="uq_crm_cf_org_ent_key"
        ),
        Index("ix_crm_cf_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    field_type: Mapped[str] = mapped_column(
        String(32), default=CrmCustomFieldType.TEXT.value, nullable=False
    )
    options_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


# ── 2. Companies, Contacts, Tags & Consent ────────────────────────────────────


class CrmCompany(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Account / Company entity for B2B and agency-client customer hierarchies."""

    __tablename__ = "crm_companies"
    __table_args__ = (Index("ix_crm_companies_org_created", "organization_id", desc("created_at")),)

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
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    name: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(48), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    employee_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    annual_revenue_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False, index=True)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class CrmContact(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Centralized CRM contact/customer profile linking InboxContact & WhatsAppContact without duplication."""

    __tablename__ = "crm_contacts"
    __table_args__ = (
        Index("ix_crm_contacts_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_contacts_org_email", "organization_id", "email"),
        Index("ix_crm_contacts_org_phone", "organization_id", "phone_e164"),
        Index("ix_crm_contacts_org_lifecycle", "organization_id", "lifecycle_stage_key"),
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
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    inbox_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    whatsapp_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lifecycle_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_lifecycle_stages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    merged_into_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    full_name: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    first_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    secondary_emails_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    secondary_phones_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    company_name: Mapped[str | None] = mapped_column(String(240), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(160), nullable=True)

    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    postal_code: Mapped[str | None] = mapped_column(String(32), nullable=True)

    contact_source: Mapped[str] = mapped_column(
        String(64), default="MANUAL", nullable=False, index=True
    )
    lifecycle_stage_key: Mapped[str] = mapped_column(
        String(48), default="LEAD", nullable=False, index=True
    )
    customer_status: Mapped[str] = mapped_column(
        String(32), default=CrmCustomerStatus.PROSPECT.value, nullable=False, index=True
    )
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    communication_preferences_json: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {"email": True, "whatsapp": False, "sms": False, "phone": True},
        nullable=False,
    )
    consent_status: Mapped[str] = mapped_column(
        String(32), default=CrmConsentStatus.UNKNOWN.value, nullable=False, index=True
    )
    do_not_contact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_interaction_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    converted_to_customer_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CrmContactTag(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Many-to-many tenant-isolated tag linkage for CRM contacts."""

    __tablename__ = "crm_contact_tags"
    __table_args__ = (
        UniqueConstraint("contact_id", "tag_id", name="uq_crm_contact_tag"),
        Index("ix_crm_contact_tags_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_tags.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    added_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CrmConsentRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Auditable channel-level consent and opt-out history for contacts & leads."""

    __tablename__ = "crm_consent_records"
    __table_args__ = (
        Index("ix_crm_consent_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_consent_contact_channel", "contact_id", "channel", "occurred_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_leads.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    lawful_basis: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source: Mapped[str] = mapped_column(String(120), default="MANUAL", nullable=False)
    proof_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ── 3. Lead Capture, Sources, Assignment & Scoring ────────────────────────────


class CrmLeadSource(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configured lead intake sources and honest provider capability declarations."""

    __tablename__ = "crm_lead_sources"
    __table_args__ = (
        UniqueConstraint("organization_id", "source_key", name="uq_crm_lead_source_org_key"),
        Index("ix_crm_lead_sources_org_created", "organization_id", desc("created_at")),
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
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    channel_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    provider_key: Mapped[str | None] = mapped_column(String(48), nullable=True)
    external_form_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    default_owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    default_score: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    capability_status: Mapped[str] = mapped_column(String(40), default="AVAILABLE", nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class CrmLeadAssignmentRule(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Automated lead/contact assignment rules (direct owner, team, or round-robin)."""

    __tablename__ = "crm_lead_assignment_rules"
    __table_args__ = (
        Index("ix_crm_assign_rules_org_created", "organization_id", desc("created_at")),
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
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False, index=True)
    source_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    platform: Mapped[str | None] = mapped_column(String(48), nullable=True)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    strategy: Mapped[str] = mapped_column(String(32), default="DIRECT_OWNER", nullable=False)
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    last_assigned_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CrmScoringRule(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable rule-based, engagement, campaign, completeness & source scoring rules."""

    __tablename__ = "crm_scoring_rules"
    __table_args__ = (
        Index("ix_crm_scoring_rules_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    rule_type: Mapped[str] = mapped_column(
        String(32), default=CrmScoringRuleType.RULE.value, nullable=False, index=True
    )
    field_key: Mapped[str] = mapped_column(String(80), nullable=False)
    operator: Mapped[str] = mapped_column(String(24), default="equals", nullable=False)
    expected_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    score_delta: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)


class CrmLead(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Centralized lead record linked to contact, company, campaign, inbox, and source."""

    __tablename__ = "crm_leads"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_crm_leads_org_idemp"),
        Index("ix_crm_leads_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_leads_org_status_score", "organization_id", "status", "lead_score"),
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
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lead_source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_lead_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("campaigns.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    inbox_conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    full_name: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    company_name: Mapped[str | None] = mapped_column(String(240), nullable=True)
    source_key: Mapped[str] = mapped_column(
        String(80), default="MANUAL", nullable=False, index=True
    )
    platform: Mapped[str | None] = mapped_column(String(48), nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default=CrmLeadStatus.NEW.value, nullable=False, index=True
    )
    lead_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    manual_score_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ai_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_explanation_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ai_reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_status: Mapped[str] = mapped_column(
        String(32), default=CrmConsentStatus.UNKNOWN.value, nullable=False
    )
    communication_preferences_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=lambda: {"email": True, "whatsapp": False}, nullable=False
    )
    first_response_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lost_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)


# ── 4. Sales Pipelines & Opportunities ────────────────────────────────────────


class CrmPipeline(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable sales pipelines per organization/business."""

    __tablename__ = "crm_pipelines"
    __table_args__ = (Index("ix_crm_pipelines_org_created", "organization_id", desc("created_at")),)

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
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    stages: Mapped[list[CrmPipelineStage]] = relationship(
        "CrmPipelineStage",
        back_populates="pipeline",
        cascade="all, delete-orphan",
        order_by="CrmPipelineStage.display_order",
        lazy="selectin",
    )


class CrmPipelineStage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Ordered stage within a sales pipeline."""

    __tablename__ = "crm_pipeline_stages"
    __table_args__ = (
        UniqueConstraint("pipeline_id", "stage_key", name="uq_crm_stage_pipeline_key"),
        Index("ix_crm_stages_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipelines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    stage_key: Mapped[str] = mapped_column(String(64), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    default_probability: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    stage_type: Mapped[str] = mapped_column(
        String(16), default=CrmPipelineStageType.OPEN.value, nullable=False
    )
    color_hex: Mapped[str] = mapped_column(String(16), default="#2563EB", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    pipeline: Mapped[CrmPipeline] = relationship("CrmPipeline", back_populates="stages")


class CrmOpportunity(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Sales deal / opportunity tracked across pipeline stages."""

    __tablename__ = "crm_opportunities"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_crm_opp_org_idemp"),
        Index("ix_crm_opp_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_opp_pipeline_stage", "organization_id", "pipeline_id", "stage_id"),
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
    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipelines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stage_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipeline_stages.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("campaigns.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    amount_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    probability: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(24), default=CrmOpportunityStatus.OPEN.value, nullable=False, index=True
    )
    win_loss_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    products: Mapped[list[CrmOpportunityProduct]] = relationship(
        "CrmOpportunityProduct",
        back_populates="opportunity",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class CrmOpportunityProduct(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Products or services linked to an opportunity (reuses `business_product_services`)."""

    __tablename__ = "crm_opportunity_products"
    __table_args__ = (Index("ix_crm_opp_prod_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    opportunity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_service_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_product_services.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    discount_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    total_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)

    opportunity: Mapped[CrmOpportunity] = relationship("CrmOpportunity", back_populates="products")


class CrmOpportunityStageHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log of every pipeline/stage/status/value transition."""

    __tablename__ = "crm_opportunity_stage_history"
    __table_args__ = (
        Index("ix_crm_opp_hist_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_opp_hist_opp_occ", "opportunity_id", "occurred_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    opportunity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_pipeline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    to_pipeline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    from_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipeline_stages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    to_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_pipeline_stages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    from_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_status: Mapped[str] = mapped_column(String(24), nullable=False)
    from_amount_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    to_amount_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


# ── 5. Activities, Tasks, Segments, History & Communication Logs ──────────────


class CrmActivity(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Centralized tasks, calls, meetings, emails, WhatsApp touchpoints, notes & reminders."""

    __tablename__ = "crm_activities"
    __table_args__ = (
        Index("ix_crm_activities_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_activities_due", "organization_id", "status", "due_at"),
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
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_opportunities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    activity_type: Mapped[str] = mapped_column(
        String(32), default=CrmActivityType.TASK.value, nullable=False, index=True
    )
    custom_type_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=CrmActivityStatus.OPEN.value, nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(
        String(24), default=CrmPriority.MEDIUM.value, nullable=False, index=True
    )
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    overdue_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    external_calendar_status: Mapped[str] = mapped_column(
        String(40), default="NOT_CONNECTED", nullable=False
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class CrmSegment(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Dynamic and static customer segments with membership recalculation."""

    __tablename__ = "crm_segments"
    __table_args__ = (Index("ix_crm_segments_org_created", "organization_id", desc("created_at")),)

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
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    segment_mode: Mapped[str] = mapped_column(
        String(24), default=CrmSegmentMode.DYNAMIC.value, nullable=False
    )
    criteria_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    static_contact_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    member_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_calculated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CrmSegmentMembershipHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Audit trail of contacts entering or exiting CRM segments."""

    __tablename__ = "crm_segment_membership_history"
    __table_args__ = (
        Index("ix_crm_seg_hist_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_seg_hist_seg_occ", "segment_id", "occurred_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    segment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_segments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class CrmLifecycleHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Auditable customer lifecycle stage transitions."""

    __tablename__ = "crm_lifecycle_history"
    __table_args__ = (
        Index("ix_crm_life_hist_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_life_hist_contact", "contact_id", "occurred_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_stage_key: Mapped[str | None] = mapped_column(String(48), nullable=True)
    to_stage_key: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    trigger_source: Mapped[str] = mapped_column(String(64), default="MANUAL", nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class CrmMergeHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log of duplicate contact merges."""

    __tablename__ = "crm_merge_history"
    __table_args__ = (
        Index("ix_crm_merge_hist_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    primary_contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    merged_contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    merged_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class CrmCommunicationLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """1:1 CRM email and WhatsApp communication dispatch & consent enforcement ledger."""

    __tablename__ = "crm_communication_logs"
    __table_args__ = (Index("ix_crm_comm_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crm_opportunities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(16), default="OUTBOUND", nullable=False)
    subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    body_preview: Mapped[str] = mapped_column(String(1000), nullable=False)
    template_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="SENT", nullable=False, index=True)
    external_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sent_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    email_delivery_log_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("email_delivery_logs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    whatsapp_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_messages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


# ── 6. Import Jobs, Export Jobs & CRM Audit Logs ──────────────────────────────


class CrmImportJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Bulk CSV/XLSX contact & lead import job with mapping, preview & error tracking."""

    __tablename__ = "crm_import_jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_crm_import_org_idemp"),
        Index("ix_crm_import_org_created", "organization_id", desc("created_at")),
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
    entity_type: Mapped[str] = mapped_column(String(24), default="CONTACT", nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), default="CSV", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=CrmJobStatus.PENDING.value, nullable=False, index=True
    )
    column_mapping_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    duplicate_policy: Mapped[str] = mapped_column(String(24), default="SKIP", nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    preview_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CrmExportJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Permissioned CSV/XLSX CRM export job stored privately in S3 with expiration."""

    __tablename__ = "crm_export_jobs"
    __table_args__ = (Index("ix_crm_export_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(24), default="CONTACT", nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), default="CSV", nullable=False)
    selected_fields_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    filters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=CrmJobStatus.COMPLETED.value, nullable=False, index=True
    )
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CrmAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable CRM operational and security audit log."""

    __tablename__ = "crm_audit_logs"
    __table_args__ = (
        Index("ix_crm_audit_org_created", "organization_id", desc("created_at")),
        Index("ix_crm_audit_org_resource", "organization_id", "resource_type", "resource_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(96), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
