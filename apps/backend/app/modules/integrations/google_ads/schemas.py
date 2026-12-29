"""
Pydantic v2 Request & Response Contracts for Google Ads API v26 Integration.
All secrets, OAuth credentials, and developer tokens remain strictly redacted from responses.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GoogleAdsOAuthAuthorizeRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    redirect_uri: str
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    scopes: list[str] | None = None


class GoogleAdsOAuthCallbackRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    login_customer_id: str | None = None


class GoogleAdsDiscoverRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: uuid.UUID
    login_customer_id: str | None = None


class GoogleAdsMappingCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_account_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    max_daily_budget_micros: int | None = Field(default=None, ge=1_000_000)


class GoogleAdsBudgetCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_account_db_id: uuid.UUID
    name: str = Field(min_length=2, max_length=255)
    amount_micros: int = Field(ge=1_000_000)
    delivery_method: Literal["STANDARD", "ACCELERATED"] = "STANDARD"
    explicitly_shared: bool = False
    confirm_spend_action: bool = False


class GoogleAdsBudgetUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=255)
    amount_micros: int | None = Field(default=None, ge=1_000_000)
    confirm_spend_action: bool = False


class GoogleAdsCampaignCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_account_db_id: uuid.UUID
    name: str = Field(min_length=2, max_length=255)
    advertising_channel_type: Literal[
        "SEARCH", "DISPLAY", "SHOPPING", "VIDEO", "PERFORMANCE_MAX", "DEMAND_GEN"
    ] = "SEARCH"
    advertising_channel_sub_type: str | None = None
    bidding_strategy_type: Literal[
        "MANUAL_CPC",
        "MANUAL_CPM",
        "MAXIMIZE_CLICKS",
        "MAXIMIZE_CONVERSIONS",
        "MAXIMIZE_CONVERSION_VALUE",
        "TARGET_CPA",
        "TARGET_ROAS",
    ] = "MAXIMIZE_CONVERSIONS"
    contains_eu_political_advertising: Literal[
        "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
        "CONTAINS_EU_POLITICAL_ADVERTISING",
    ] = "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING"
    daily_budget_micros: int = Field(ge=1_000_000)
    budget_db_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    socionai_campaign_ref: str | None = Field(default=None, max_length=128)
    target_cpa_micros: int | None = None
    target_roas: float | None = None
    start_date: str | None = None
    end_date: str | None = None
    network_settings: dict[str, Any] = Field(default_factory=dict)
    targeting: dict[str, Any] = Field(default_factory=dict)
    activate_immediately: bool = False
    confirm_spend_action: bool = False


class GoogleAdsCampaignUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=255)
    socionai_campaign_ref: str | None = Field(default=None, max_length=128)
    bidding_strategy_type: (
        Literal[
            "MANUAL_CPC",
            "MANUAL_CPM",
            "MAXIMIZE_CLICKS",
            "MAXIMIZE_CONVERSIONS",
            "MAXIMIZE_CONVERSION_VALUE",
            "TARGET_CPA",
            "TARGET_ROAS",
        ]
        | None
    ) = None
    target_cpa_micros: int | None = None
    target_roas: float | None = None
    daily_budget_micros: int | None = Field(default=None, ge=1_000_000)
    start_date: str | None = None
    end_date: str | None = None
    network_settings: dict[str, Any] | None = None
    targeting: dict[str, Any] | None = None
    confirm_spend_action: bool = False


class GoogleAdsSpendConfirmationDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_spend_action: bool = False
    confirmation_note: str | None = Field(default=None, max_length=500)


class GoogleAdsAdGroupCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_campaign_db_id: uuid.UUID
    name: str = Field(min_length=2, max_length=255)
    ad_group_type: str = "SEARCH_STANDARD"
    cpc_bid_micros: int | None = Field(default=None, ge=10_000)
    is_asset_group: bool = False


class GoogleAdsAdGroupUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=255)
    status: Literal["ENABLED", "PAUSED", "REMOVED"] | None = None
    cpc_bid_micros: int | None = Field(default=None, ge=10_000)


class GoogleAdsTextAssetDTO(BaseModel):
    text: str
    pinned_field: str | None = None


class GoogleAdsAdCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_ad_group_db_id: uuid.UUID
    ad_type: Literal[
        "RESPONSIVE_SEARCH_AD",
        "RESPONSIVE_DISPLAY_AD",
        "VIDEO_RESPONSIVE_AD",
        "DEMAND_GEN_MULTI_ASSET_AD",
    ] = "RESPONSIVE_SEARCH_AD"
    headlines: list[GoogleAdsTextAssetDTO] = Field(default_factory=list)
    descriptions: list[GoogleAdsTextAssetDTO] = Field(default_factory=list)
    final_urls: list[str] = Field(default_factory=list)
    path1: str | None = None
    path2: str | None = None
    business_name: str | None = None
    call_to_action_text: str | None = None
    media_assets: list[dict[str, Any]] = Field(default_factory=list)


class GoogleAdsKeywordCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_campaign_db_id: uuid.UUID
    google_ads_ad_group_db_id: uuid.UUID | None = None
    text: str = Field(min_length=1, max_length=80)
    match_type: Literal["EXACT", "PHRASE", "BROAD"] = "PHRASE"
    is_negative: bool = False
    cpc_bid_micros: int | None = Field(default=None, ge=10_000)


class GoogleAdsKeywordUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ENABLED", "PAUSED", "REMOVED"] | None = None
    match_type: Literal["EXACT", "PHRASE", "BROAD"] | None = None
    cpc_bid_micros: int | None = Field(default=None, ge=10_000)


class GoogleAdsReportQueryRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_ads_account_db_id: uuid.UUID
    entity_level: Literal["ACCOUNT", "CAMPAIGN", "AD_GROUP", "AD", "KEYWORD"] = "CAMPAIGN"
    start_date: str
    end_date: str
    compare_start_date: str | None = None
    compare_end_date: str | None = None
    segment_by: Literal["NONE", "DATE", "DEVICE"] = "NONE"
    metrics: list[str] = Field(
        default_factory=lambda: [
            "impressions",
            "clicks",
            "cost_micros",
            "average_cpc",
            "ctr",
            "conversions",
            "conversions_value",
            "cost_per_conversion",
            "roas",
        ]
    )
    refresh_remote: bool = True


class GoogleAdsUnsupportedActionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: str


# ── Response DTOs ─────────────────────────────────────────────────────────────


class GoogleAdsStatusResponseDTO(BaseModel):
    provider_key: str
    api_version: str
    sandbox_mode: bool
    sandbox_scenario: str
    project_access_level: str
    developer_token_configured: bool
    developer_token_sunset_note: str
    spend_disclaimer: str
    connected_accounts_count: int
    manager_accounts_count: int
    campaigns_count: int
    active_campaigns_count: int
    pending_approval_campaigns_count: int
    conversion_actions_count: int
    latest_connection_id: uuid.UUID | None = None
    latest_connection_status: str | None = None


class GoogleAdsAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    customer_id: str
    resource_name: str
    descriptive_name: str
    is_manager: bool
    manager_customer_id: str | None = None
    login_customer_id: str | None = None
    hierarchy_level: int
    currency_code: str
    time_zone: str
    account_status: str
    is_test_account: bool
    billing_configured: bool
    project_access_level: str
    last_synced_at: datetime | None = None
    granted_scopes_json: list[str]
    created_at: datetime


class GoogleAdsMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    google_ads_account_db_id: uuid.UUID
    max_daily_budget_micros: int | None = None
    is_active: bool
    created_at: datetime


class GoogleAdsBudgetResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    external_budget_id: str
    budget_resource_name: str
    name: str
    amount_micros: int
    amount_formatted: str = "0.00"
    currency_code: str
    delivery_method: str
    explicitly_shared: bool
    reference_count: int
    status: str
    last_confirmed_at: datetime | None = None
    created_at: datetime


class GoogleAdsCampaignResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    budget_db_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    socionai_campaign_ref: str | None = None
    external_campaign_id: str
    resource_name: str
    name: str
    advertising_channel_type: str
    advertising_channel_sub_type: str | None = None
    campaign_status: str
    serving_status: str
    approval_state: str
    contains_eu_political_advertising: str
    bidding_strategy_type: str
    target_cpa_micros: int | None = None
    target_roas: float | None = None
    daily_budget_micros: int
    daily_budget_formatted: str = "0.00"
    currency_code: str
    start_date: str | None = None
    end_date: str | None = None
    network_settings_json: dict[str, Any]
    targeting_json: dict[str, Any]
    spend_confirmed_at: datetime | None = None
    last_synced_at: datetime | None = None
    created_at: datetime


class GoogleAdsAdGroupResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    google_ads_campaign_db_id: uuid.UUID
    external_ad_group_id: str
    resource_name: str
    name: str
    ad_group_type: str
    status: str
    cpc_bid_micros: int | None = None
    cpm_bid_micros: int | None = None
    is_asset_group: bool
    created_at: datetime


class GoogleAdsAdResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    google_ads_campaign_db_id: uuid.UUID
    google_ads_ad_group_db_id: uuid.UUID
    external_ad_id: str
    resource_name: str
    ad_type: str
    status: str
    policy_approval_status: str
    policy_review_status: str
    headlines_json: list[dict[str, Any]]
    descriptions_json: list[dict[str, Any]]
    final_urls_json: list[str]
    path1: str | None = None
    path2: str | None = None
    business_name: str | None = None
    call_to_action_text: str | None = None
    created_at: datetime


class GoogleAdsKeywordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    google_ads_campaign_db_id: uuid.UUID
    google_ads_ad_group_db_id: uuid.UUID | None = None
    external_criterion_id: str
    resource_name: str
    text: str
    match_type: str
    is_negative: bool
    status: str
    cpc_bid_micros: int | None = None
    created_at: datetime


class GoogleAdsConversionActionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    external_conversion_action_id: str
    resource_name: str
    name: str
    category: str
    action_type: str
    status: str
    counting_type: str
    attribution_model: str
    primary_for_goal: bool
    all_conversions: float
    all_conversions_value: float
    tag_setup_notes: str
    last_synced_at: datetime | None = None


class GoogleAdsPerformanceRecordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    google_ads_campaign_db_id: uuid.UUID | None = None
    entity_level: str
    external_entity_id: str
    entity_name: str
    date_key: str
    segment_key: str
    currency_code: str
    impressions: int
    clicks: int
    cost_micros: int
    cost_formatted: str = "0.00"
    average_cpc_micros: int
    ctr: float
    conversions: float
    conversions_value: float
    conversion_rate: float
    cost_per_conversion_micros: int | None = None
    roas: float | None = None


class GoogleAdsReportSummaryResponseDTO(BaseModel):
    currency_code: str
    entity_level: str
    operations_consumed: int = 0
    total_impressions: int = 0
    total_clicks: int = 0
    total_cost_micros: int = 0
    total_cost_formatted: str = "0.00"
    total_conversions: float = 0.0
    total_conversions_value: float = 0.0
    blended_ctr: float = 0.0
    blended_roas: float | None = None
    previous_period_comparison: dict[str, Any] | None = None
    records: list[GoogleAdsPerformanceRecordResponseDTO] = Field(default_factory=list)


class GoogleAdsSyncCheckpointResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_ads_account_db_id: uuid.UUID
    sync_scope: str
    last_synced_date: str | None = None
    status: str
    items_processed: int
    operations_consumed: int
    sanitized_error: str | None = None
    last_run_at: datetime | None = None
