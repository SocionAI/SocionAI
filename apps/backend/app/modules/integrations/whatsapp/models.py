"""
SQLAlchemy 2.0 Declarative Models for Meta WhatsApp Business Platform (Cloud API v25.0).
All 15 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS),
explicit B-tree FK indexes, composite (organization_id, created_at DESC) indexes,
and reuse Prompt 17 OAuth/Vault/Webhook and Prompt 16 Business/Location entities.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

# ── Enumerations ──────────────────────────────────────────────────────────────


class WhatsAppOnboardingMethod(str, enum.Enum):
    EMBEDDED_SIGNUP = "EMBEDDED_SIGNUP"
    SYSTEM_USER = "SYSTEM_USER"
    OAUTH = "OAUTH"


class WhatsAppMessagingTier(str, enum.Enum):
    TIER_250 = "TIER_250"
    TIER_1K = "TIER_1K"
    TIER_2K = "TIER_2K"
    TIER_10K = "TIER_10K"
    TIER_100K = "TIER_100K"
    TIER_UNLIMITED = "TIER_UNLIMITED"


class WhatsAppQualityRating(str, enum.Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"
    UNKNOWN = "UNKNOWN"


class WhatsAppThroughputLevel(str, enum.Enum):
    STANDARD = "STANDARD"
    HIGH = "HIGH"
    COEXISTENCE = "COEXISTENCE"


class WhatsAppTemplateCategory(str, enum.Enum):
    MARKETING = "MARKETING"
    UTILITY = "UTILITY"
    AUTHENTICATION = "AUTHENTICATION"


class WhatsAppTemplateStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PAUSED = "PAUSED"
    DISABLED = "DISABLED"
    PENDING_DELETION = "PENDING_DELETION"
    IN_APPEAL = "IN_APPEAL"


class WhatsAppOptInStatus(str, enum.Enum):
    OPTED_IN = "OPTED_IN"
    OPTED_OUT = "OPTED_OUT"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"


class WhatsAppConversationStatus(str, enum.Enum):
    OPEN = "OPEN"
    PENDING = "PENDING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class WhatsAppMessageDirection(str, enum.Enum):
    INBOUND = "INBOUND"
    OUTBOUND = "OUTBOUND"


class WhatsAppMessageType(str, enum.Enum):
    TEXT = "text"
    TEMPLATE = "template"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    STICKER = "sticker"
    LOCATION = "location"
    CONTACTS = "contacts"
    INTERACTIVE = "interactive"
    REACTION = "reaction"
    SYSTEM = "system"


class WhatsAppDeliveryStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    READ = "READ"
    FAILED = "FAILED"
    SUPPRESSED = "SUPPRESSED"
    RECEIVED = "RECEIVED"


class WhatsAppMediaKind(str, enum.Enum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    DOCUMENT = "DOCUMENT"
    STICKER = "STICKER"


class WhatsAppMediaState(str, enum.Enum):
    PRESIGNED = "PRESIGNED"
    MEDIA_READY = "MEDIA_READY"
    UPLOADED = "UPLOADED"
    FAILED = "FAILED"


class WhatsAppCampaignStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SCHEDULED = "SCHEDULED"
    DISPATCHING = "DISPATCHING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    PARTIAL_FAILURE = "PARTIAL_FAILURE"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class WhatsAppRecipientStatus(str, enum.Enum):
    PENDING = "PENDING"
    DISPATCHED = "DISPATCHED"
    DELIVERED = "DELIVERED"
    READ = "READ"
    FAILED = "FAILED"
    SUPPRESSED_131049 = "SUPPRESSED_131049"
    SKIPPED_OPT_OUT = "SKIPPED_OPT_OUT"


class WhatsAppWalletTxType(str, enum.Enum):
    TOPUP = "TOPUP"
    RESERVE = "RESERVE"
    SETTLE = "SETTLE"
    RELEASE = "RELEASE"
    REFUND_131049 = "REFUND_131049"


class WhatsAppNotificationType(str, enum.Enum):
    INBOUND_MESSAGE = "INBOUND_MESSAGE"
    WINDOW_EXPIRING = "WINDOW_EXPIRING"
    DELIVERY_FAILED = "DELIVERY_FAILED"
    TEMPLATE_STATUS = "TEMPLATE_STATUS"
    QUALITY_ALERT = "QUALITY_ALERT"
    LOW_WALLET_BALANCE = "LOW_WALLET_BALANCE"
    REGISTRATION_DEADLINE = "REGISTRATION_DEADLINE"


# ── 1. WABA & Registered Phone Numbers ────────────────────────────────────────


class WhatsAppAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Connected Meta WhatsApp Business Account (WABA)."""

    __tablename__ = "whatsapp_accounts"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "connection_id",
            "waba_id",
            name="uq_wa_accounts_org_conn_waba",
        ),
        Index("ix_wa_accounts_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    waba_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    business_id_meta: Mapped[str | None] = mapped_column(String(128), nullable=True)
    currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    timezone_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    account_review_status: Mapped[str] = mapped_column(
        String(32), default="APPROVED", nullable=False
    )
    business_verification_status: Mapped[str] = mapped_column(
        String(32), default="VERIFIED", nullable=False
    )
    messaging_limit_tier: Mapped[str] = mapped_column(
        String(32), default=WhatsAppMessagingTier.TIER_250.value, nullable=False
    )
    daily_portfolio_limit: Mapped[int] = mapped_column(Integer, default=250, nullable=False)
    onboarding_method: Mapped[str] = mapped_column(
        String(32), default=WhatsAppOnboardingMethod.EMBEDDED_SIGNUP.value, nullable=False
    )
    embedded_signup_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_app_subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webhook_subscribed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    phone_numbers: Mapped[list[WhatsAppPhoneNumber]] = relationship(
        "WhatsAppPhoneNumber",
        back_populates="waba",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class WhatsAppPhoneNumber(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Cloud API Business Phone Number belonging to a connected WABA."""

    __tablename__ = "whatsapp_phone_numbers"
    __table_args__ = (
        UniqueConstraint("organization_id", "phone_number_id", name="uq_wa_phones_org_pid"),
        Index("ix_wa_phones_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    phone_number_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    display_phone_number: Mapped[str] = mapped_column(String(64), nullable=False)
    verified_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    quality_rating: Mapped[str] = mapped_column(
        String(32), default=WhatsAppQualityRating.GREEN.value, nullable=False
    )
    code_verification_status: Mapped[str] = mapped_column(
        String(32), default="VERIFIED", nullable=False
    )
    platform_type: Mapped[str] = mapped_column(String(32), default="CLOUD_API", nullable=False)
    throughput_level: Mapped[str] = mapped_column(
        String(32), default=WhatsAppThroughputLevel.STANDARD.value, nullable=False
    )
    throughput_mps: Mapped[int] = mapped_column(Integer, default=80, nullable=False)

    is_registered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    registration_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    two_step_pin_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    business_profile_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="CONNECTED", nullable=False)
    ai_auto_reply_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_mode: Mapped[str] = mapped_column(String(24), default="DRAFT_ONLY", nullable=False)
    ai_knowledge_base_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_knowledge_bases.id", ondelete="SET NULL"),
        nullable=True,
    )
    ai_confidence_threshold: Mapped[float] = mapped_column(default=0.7, nullable=False)
    ai_handoff_keywords_json: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["agent", "human", "support", "manager"],
        nullable=False,
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    waba: Mapped[WhatsAppAccount] = relationship("WhatsAppAccount", back_populates="phone_numbers")


class WhatsAppBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a connected WhatsApp WABA & Phone Number to a SocionAI Business & optional Branch."""

    __tablename__ = "whatsapp_business_mappings"
    __table_args__ = (Index("ix_wa_biz_map_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    whatsapp_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default_sender: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    phone_number: Mapped[WhatsAppPhoneNumber] = relationship("WhatsAppPhoneNumber", lazy="selectin")


# ── 2. Message Templates ──────────────────────────────────────────────────────


class WhatsAppTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Meta-approved WhatsApp Business Message Template managed via /{waba_id}/message_templates."""

    __tablename__ = "whatsapp_templates"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "whatsapp_account_db_id",
            "name",
            "language",
            name="uq_wa_templates_org_waba_name_lang",
        ),
        Index("ix_wa_templates_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    external_template_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en_US", nullable=False)
    category: Mapped[str] = mapped_column(
        String(32), default=WhatsAppTemplateCategory.UTILITY.value, nullable=False
    )
    sub_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppTemplateStatus.PENDING.value, index=True, nullable=False
    )
    quality_score: Mapped[str] = mapped_column(String(32), default="UNKNOWN", nullable=False)
    rejected_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    header_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    footer_text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    components_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    variable_names_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    allow_category_change: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── 3. Contacts, Opt-In Consent & Unified Conversations ───────────────────────


class WhatsAppContact(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Customer WhatsApp contact with explicit opt-in consent, STOP opt-out, and 131049 cooldown."""

    __tablename__ = "whatsapp_contacts"
    __table_args__ = (
        UniqueConstraint("organization_id", "phone_e164", name="uq_wa_contacts_org_phone"),
        Index("ix_wa_contacts_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    phone_e164: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    wa_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    profile_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    opt_in_status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppOptInStatus.UNKNOWN.value, index=True, nullable=False
    )
    opt_in_source: Mapped[str | None] = mapped_column(String(120), nullable=True)
    opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    opt_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    opt_out_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    marketing_cooldown_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_outbound_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    attributes_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class WhatsAppConversation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Unified Inbox thread per Business Phone & Contact tracking 24h CSW & 72h FEP timers."""

    __tablename__ = "whatsapp_conversations"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "whatsapp_phone_db_id",
            "contact_db_id",
            name="uq_wa_conv_org_phone_contact",
        ),
        Index("ix_wa_conv_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    contact_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_contacts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppConversationStatus.OPEN.value, index=True, nullable=False
    )
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    window_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    free_entry_point_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    referral_source_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    referral_ctwa_clid: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_message_preview: Mapped[str | None] = mapped_column(String(500), nullable=True)
    unread_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    contact: Mapped[WhatsAppContact] = relationship("WhatsAppContact", lazy="selectin")
    phone_number: Mapped[WhatsAppPhoneNumber] = relationship("WhatsAppPhoneNumber", lazy="selectin")


# ── 4. Media Staging, Campaigns & Message Ledger ──────────────────────────────


class WhatsAppMediaAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """S3-staged + Cloud API /{phone_number_id}/media uploaded asset (s3_key never exposed)."""

    __tablename__ = "whatsapp_media_assets"
    __table_args__ = (Index("ix_wa_media_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    media_kind: Mapped[str] = mapped_column(
        String(32), default=WhatsAppMediaKind.IMAGE.value, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_length: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    s3_key: Mapped[str] = mapped_column(String(500), nullable=False)
    media_ref_token: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    wa_media_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    upload_state: Mapped[str] = mapped_column(
        String(32), default=WhatsAppMediaState.PRESIGNED.value, nullable=False
    )
    sha256_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)


class WhatsAppCampaign(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Scheduled & opt-in gated WhatsApp Template Broadcast Campaign."""

    __tablename__ = "whatsapp_campaigns"
    __table_args__ = (Index("ix_wa_campaigns_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    template_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_templates.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppCampaignStatus.DRAFT.value, index=True, nullable=False
    )
    scheduled_for: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    variables_payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    min_delay_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_delay_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    batch_size: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    batch_break_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_send_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)
    warmup_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_pause_on_quality_drop: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rotation_phone_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    paused_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    total_recipients: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    delivered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    read_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    suppressed_131049_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    opt_out_skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)


class WhatsAppMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Inbound & Outbound WhatsApp Cloud API Message Record with per-message pricing audit."""

    __tablename__ = "whatsapp_messages"
    __table_args__ = (Index("ix_wa_msgs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    conversation_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    contact_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_contacts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    template_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_templates.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    media_asset_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_media_assets.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    campaign_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_campaigns.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sent_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    direction: Mapped[str] = mapped_column(
        String(16), default=WhatsAppMessageDirection.OUTBOUND.value, nullable=False
    )
    message_type: Mapped[str] = mapped_column(
        String(32), default=WhatsAppMessageType.TEXT.value, nullable=False
    )
    wa_message_id: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    context_wa_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    delivery_status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppDeliveryStatus.QUEUED.value, index=True, nullable=False
    )
    pricing_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("0.000000"), nullable=False
    )
    billed_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("0.000000"), nullable=False
    )
    is_billable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    text_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WhatsAppCampaignRecipient(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-recipient dispatch, delivery, and 131049 frequency suppression state."""

    __tablename__ = "whatsapp_campaign_recipients"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "campaign_db_id",
            "contact_db_id",
            name="uq_wa_camp_recip_org_camp_contact",
        ),
        Index("ix_wa_camp_recip_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    campaign_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_campaigns.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    contact_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_contacts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    message_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_messages.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    recipient_phone_e164: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppRecipientStatus.PENDING.value, index=True, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_vars_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── 5. Prepaid Messaging Wallet, Pricing Analytics, Sync & Alerts ─────────────


class WhatsAppWalletAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Prepaid WhatsApp messaging balance wallet supporting two-phase reserve/settle/release."""

    __tablename__ = "whatsapp_wallet_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "currency", name="uq_wa_wallet_org_currency"),
        Index("ix_wa_wallet_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    available_balance_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    reserved_balance_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    lifetime_credited_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    lifetime_spent_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    low_balance_threshold_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("5.0000"), nullable=False
    )
    auto_pause_on_zero: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WhatsAppWalletTransaction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable ledger of WhatsApp prepaid wallet top-ups, reservations, settlements & 131049 refunds."""

    __tablename__ = "whatsapp_wallet_transactions"
    __table_args__ = (Index("ix_wa_wallet_tx_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    wallet_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_wallet_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    message_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_messages.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    transaction_type: Mapped[str] = mapped_column(
        String(32), default=WhatsAppWalletTxType.TOPUP.value, index=True, nullable=False
    )
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    balance_after_usd: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class WhatsAppAnalyticsRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Daily Meta pricing_analytics & delivery snapshot (replaces legacy conversation_analytics)."""

    __tablename__ = "whatsapp_analytics_records"
    __table_args__ = (Index("ix_wa_analytics_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    date_key: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pricing_category: Mapped[str] = mapped_column(String(32), default="MARKETING", nullable=False)
    country_code: Mapped[str] = mapped_column(String(8), default="US", nullable=False)
    volume: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("0.000000"), nullable=False
    )
    sent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    delivered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    read_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class WhatsAppSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Audit trail for WhatsApp webhook, template, quality & pricing_analytics sync executions."""

    __tablename__ = "whatsapp_sync_logs"
    __table_args__ = (Index("ix_wa_sync_logs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sync_type: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    api_calls_made: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class WhatsAppNotification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Operator notifications for expiring 24h windows, inbound leads, 131049/delivery failures & alerts."""

    __tablename__ = "whatsapp_notifications"
    __table_args__ = (Index("ix_wa_notif_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    conversation_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_conversations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    notification_type: Mapped[str] = mapped_column(
        String(48),
        default=WhatsAppNotificationType.INBOUND_MESSAGE.value,
        index=True,
        nullable=False,
    )
    severity: Mapped[str] = mapped_column(String(16), default="INFO", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class WhatsAppDripSequence(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Multi-day automated WhatsApp follow-up sequence using approved templates."""

    __tablename__ = "whatsapp_drip_sequences"
    __table_args__ = (
        Index("ix_wa_drip_sequences_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    whatsapp_phone_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_phone_numbers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stop_on_reply: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stop_on_opt_out: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    total_enrolled: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_exited_reply: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_exited_opt_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class WhatsAppDripEnrollment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-contact progression through a WhatsApp multi-day follow-up sequence."""

    __tablename__ = "whatsapp_drip_enrollments"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "sequence_id",
            "contact_db_id",
            name="uq_wa_drip_enroll_org_seq_contact",
        ),
        Index(
            "ix_wa_drip_enrollments_org_status_next",
            "organization_id",
            "status",
            "next_run_at",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sequence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_drip_sequences.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    contact_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_contacts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    current_step_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", index=True, nullable=False)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
