"""
Pydantic v2 Request & Response DTOs for Unified Social Inbox & Customer Engagement Management.
Strictly shared across FastAPI OpenAPI and generated/mirrored TypeScript types.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class InboxCapabilityMatrixItemDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    platform: str
    display_name: str
    supported_interaction_types: list[str]
    supports_direct_messages: bool
    supports_comments: bool
    supports_comment_reply: bool
    supports_comment_hide: bool
    supports_comment_delete: bool
    supports_reviews: bool
    supports_review_reply: bool
    supports_review_delete: bool
    supports_attachments: bool
    supports_manual_engagement: bool
    messaging_window_hours: int | None = None
    app_review_required: bool
    unsupported_reasons: list[str] = Field(default_factory=list)
    tier_notes: str | None = None
    connected_accounts_count: int = 0
    missing_scopes: list[str] = Field(default_factory=list)


class InboxContactSummaryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    platform: str
    external_user_id: str
    whatsapp_contact_id: uuid.UUID | None = None
    linked_primary_contact_id: uuid.UUID | None = None
    verified_link_method: str | None = None
    display_name: str
    handle: str | None = None
    phone_e164: str | None = None
    email: str | None = None
    profile_url: str | None = None
    avatar_url: str | None = None
    lead_status: str
    lead_score: int
    is_vip: bool
    interaction_count: int
    last_interaction_at: datetime | None = None


class InboxContactUpdateDTO(BaseModel):
    display_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone_e164: str | None = Field(default=None, max_length=32)
    lead_status: str | None = None
    lead_score: int | None = Field(default=None, ge=0, le=100)
    is_vip: bool | None = None


class InboxContactLinkRequestDTO(BaseModel):
    target_primary_contact_id: uuid.UUID
    reason: str | None = Field(default="Verified manually by operator", max_length=250)


class InboxLabelCreateDTO(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    color_hex: str = Field(default="#DF6A42", max_length=16)
    description: str | None = Field(default=None, max_length=255)
    business_id: uuid.UUID | None = None


class InboxLabelDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    slug: str
    color_hex: str
    description: str | None = None
    created_at: datetime


class InboxItemDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    conversation_id: uuid.UUID
    platform: str
    external_interaction_id: str
    parent_external_id: str | None = None
    contact_id: uuid.UUID | None = None
    sender_user_id: uuid.UUID | None = None
    sender_name: str | None = None
    direction: str
    item_type: str
    body_text: str
    attachments_json: list[dict[str, Any]] = Field(default_factory=list)
    occurred_at: datetime
    delivery_status: str
    failure_code: str | None = None
    failure_reason: str | None = None
    approval_instance_id: uuid.UUID | None = None
    is_hidden: bool
    is_liked: bool | None = None
    is_reposted: bool | None = None
    sync_status: str


class InboxInternalNoteCreateDTO(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    mentioned_user_ids: list[uuid.UUID] = Field(default_factory=list)


class InboxInternalNoteUpdateDTO(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)


class InboxInternalNoteDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    conversation_id: uuid.UUID
    author_user_id: uuid.UUID | None = None
    author_name: str | None = None
    body: str
    mentioned_user_ids_json: list[str] = Field(default_factory=list)
    is_internal: bool = True
    edited_at: datetime | None = None
    created_at: datetime


class InboxAssignmentHistoryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    from_user_id: uuid.UUID | None = None
    to_user_id: uuid.UUID | None = None
    from_team_id: uuid.UUID | None = None
    to_team_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    reason: str | None = None
    created_at: datetime


class InboxAiDraftDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    assist_action: str
    tone: str | None = None
    target_language: str | None = None
    draft_text: str
    detected_sentiment: str | None = None
    detected_intent: str | None = None
    is_potential_lead: bool | None = None
    confidence_score: float | None = None
    prompt_tokens: int
    completion_tokens: int
    status: str
    created_at: datetime


class InboxConversationSummaryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    connection_id: uuid.UUID | None = None
    platform: str
    interaction_type: str
    external_conversation_id: str
    external_account_id: str | None = None
    external_post_id: str | None = None
    external_post_url: str | None = None
    status: str
    priority: str
    sentiment: str
    intent: str
    is_potential_lead: bool
    lead_status: str
    assigned_user_id: uuid.UUID | None = None
    assigned_team_id: uuid.UUID | None = None
    unread_count: int
    item_count: int
    first_inbound_at: datetime | None = None
    last_inbound_at: datetime | None = None
    last_outbound_at: datetime | None = None
    first_response_at: datetime | None = None
    resolved_at: datetime | None = None
    last_activity_at: datetime
    sla_first_response_due_at: datetime | None = None
    sla_resolution_due_at: datetime | None = None
    sla_status: str
    messaging_window_expires_at: datetime | None = None
    star_rating: int | None = None
    has_owner_reply: bool
    is_pinned: bool = False
    pinned_at: datetime | None = None
    auto_translate_enabled: bool = False
    customer_language: str | None = None
    agent_language: str = "en"
    sync_status: str
    requires_reply_approval: bool
    last_message_preview: str | None = None
    subject_title: str | None = None
    primary_contact: InboxContactSummaryDTO | None = None
    labels: list[InboxLabelDTO] = Field(default_factory=list)


class InboxConversationDetailDTO(InboxConversationSummaryDTO):
    items: list[InboxItemDTO] = Field(default_factory=list)
    internal_notes: list[InboxInternalNoteDTO] = Field(default_factory=list)
    assignment_history: list[InboxAssignmentHistoryDTO] = Field(default_factory=list)
    ai_drafts: list[InboxAiDraftDTO] = Field(default_factory=list)
    provider_metadata_json: dict[str, Any] = Field(default_factory=dict)


class InboxConversationListResponseDTO(BaseModel):
    items: list[InboxConversationSummaryDTO]
    total: int
    unread_total: int


class InboxReplyRequestDTO(BaseModel):
    body_text: str = Field(default="", max_length=10000)
    attachment_url: str | None = Field(default=None, max_length=2048)
    attachment_type: str | None = Field(default=None, max_length=32)
    template_id: uuid.UUID | None = None
    template_variables: dict[str, str] = Field(default_factory=dict)
    require_approval: bool = False
    submit_for_approval_workflow_id: uuid.UUID | None = None
    ai_draft_id: uuid.UUID | None = None


class InboxConversationAssignDTO(BaseModel):
    assigned_user_id: uuid.UUID | None = None
    assigned_team_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=500)


class InboxConversationStatusUpdateDTO(BaseModel):
    status: str | None = None
    priority: str | None = None
    sentiment: str | None = None
    intent: str | None = None
    is_potential_lead: bool | None = None
    lead_status: str | None = None
    is_pinned: bool | None = None
    auto_translate_enabled: bool | None = None
    customer_language: str | None = Field(default=None, max_length=16)
    agent_language: str | None = Field(default=None, max_length=16)
    mark_read: bool = False


class InboxSavedViewCreateDTO(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    is_shared: bool = True
    filters_json: dict[str, Any] = Field(default_factory=dict)
    sort_order: int = 0


class InboxSavedViewDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None = None
    is_shared: bool
    filters_json: dict[str, Any] = Field(default_factory=dict)
    sort_order: int


class InboxSavedReplyCreateDTO(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    shortcut: str | None = Field(default=None, max_length=64)
    category: str = Field(default="GENERAL", max_length=64)
    body_template: str = Field(..., min_length=1, max_length=5000)
    platforms: list[str] = Field(default_factory=list)
    business_id: uuid.UUID | None = None
    is_shared: bool = True


class InboxSavedReplyUpdateDTO(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    shortcut: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, max_length=64)
    body_template: str | None = Field(default=None, min_length=1, max_length=5000)
    platforms: list[str] | None = None
    is_shared: bool | None = None


class InboxSavedReplyDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID | None = None
    title: str
    shortcut: str | None = None
    category: str
    body_template: str
    platforms_json: list[str] = Field(default_factory=list)
    is_shared: bool
    usage_count: int


class InboxSlaPolicyCreateDTO(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    platform: str | None = None
    priority: str | None = None
    first_response_target_minutes: int = Field(default=60, ge=1, le=43200)
    resolution_target_minutes: int = Field(default=480, ge=1, le=86400)
    warning_threshold_percent: int = Field(default=80, ge=10, le=99)
    respect_business_hours: bool = True
    escalation_user_id: uuid.UUID | None = None
    escalation_team_id: uuid.UUID | None = None
    is_default: bool = False
    is_active: bool = True


class InboxSlaPolicyDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    platform: str | None = None
    priority: str | None = None
    first_response_target_minutes: int
    resolution_target_minutes: int
    warning_threshold_percent: int
    respect_business_hours: bool
    escalation_user_id: uuid.UUID | None = None
    escalation_team_id: uuid.UUID | None = None
    is_default: bool
    is_active: bool
    created_at: datetime


class InboxAiAssistRequestDTO(BaseModel):
    assist_action: str = Field(
        default="REPLY_DRAFT",
        description="REPLY_DRAFT | SUMMARIZE | TRANSLATE | TONE_ADJUST | INTENT_SENTIMENT",
    )
    tone: str | None = Field(default="PROFESSIONAL", max_length=48)
    target_language: str | None = Field(default=None, max_length=32)
    draft_input_text: str | None = Field(default=None, max_length=4000)
    additional_instructions: str | None = Field(default=None, max_length=1000)
    provider_key: str | None = None
    model_key: str | None = None


class InboxSyncTriggerRequestDTO(BaseModel):
    platform: str | None = None
    business_id: uuid.UUID | None = None


class InboxSyncSummaryDTO(BaseModel):
    synced_conversations: int
    synced_by_platform: dict[str, int] = Field(default_factory=dict)
    unsupported_skipped: list[str] = Field(default_factory=list)


class InboxReputationAnalyticsDTO(BaseModel):
    total_reviews: int
    average_rating: float
    replied_count: int
    pending_reply_count: int
    response_rate_percent: float
    rating_distribution: dict[str, int]
    by_location: list[dict[str, Any]] = Field(default_factory=list)


class InboxAuditLogDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str
    severity: str
    details_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
