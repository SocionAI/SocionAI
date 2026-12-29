"""
SQLAlchemy 2.0 Declarative Models for Unified Social Inbox & Customer Engagement Management.
All 12 tenant-scoped tables enforce organization_id + PostgreSQL ENABLE/FORCE ROW LEVEL SECURITY
and cleanly reference existing IntegrationConnection, WhatsAppContact/Conversation,
Business/Location, Team/User, ApprovalInstance, and AiContentJob records without duplication.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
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
from app.modules.ai_engine import models as _ai_engine_models  # noqa: F401
from app.modules.approvals import models as _approvals_models  # noqa: F401
from app.modules.business import models as _business_models  # noqa: F401
from app.modules.identity import models as _identity_models  # noqa: F401
from app.modules.integrations import models as _integrations_models  # noqa: F401
from app.modules.integrations.whatsapp import models as _whatsapp_models  # noqa: F401
from app.modules.tenancy import models as _tenancy_models  # noqa: F401

# ── Enumerations ──────────────────────────────────────────────────────────────


class InboxPlatform(str, enum.Enum):
    GOOGLE_BUSINESS_PROFILE = "google_business_profile"
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    LINKEDIN = "linkedin"
    X = "x"
    YOUTUBE = "youtube"
    PINTEREST = "pinterest"
    WHATSAPP_BUSINESS = "whatsapp_business"


class InboxInteractionType(str, enum.Enum):
    DIRECT_MESSAGE = "DIRECT_MESSAGE"
    COMMENT = "COMMENT"
    MENTION = "MENTION"
    REVIEW = "REVIEW"


class InboxItemType(str, enum.Enum):
    DIRECT_MESSAGE = "DIRECT_MESSAGE"
    COMMENT = "COMMENT"
    COMMENT_REPLY = "COMMENT_REPLY"
    MENTION = "MENTION"
    REVIEW = "REVIEW"
    REVIEW_REPLY = "REVIEW_REPLY"


class InboxDirection(str, enum.Enum):
    INBOUND = "INBOUND"
    OUTBOUND = "OUTBOUND"
    SYSTEM = "SYSTEM"


class InboxConversationStatus(str, enum.Enum):
    NEW = "NEW"
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_FOR_CUSTOMER = "WAITING_FOR_CUSTOMER"
    WAITING_FOR_INTERNAL_TEAM = "WAITING_FOR_INTERNAL_TEAM"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    ARCHIVED = "ARCHIVED"


class InboxDeliveryStatus(str, enum.Enum):
    RECEIVED = "RECEIVED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    PENDING_SEND = "PENDING_SEND"
    QUEUED = "QUEUED"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    READ = "READ"
    FAILED = "FAILED"
    HIDDEN = "HIDDEN"
    DELETED = "DELETED"


class InboxPriority(str, enum.Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


class InboxSentiment(str, enum.Enum):
    POSITIVE = "POSITIVE"
    NEUTRAL = "NEUTRAL"
    NEGATIVE = "NEGATIVE"
    MIXED = "MIXED"
    UNKNOWN = "UNKNOWN"


class InboxIntent(str, enum.Enum):
    ENQUIRY = "ENQUIRY"
    SUPPORT = "SUPPORT"
    COMPLAINT = "COMPLAINT"
    REVIEW = "REVIEW"
    LEAD = "LEAD"
    SPAM = "SPAM"
    OTHER = "OTHER"


class InboxLeadStatus(str, enum.Enum):
    NONE = "NONE"
    POTENTIAL_LEAD = "POTENTIAL_LEAD"
    QUALIFIED_LEAD = "QUALIFIED_LEAD"
    CONVERTED = "CONVERTED"
    NOT_A_LEAD = "NOT_A_LEAD"


class InboxSlaStatus(str, enum.Enum):
    NONE = "NONE"
    ON_TRACK = "ON_TRACK"
    AT_RISK = "AT_RISK"
    BREACHED = "BREACHED"
    MET = "MET"
    PAUSED = "PAUSED"


class InboxSyncStatus(str, enum.Enum):
    SYNCED = "SYNCED"
    PENDING = "PENDING"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class InboxAiAssistAction(str, enum.Enum):
    REPLY_DRAFT = "REPLY_DRAFT"
    SUMMARIZE = "SUMMARIZE"
    TRANSLATE = "TRANSLATE"
    TONE_ADJUST = "TONE_ADJUST"
    INTENT_SENTIMENT = "INTENT_SENTIMENT"


# ── Models ────────────────────────────────────────────────────────────────────


class InboxContact(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Normalized external customer profile with conservative cross-channel linking."""

    __tablename__ = "inbox_contacts"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "external_user_id",
            name="uq_inbox_contact_org_plat_ext",
        ),
        Index("ix_inbox_contacts_org_created", "organization_id", desc("created_at")),
        Index("ix_inbox_contacts_org_lead", "organization_id", "lead_status"),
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
    platform: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    external_user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    # Reuse existing WhatsAppContact without duplicating phone/opt-in state
    whatsapp_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Conservative manual or verified cross-channel identity link (never guessed by name)
    linked_primary_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    verified_link_method: Mapped[str | None] = mapped_column(String(48), nullable=True)

    display_name: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    handle: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    profile_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    lead_status: Mapped[str] = mapped_column(
        String(32), default=InboxLeadStatus.NONE.value, nullable=False
    )
    lead_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_vip: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    interaction_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_interaction_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class InboxSlaPolicy(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable business-hours & priority-aware SLA response and resolution policies."""

    __tablename__ = "inbox_sla_policies"
    __table_args__ = (
        Index("ix_inbox_sla_org_created", "organization_id", desc("created_at")),
        Index(
            "ix_inbox_sla_org_scope", "organization_id", "business_id", "location_id", "is_active"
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
        ForeignKey("businesses.id", ondelete="CASCADE"),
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
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(48), nullable=True, index=True)
    priority: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    first_response_target_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    resolution_target_minutes: Mapped[int] = mapped_column(Integer, default=480, nullable=False)
    warning_threshold_percent: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    respect_business_hours: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    escalation_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    escalation_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class InboxConversation(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Unified thread normalizing DMs, social comments, mentions, and GBP reviews."""

    __tablename__ = "inbox_conversations"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "external_conversation_id",
            name="uq_inbox_conv_org_plat_ext",
        ),
        Index("ix_inbox_conv_org_created", "organization_id", desc("created_at")),
        Index(
            "ix_inbox_conv_org_queue",
            "organization_id",
            "status",
            "priority",
            desc("last_activity_at"),
        ),
        Index(
            "ix_inbox_conv_org_assignee", "organization_id", "assigned_user_id", "assigned_team_id"
        ),
        Index(
            "ix_inbox_conv_org_sla", "organization_id", "sla_status", "sla_first_response_due_at"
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
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    platform: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    interaction_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    external_conversation_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    external_account_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    external_post_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    external_post_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    external_location_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Non-duplicating bridge pointer to WhatsAppConversation
    whatsapp_conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("whatsapp_conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    primary_contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(40), default=InboxConversationStatus.NEW.value, nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(
        String(24), default=InboxPriority.NORMAL.value, nullable=False, index=True
    )
    sentiment: Mapped[str] = mapped_column(
        String(24), default=InboxSentiment.UNKNOWN.value, nullable=False, index=True
    )
    intent: Mapped[str] = mapped_column(
        String(32), default=InboxIntent.OTHER.value, nullable=False, index=True
    )
    is_potential_lead: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    lead_status: Mapped[str] = mapped_column(
        String(32), default=InboxLeadStatus.NONE.value, nullable=False, index=True
    )

    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    unread_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    first_inbound_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_outbound_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_response_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    sla_policy_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_sla_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sla_first_response_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_resolution_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_warning_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_breached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_status: Mapped[str] = mapped_column(
        String(24), default=InboxSlaStatus.NONE.value, nullable=False, index=True
    )

    messaging_window_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    star_rating: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    has_owner_reply: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    auto_translate_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    customer_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    agent_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    sync_status: Mapped[str] = mapped_column(
        String(24), default=InboxSyncStatus.SYNCED.value, nullable=False
    )
    requires_reply_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    last_message_preview: Mapped[str | None] = mapped_column(String(500), nullable=True)
    subject_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    provider_metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )


class InboxItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Single message, comment, reply, mention, or review entry inside a conversation."""

    __tablename__ = "inbox_items"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "external_interaction_id",
            name="uq_inbox_item_org_plat_ext",
        ),
        Index("ix_inbox_items_org_created", "organization_id", desc("created_at")),
        Index("ix_inbox_items_conv_occ", "conversation_id", "occurred_at"),
        Index("ix_inbox_items_org_idem", "organization_id", "idempotency_key"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="CASCADE"),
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
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    platform: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    external_interaction_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    parent_external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sender_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    direction: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    item_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    body_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    attachments_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    delivery_status: Mapped[str] = mapped_column(
        String(32), default=InboxDeliveryStatus.RECEIVED.value, nullable=False, index=True
    )
    failure_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("approval_instances.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_liked: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_reposted: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    sync_status: Mapped[str] = mapped_column(
        String(24), default=InboxSyncStatus.SYNCED.value, nullable=False
    )

    external_source_table: Mapped[str | None] = mapped_column(String(80), nullable=True)
    external_source_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    raw_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class InboxLabel(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Organization/business-scoped categorization tags for conversations."""

    __tablename__ = "inbox_labels"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_inbox_label_org_slug"),
        Index("ix_inbox_labels_org_created", "organization_id", desc("created_at")),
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
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    color_hex: Mapped[str] = mapped_column(String(16), default="#DF6A42", nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


class InboxConversationLabel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Many-to-many tenant-isolated tag linkage between conversations and labels."""

    __tablename__ = "inbox_conversation_labels"
    __table_args__ = (
        UniqueConstraint("conversation_id", "label_id", name="uq_inbox_conv_label"),
        Index("ix_inbox_conv_labels_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_labels.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    added_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )


class InboxInternalNote(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Strictly private internal collaboration notes — never dispatched externally."""

    __tablename__ = "inbox_internal_notes"
    __table_args__ = (
        Index("ix_inbox_notes_org_created", "organization_id", desc("created_at")),
        Index("ix_inbox_notes_conv", "conversation_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    mentioned_user_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class InboxAssignmentHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log of user and team conversation assignments."""

    __tablename__ = "inbox_assignment_history"
    __table_args__ = (
        Index("ix_inbox_assign_org_created", "organization_id", desc("created_at")),
        Index("ix_inbox_assign_conv", "conversation_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    from_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    to_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)


class InboxSavedView(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Saved team or personal filter presets for Unified Inbox triage."""

    __tablename__ = "inbox_saved_views"
    __table_args__ = (Index("ix_inbox_views_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_shared: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    filters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class InboxSavedReply(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Reusable human-reviewed response templates with variable placeholders (no auto-send)."""

    __tablename__ = "inbox_saved_replies"
    __table_args__ = (Index("ix_inbox_replies_org_created", "organization_id", desc("created_at")),)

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
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    shortcut: Mapped[str | None] = mapped_column(String(64), nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="GENERAL", nullable=False)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    platforms_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_shared: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class InboxAiDraft(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """AI Creative Studio reply drafts, summaries, translations & sentiment suggestions (draft-only)."""

    __tablename__ = "inbox_ai_drafts"
    __table_args__ = (
        Index("ix_inbox_ai_org_created", "organization_id", desc("created_at")),
        Index("ix_inbox_ai_conv", "conversation_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ai_job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_content_jobs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assist_action: Mapped[str] = mapped_column(
        String(48), default=InboxAiAssistAction.REPLY_DRAFT.value, nullable=False
    )
    tone: Mapped[str | None] = mapped_column(String(48), nullable=True)
    target_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    draft_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    detected_sentiment: Mapped[str | None] = mapped_column(String(24), nullable=True)
    detected_intent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_potential_lead: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT_READY", nullable=False)


class InboxAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit trail across inbox triage, replies, moderations, notes, leads & SLAs."""

    __tablename__ = "inbox_audit_logs"
    __table_args__ = (
        Index("ix_inbox_audit_org_created", "organization_id", desc("created_at")),
        Index("ix_inbox_audit_conv", "conversation_id", desc("created_at")),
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
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbox_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="INFO", nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
