"""
SQLAlchemy 2.0 Declarative Models for Google Ads API v26 Integration.
All 10 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS),
explicit B-tree FK indexes, composite (organization_id, created_at DESC) indexes,
exact 64-bit integer micros for currency-safe spend/budget precision,
and reuse Prompt 17 OAuth/Vault and Prompt 16 Business/Location entities.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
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

# ── Enumerations ──────────────────────────────────────────────────────────────


class GoogleAdsAccessTier(str, enum.Enum):
    TEST = "TEST"
    EXPLORER = "EXPLORER"
    BASIC = "BASIC"
    STANDARD = "STANDARD"


class GoogleAdsCustomerStatus(str, enum.Enum):
    ENABLED = "ENABLED"
    CANCELED = "CANCELED"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"
    UNSPECIFIED = "UNSPECIFIED"


class GoogleAdsChannelType(str, enum.Enum):
    SEARCH = "SEARCH"
    DISPLAY = "DISPLAY"
    SHOPPING = "SHOPPING"
    VIDEO = "VIDEO"
    PERFORMANCE_MAX = "PERFORMANCE_MAX"
    DEMAND_GEN = "DEMAND_GEN"


class GoogleAdsBiddingStrategyType(str, enum.Enum):
    MANUAL_CPC = "MANUAL_CPC"
    MANUAL_CPM = "MANUAL_CPM"
    MAXIMIZE_CLICKS = "MAXIMIZE_CLICKS"
    MAXIMIZE_CONVERSIONS = "MAXIMIZE_CONVERSIONS"
    MAXIMIZE_CONVERSION_VALUE = "MAXIMIZE_CONVERSION_VALUE"
    TARGET_CPA = "TARGET_CPA"
    TARGET_ROAS = "TARGET_ROAS"


class GoogleAdsEuPoliticalStatus(str, enum.Enum):
    DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING = "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING"
    CONTAINS_EU_POLITICAL_ADVERTISING = "CONTAINS_EU_POLITICAL_ADVERTISING"


class GoogleAdsEntityStatus(str, enum.Enum):
    ENABLED = "ENABLED"
    PAUSED = "PAUSED"
    REMOVED = "REMOVED"


class GoogleAdsApprovalStatus(str, enum.Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class GoogleAdsAdPolicyStatus(str, enum.Enum):
    PENDING_REVIEW = "PENDING_REVIEW"
    REVIEWED = "REVIEWED"
    APPROVED = "APPROVED"
    APPROVED_LIMITED = "APPROVED_LIMITED"
    DISAPPROVED = "DISAPPROVED"
    ELIGIBLE = "ELIGIBLE"


class GoogleAdsAdType(str, enum.Enum):
    RESPONSIVE_SEARCH_AD = "RESPONSIVE_SEARCH_AD"
    RESPONSIVE_DISPLAY_AD = "RESPONSIVE_DISPLAY_AD"
    VIDEO_RESPONSIVE_AD = "VIDEO_RESPONSIVE_AD"
    DEMAND_GEN_MULTI_ASSET_AD = "DEMAND_GEN_MULTI_ASSET_AD"


class GoogleAdsKeywordMatchType(str, enum.Enum):
    EXACT = "EXACT"
    PHRASE = "PHRASE"
    BROAD = "BROAD"


class GoogleAdsReportLevel(str, enum.Enum):
    ACCOUNT = "ACCOUNT"
    CAMPAIGN = "CAMPAIGN"
    AD_GROUP = "AD_GROUP"
    AD = "AD"
    KEYWORD = "KEYWORD"


# ── 1. Connected Customer / MCC Accounts & Business Mapping ───────────────────


class GoogleAdsAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Google Ads Customer or Manager (MCC) Account discovered via v26 API."""

    __tablename__ = "google_ads_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "customer_id", name="uq_gads_accounts_org_cid"),
        Index("ix_gads_accounts_org_created", "organization_id", desc("created_at")),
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
    customer_id: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(128), nullable=False)
    descriptive_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_manager: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    manager_customer_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    login_customer_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    hierarchy_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    time_zone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    account_status: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsCustomerStatus.ENABLED.value, nullable=False
    )
    is_test_account: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    billing_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    project_access_level: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsAccessTier.TEST.value, nullable=False
    )
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class GoogleAdsBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Links a connected Google Ads Customer Account to a SocionAI Business & optional Branch."""

    __tablename__ = "google_ads_business_mappings"
    __table_args__ = (Index("ix_gads_biz_map_org_created", "organization_id", desc("created_at")),)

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
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    max_daily_budget_micros: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )


# ── 2. Budgets & Campaigns ────────────────────────────────────────────────────


class GoogleAdsBudget(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Google Ads CampaignBudget configured with exact integer micros & currency."""

    __tablename__ = "google_ads_budgets"
    __table_args__ = (
        UniqueConstraint("organization_id", "budget_resource_name", name="uq_gads_budget_res"),
        Index("ix_gads_budgets_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_budget_id: Mapped[str] = mapped_column(String(64), nullable=False)
    budget_resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    amount_micros: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    delivery_method: Mapped[str] = mapped_column(String(32), default="STANDARD", nullable=False)
    explicitly_shared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reference_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ENABLED", nullable=False)
    last_confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    last_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class GoogleAdsCampaign(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Google Ads Campaign with channel compatibility, SocionAI linkage & spend safety tracking."""

    __tablename__ = "google_ads_campaigns"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "external_campaign_id",
            name="uq_gads_campaign_ext",
        ),
        UniqueConstraint("organization_id", "idempotency_key", name="uq_gads_campaign_idem"),
        Index("ix_gads_campaigns_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    budget_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_budgets.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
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
    socionai_campaign_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_campaign_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    advertising_channel_type: Mapped[str] = mapped_column(String(32), nullable=False)
    advertising_channel_sub_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    campaign_status: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsEntityStatus.PAUSED.value, nullable=False
    )
    serving_status: Mapped[str] = mapped_column(String(64), default="NONE", nullable=False)
    approval_state: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsApprovalStatus.PENDING_APPROVAL.value, nullable=False
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    spend_confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    spend_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    contains_eu_political_advertising: Mapped[str] = mapped_column(
        String(64),
        default=GoogleAdsEuPoliticalStatus.DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING.value,
        nullable=False,
    )
    bidding_strategy_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_cpa_micros: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    target_roas: Mapped[float | None] = mapped_column(Float, nullable=True)
    daily_budget_micros: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    start_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    network_settings_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    targeting_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    optimization_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── 3. Ad Groups, Ads & Keywords ──────────────────────────────────────────────


class GoogleAdsAdGroup(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Ad Group (or PMax AssetGroup record) scoped to a GoogleAdsCampaign."""

    __tablename__ = "google_ads_ad_groups"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_campaign_db_id",
            "external_ad_group_id",
            name="uq_gads_adgroup_ext",
        ),
        Index("ix_gads_adgroups_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_campaign_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_campaigns.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_ad_group_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    ad_group_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsEntityStatus.ENABLED.value, nullable=False
    )
    cpc_bid_micros: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    cpm_bid_micros: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_asset_group: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class GoogleAdsAd(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Google Ads Creative (RSA, RDA, Video) tracking policy review state honestly."""

    __tablename__ = "google_ads_ads"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_ad_group_db_id",
            "external_ad_id",
            name="uq_gads_ad_ext",
        ),
        Index("ix_gads_ads_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_campaign_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_campaigns.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_ad_group_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_ad_groups.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_ad_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ad_type: Mapped[str] = mapped_column(
        String(64), default=GoogleAdsAdType.RESPONSIVE_SEARCH_AD.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsEntityStatus.ENABLED.value, nullable=False
    )
    policy_approval_status: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsAdPolicyStatus.PENDING_REVIEW.value, nullable=False
    )
    policy_review_status: Mapped[str] = mapped_column(
        String(32), default="REVIEW_IN_PROGRESS", nullable=False
    )
    headlines_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    descriptions_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    final_urls_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    path1: Mapped[str | None] = mapped_column(String(32), nullable=True)
    path2: Mapped[str | None] = mapped_column(String(32), nullable=True)
    business_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    call_to_action_text: Mapped[str | None] = mapped_column(String(64), nullable=True)
    media_assets_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    policy_topics_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class GoogleAdsKeyword(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Positive Search keywords (EXACT/PHRASE/BROAD) or negative keyword exclusions."""

    __tablename__ = "google_ads_keywords"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_campaign_db_id",
            "external_criterion_id",
            name="uq_gads_kw_ext",
        ),
        Index("ix_gads_keywords_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_campaign_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_campaigns.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_ad_group_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_ad_groups.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    external_criterion_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    text: Mapped[str] = mapped_column(String(255), nullable=False)
    match_type: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsKeywordMatchType.PHRASE.value, nullable=False
    )
    is_negative: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=GoogleAdsEntityStatus.ENABLED.value, nullable=False
    )
    cpc_bid_micros: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


# ── 4. Conversion Actions, Performance Reporting & Sync Checkpoints ───────────


class GoogleAdsConversionAction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Read-only ConversionAction discovered via GAQL with tag prerequisites."""

    __tablename__ = "google_ads_conversion_actions"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "external_conversion_action_id",
            name="uq_gads_conv_action_ext",
        ),
        Index("ix_gads_conv_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_conversion_action_id: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    counting_type: Mapped[str] = mapped_column(String(64), default="MANY_PER_CLICK", nullable=False)
    attribution_model: Mapped[str] = mapped_column(
        String(64), default="DATA_DRIVEN", nullable=False
    )
    primary_for_goal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    all_conversions: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    all_conversions_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tag_setup_notes: Mapped[str] = mapped_column(
        Text,
        default="Requires external Google Tag (gtag.js) or Google Tag Manager & Enhanced Conversions on target site.",
        nullable=False,
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GoogleAdsPerformanceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Currency-scoped GAQL reporting record at Account, Campaign, AdGroup, Ad, or Keyword level."""

    __tablename__ = "google_ads_performance_records"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "entity_level",
            "external_entity_id",
            "date_key",
            "segment_key",
            name="uq_gads_perf_key",
        ),
        Index("ix_gads_perf_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_campaign_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_campaigns.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    entity_level: Mapped[str] = mapped_column(String(32), nullable=False)
    external_entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_name: Mapped[str] = mapped_column(String(255), nullable=False)
    date_key: Mapped[str] = mapped_column(String(16), nullable=False)
    segment_key: Mapped[str] = mapped_column(String(64), default="ALL", nullable=False)
    currency_code: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    impressions: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    cost_micros: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    average_cpc_micros: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    ctr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    conversions: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    conversions_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    conversion_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_per_conversion_micros: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    roas: Mapped[float | None] = mapped_column(Float, nullable=True)


class GoogleAdsSyncCheckpoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Incremental GAQL sync cursor & daily operation quota telemetry."""

    __tablename__ = "google_ads_sync_checkpoints"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "google_ads_account_db_id",
            "sync_scope",
            name="uq_gads_sync_ckpt",
        ),
        Index("ix_gads_ckpt_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_ads_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_ads_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sync_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    last_synced_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    next_page_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="SUCCEEDED", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    operations_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
