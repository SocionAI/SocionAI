"""
Strict Pydantic v2 Request & Response Schemas for Meta WhatsApp Business Platform (Cloud API).
Zero OAuth tokens, 6-digit registration PINs, or internal S3 keys are ever exposed.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WhatsAppOAuthAuthorizeRequestDTO(BaseModel):
    redirect_uri: str = Field(min_length=8, max_length=500)
    scopes: list[str] = Field(default_factory=list)
    business_id: uuid.UUID | None = None
    onboarding_method: str = Field(default="EMBEDDED_SIGNUP", pattern="^(EMBEDDED_SIGNUP|OAUTH)$")
    config_id: str | None = Field(default=None, max_length=128)


class WhatsAppEmbeddedSignupCompleteRequestDTO(BaseModel):
    redirect_uri: str = Field(min_length=8, max_length=500)
    code: str | None = Field(default=None, max_length=1024)
    state: str | None = Field(default=None, max_length=512)
    system_user_token: str | None = Field(default=None, min_length=10, max_length=2048)
    waba_id: str | None = Field(default=None, max_length=128)
    phone_number_id: str | None = Field(default=None, max_length=128)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    pin: str | None = Field(default=None, pattern=r"^\d{6}$")
    subscribe_webhooks: bool = True


class WhatsAppOAuthCallbackRequestDTO(BaseModel):
    state: str = Field(min_length=10)
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    redirect_uri: str | None = None
    waba_id: str | None = None
    phone_number_id: str | None = None


class WhatsAppDiscoverRequestDTO(BaseModel):
    connection_id: uuid.UUID
    waba_id: str | None = None


class WhatsAppPhoneRegisterRequestDTO(BaseModel):
    pin: str = Field(pattern=r"^\d{6}$")


class WhatsAppBusinessProfileUpdateRequestDTO(BaseModel):
    about: str | None = Field(default=None, max_length=139)
    address: str | None = Field(default=None, max_length=256)
    description: str | None = Field(default=None, max_length=512)
    email: str | None = Field(default=None, max_length=128)
    vertical: str | None = Field(default=None, max_length=64)
    websites: list[str] = Field(default_factory=list, max_length=2)


class WhatsAppMappingCreateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    whatsapp_phone_db_id: uuid.UUID
    is_default_sender: bool = False


class WhatsAppTemplateCreateRequestDTO(BaseModel):
    whatsapp_account_db_id: uuid.UUID
    name: str = Field(min_length=1, max_length=512)
    language: str = Field(default="en_US", min_length=2, max_length=32)
    category: str = Field(default="UTILITY", pattern="^(MARKETING|UTILITY|AUTHENTICATION)$")
    sub_category: str | None = Field(default=None, max_length=64)
    header_type: str | None = Field(default=None, max_length=32)
    body_text: str = Field(min_length=1, max_length=1024)
    footer_text: str | None = Field(default=None, max_length=120)
    components: list[dict[str, Any]] = Field(default_factory=list)
    allow_category_change: bool = True


class WhatsAppContactUpsertRequestDTO(BaseModel):
    phone_e164: str = Field(min_length=8, max_length=32)
    profile_name: str | None = Field(default=None, max_length=255)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    opt_in_status: str = Field(default="OPTED_IN", pattern="^(OPTED_IN|OPTED_OUT|PENDING|UNKNOWN)$")
    opt_in_source: str | None = Field(default="WEB_FORM", max_length=120)
    tags: list[str] = Field(default_factory=list)


class WhatsAppMediaPresignRequestDTO(BaseModel):
    whatsapp_phone_db_id: uuid.UUID
    media_kind: str = Field(pattern="^(IMAGE|VIDEO|AUDIO|DOCUMENT|STICKER)$")
    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=3, max_length=128)
    byte_length: int = Field(gt=0, le=104_857_600)
    is_animated_sticker: bool = False


class WhatsAppMediaCompleteRequestDTO(BaseModel):
    sha256_checksum: str | None = Field(default=None, max_length=128)
    content_base64: str | None = None


class WhatsAppSendMessageRequestDTO(BaseModel):
    whatsapp_phone_db_id: uuid.UUID
    to_phone_e164: str = Field(min_length=8, max_length=32)
    message_type: str = Field(
        default="text",
        pattern="^(text|template|image|video|audio|document|sticker|location|contacts|interactive)$",
    )
    text_body: str | None = Field(default=None, max_length=4096)
    template_id: uuid.UUID | None = None
    template_variables: dict[str, Any] = Field(default_factory=dict)
    media_asset_id: uuid.UUID | None = None
    media_url: str | None = Field(default=None, max_length=2048)
    caption: str | None = Field(default=None, max_length=1024)
    interactive: dict[str, Any] | None = None
    location_payload: dict[str, Any] | None = None
    contacts_payload: list[dict[str, Any]] | None = None
    reply_to_wa_message_id: str | None = None
    business_id: uuid.UUID | None = None
    simulate_inbound_open_window: bool = False


class WhatsAppConversationStatusUpdateDTO(BaseModel):
    status: str = Field(pattern="^(OPEN|PENDING|RESOLVED|CLOSED)$")
    assigned_user_id: uuid.UUID | None = None
    mark_read: bool = False


class WhatsAppCampaignRecipientInputDTO(BaseModel):
    phone_e164: str = Field(min_length=7, max_length=32)
    profile_name: str | None = Field(default=None, max_length=255)
    variables: dict[str, Any] = Field(default_factory=dict)


class WhatsAppCampaignParseRecipientsRequestDTO(BaseModel):
    source_format: str = Field(default="PASTE", pattern="^(CSV|XLSX|PASTE)$")
    content_text: str | None = Field(default=None, max_length=5_000_000)
    content_base64: str | None = Field(default=None, max_length=7_000_000)
    phone_column: str | None = Field(default=None, max_length=128)
    name_column: str | None = Field(default=None, max_length=128)


class WhatsAppCampaignParseRecipientsResponseDTO(BaseModel):
    headers: list[str]
    total_rows: int
    valid_count: int
    invalid_count: int
    duplicate_count: int
    rows: list[WhatsAppCampaignRecipientInputDTO]
    sample_errors: list[str]


class WhatsAppCampaignPauseRequestDTO(BaseModel):
    reason: str | None = Field(default="Manual operator pause", max_length=255)


class WhatsAppContactOptStatusUpdateDTO(BaseModel):
    opt_in_status: str = Field(pattern="^(OPTED_IN|OPTED_OUT|PENDING|UNKNOWN)$")
    reason: str = Field(default="MANUAL_OPERATOR_UPDATE", min_length=2, max_length=255)


class WhatsAppCampaignFunnelDTO(BaseModel):
    campaign_id: uuid.UUID
    campaign_name: str
    status: str
    total_recipients: int
    pending_count: int
    sent_count: int
    delivered_count: int
    read_count: int
    replied_count: int
    failed_count: int
    suppressed_131049_count: int
    opt_out_skipped_count: int
    delivery_rate_pct: float
    read_rate_pct: float
    reply_rate_pct: float
    failure_rate_pct: float


class WhatsAppGroupsEligibilityDTO(BaseModel):
    feature_flag: str = "WHATSAPP_OFFICIAL_GROUPS_API_ENABLED"
    enabled: bool
    eligible_account_type: str = "Official Business Account (OBA) on Cloud API"
    join_model: str = "INVITE_ONLY_LINK"
    max_participants_per_group: int = 8
    max_groups_per_phone: int = 10000
    required_webhook_fields: list[str]
    required_permissions: list[str]
    unsupported_features: list[str]
    consumer_group_scraping_allowed: bool = False
    policy_note: str


class WhatsAppCampaignCreateRequestDTO(BaseModel):
    whatsapp_phone_db_id: uuid.UUID
    template_db_id: uuid.UUID
    name: str = Field(min_length=2, max_length=255)
    recipient_contact_ids: list[uuid.UUID] = Field(default_factory=list, max_length=5000)
    recipient_rows: list[WhatsAppCampaignRecipientInputDTO] = Field(
        default_factory=list, max_length=5000
    )
    variables_payload: dict[str, Any] = Field(default_factory=dict)
    business_id: uuid.UUID | None = None
    scheduled_for: datetime | None = None
    timezone_name: str = Field(default="UTC", min_length=1, max_length=64)
    min_delay_seconds: int = Field(default=0, ge=0, le=300)
    max_delay_seconds: int = Field(default=0, ge=0, le=600)
    batch_size: int = Field(default=50, ge=1, le=500)
    batch_break_seconds: int = Field(default=0, ge=0, le=3600)
    daily_send_cap: int | None = Field(default=None, ge=1, le=100000)
    warmup_enabled: bool = False
    auto_pause_on_quality_drop: bool = True
    rotation_phone_ids: list[uuid.UUID] = Field(default_factory=list, max_length=25)
    dispatch_immediately: bool = False


class WhatsAppWalletTopUpRequestDTO(BaseModel):
    amount_usd: Decimal = Field(gt=Decimal("0"), le=Decimal("100000.00"))
    description: str = Field(default="Manual WhatsApp Prepaid Wallet Top-Up", max_length=255)


class WhatsAppAnalyticsQueryRequestDTO(BaseModel):
    whatsapp_account_db_id: uuid.UUID
    start_date: str | None = None
    end_date: str | None = None
    granularity: str = Field(default="DAY", pattern="^(HALF_HOUR|DAY|MONTH)$")
    refresh_remote: bool = True


class WhatsAppUnsupportedActionRequestDTO(BaseModel):
    operation_key: str = Field(min_length=3, max_length=128)


# ── Response DTOs ─────────────────────────────────────────────────────────────


class WhatsAppPhoneNumberResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_account_db_id: uuid.UUID
    connection_id: uuid.UUID
    phone_number_id: str
    display_phone_number: str
    verified_name: str
    name_status: str
    quality_rating: str
    code_verification_status: str
    platform_type: str
    throughput_level: str
    throughput_mps: int
    is_registered: bool
    registered_at: datetime | None = None
    registration_deadline_at: datetime | None = None
    two_step_pin_configured: bool
    business_profile_json: dict[str, Any]
    status: str
    created_at: datetime


class WhatsAppAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    waba_id: str
    name: str
    business_id_meta: str | None = None
    currency: str
    timezone_id: str | None = None
    account_review_status: str
    business_verification_status: str
    messaging_limit_tier: str
    daily_portfolio_limit: int
    onboarding_method: str
    embedded_signup_completed_at: datetime | None = None
    is_app_subscribed: bool
    webhook_subscribed_at: datetime | None = None
    last_synced_at: datetime | None = None
    granted_scopes_json: list[str]
    phone_numbers: list[WhatsAppPhoneNumberResponseDTO] = Field(default_factory=list)
    created_at: datetime


class WhatsAppMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    whatsapp_account_db_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID
    is_active: bool
    is_default_sender: bool
    created_at: datetime


class WhatsAppTemplateResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_account_db_id: uuid.UUID
    external_template_id: str | None = None
    name: str
    language: str
    category: str
    sub_category: str | None = None
    status: str
    quality_score: str
    rejected_reason: str | None = None
    header_type: str | None = None
    body_text: str
    footer_text: str | None = None
    components_json: list[dict[str, Any]]
    variable_names_json: list[str]
    last_synced_at: datetime | None = None
    created_at: datetime


class WhatsAppContactResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    phone_e164: str
    wa_id: str | None = None
    profile_name: str | None = None
    opt_in_status: str
    opt_in_source: str | None = None
    opt_in_at: datetime | None = None
    opt_out_at: datetime | None = None
    marketing_cooldown_until: datetime | None = None
    last_inbound_at: datetime | None = None
    last_outbound_at: datetime | None = None
    tags_json: list[str]
    created_at: datetime


class WhatsAppConversationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID
    contact_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    status: str
    last_inbound_at: datetime | None = None
    window_expires_at: datetime | None = None
    free_entry_point_expires_at: datetime | None = None
    referral_source_type: str | None = None
    last_message_at: datetime | None = None
    last_message_preview: str | None = None
    unread_count: int
    window_open: bool = False
    free_entry_point_active: bool = False
    contact: WhatsAppContactResponseDTO | None = None
    created_at: datetime


class WhatsAppMediaPresignResponseDTO(BaseModel):
    media_asset_id: uuid.UUID
    media_ref_token: str
    media_kind: str
    presigned_upload_url: str
    expires_in_seconds: int
    upload_state: str


class WhatsAppMediaAssetResponseDTO(BaseModel):
    """Sanitized media DTO (s3_key omitted)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID
    media_kind: str
    filename: str
    mime_type: str
    byte_length: int
    media_ref_token: str
    wa_media_id: str | None = None
    upload_state: str
    expires_at: datetime | None = None
    sanitized_error: str | None = None
    created_at: datetime


class WhatsAppMessageResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    conversation_db_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID
    contact_db_id: uuid.UUID
    template_db_id: uuid.UUID | None = None
    media_asset_db_id: uuid.UUID | None = None
    campaign_db_id: uuid.UUID | None = None
    direction: str
    message_type: str
    wa_message_id: str | None = None
    delivery_status: str
    pricing_category: str | None = None
    estimated_cost_usd: Decimal
    billed_cost_usd: Decimal
    is_billable: bool
    text_body: str | None = None
    payload_json: dict[str, Any]
    error_code: str | None = None
    error_message: str | None = None
    sent_at: datetime | None = None
    delivered_at: datetime | None = None
    read_at: datetime | None = None
    failed_at: datetime | None = None
    created_at: datetime


class WhatsAppCampaignRecipientResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_db_id: uuid.UUID
    contact_db_id: uuid.UUID
    message_db_id: uuid.UUID | None = None
    recipient_phone_e164: str
    status: str
    error_code: str | None = None
    retry_count: int
    created_at: datetime


class WhatsAppCampaignResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID
    template_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    status: str
    scheduled_for: datetime | None = None
    timezone_name: str = "UTC"
    min_delay_seconds: int = 0
    max_delay_seconds: int = 0
    batch_size: int = 50
    batch_break_seconds: int = 0
    daily_send_cap: int | None = None
    warmup_enabled: bool = False
    auto_pause_on_quality_drop: bool = True
    rotation_phone_ids_json: list[str] = Field(default_factory=list)
    paused_reason: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    total_recipients: int
    sent_count: int
    delivered_count: int
    read_count: int
    failed_count: int
    suppressed_131049_count: int
    opt_out_skipped_count: int
    sanitized_error: str | None = None
    created_at: datetime


class WhatsAppWalletAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    currency: str
    available_balance_usd: Decimal
    reserved_balance_usd: Decimal
    lifetime_credited_usd: Decimal
    lifetime_spent_usd: Decimal
    low_balance_threshold_usd: Decimal
    auto_pause_on_zero: bool
    updated_at: datetime


class WhatsAppWalletTransactionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    wallet_id: uuid.UUID
    message_db_id: uuid.UUID | None = None
    transaction_type: str
    amount_usd: Decimal
    balance_after_usd: Decimal
    idempotency_key: str | None = None
    description: str
    created_at: datetime


class WhatsAppAnalyticsRecordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_account_db_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID | None = None
    date_key: str
    period_start: datetime
    period_end: datetime
    pricing_category: str
    country_code: str
    volume: int
    cost_usd: Decimal
    sent_count: int
    delivered_count: int
    read_count: int
    failed_count: int
    created_at: datetime


class WhatsAppAnalyticsSummaryDTO(BaseModel):
    whatsapp_account_db_id: uuid.UUID
    waba_id: str
    pricing_model: str
    total_volume: int
    total_cost_usd: Decimal
    records: list[WhatsAppAnalyticsRecordResponseDTO]


class WhatsAppSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_account_db_id: uuid.UUID | None = None
    sync_type: str
    status: str
    items_processed: int
    api_calls_made: int
    started_at: datetime
    completed_at: datetime | None = None
    sanitized_error: str | None = None
    details_json: dict[str, Any]


class WhatsAppNotificationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_account_db_id: uuid.UUID | None = None
    whatsapp_phone_db_id: uuid.UUID | None = None
    conversation_db_id: uuid.UUID | None = None
    notification_type: str
    severity: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class WhatsAppStatusResponseDTO(BaseModel):
    provider_key: str
    api_version: str
    sandbox_mode: bool
    connected_wabas_count: int
    registered_phones_count: int
    mappings_count: int
    approved_templates_count: int
    open_conversations_count: int
    active_windows_count: int
    unread_notifications_count: int
    wallet_available_usd: Decimal
    latest_connection_status: str | None = None
    official_groups_api_enabled: bool = False
