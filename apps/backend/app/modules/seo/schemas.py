"""
Pydantic v2 Schemas (DTOs) for Enterprise SEO & Social Media Optimization (Prompt 36).
Never returns decrypted provider credentials or raw secrets; distinguishes MEASURED,
ESTIMATED, and UNAVAILABLE metrics cleanly.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _StrictDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _OrmDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ── Settings & Admin Provider Configuration ───────────────────────────────────


class SeoSettingsDTO(_OrmDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    default_max_crawl_pages: int
    default_max_crawl_depth: int
    default_crawl_rate_rps: Decimal
    default_request_timeout_seconds: int
    default_max_response_bytes: int
    respect_robots_txt: bool
    ai_optimization_enabled: bool
    recommendation_min_severity: str
    keyword_tracking_provider: str
    backlink_provider_key: str
    data_retention_days: int
    usage_limits_json: dict[str, Any] = Field(default_factory=dict)
    audit_config_json: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime | None = None


class SeoSettingsUpdateDTO(_StrictDTO):
    default_max_crawl_pages: int | None = Field(default=None, ge=1, le=500)
    default_max_crawl_depth: int | None = Field(default=None, ge=1, le=10)
    default_crawl_rate_rps: Decimal | None = Field(
        default=None, ge=Decimal("0.2"), le=Decimal("20")
    )
    default_request_timeout_seconds: int | None = Field(default=None, ge=2, le=60)
    default_max_response_bytes: int | None = Field(default=None, ge=65536, le=10_485_760)
    respect_robots_txt: bool | None = None
    ai_optimization_enabled: bool | None = None
    recommendation_min_severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"] | None = None
    keyword_tracking_provider: str | None = Field(default=None, min_length=2, max_length=64)
    backlink_provider_key: str | None = Field(default=None, min_length=2, max_length=64)
    data_retention_days: int | None = Field(default=None, ge=30, le=3650)
    usage_limits_json: dict[str, Any] | None = None
    audit_config_json: dict[str, Any] | None = None


class SeoBacklinkProviderUpsertDTO(_StrictDTO):
    provider_key: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=2, max_length=120)
    api_base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = Field(default=None, max_length=512)
    clear_api_key: bool = False
    is_enabled: bool = True
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class SeoBacklinkProviderDTO(_OrmDTO):
    id: uuid.UUID
    provider_key: str
    display_name: str
    api_base_url: str | None = None
    api_key_masked: str | None = None
    has_api_key: bool = False
    is_enabled: bool
    status: str
    last_verified_at: datetime | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


# ── Projects, Websites & Domains ──────────────────────────────────────────────


class SeoProjectCreateDTO(_StrictDTO):
    business_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    default_country: str = Field(default="US", min_length=2, max_length=8)
    default_language: str = Field(default="en", min_length=2, max_length=16)


class SeoProjectDTO(_OrmDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    default_country: str
    default_language: str
    status: str
    created_at: datetime


class SeoWebsiteCreateDTO(_StrictDTO):
    project_id: uuid.UUID | None = None
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    location_ids: list[uuid.UUID] = Field(default_factory=list)
    name: str = Field(min_length=2, max_length=200)
    website_url: str = Field(min_length=8, max_length=500)
    preferred_domain_mode: Literal["HTTPS_WWW", "HTTPS_APEX", "ANY_HTTPS"] = "HTTPS_WWW"
    gsc_connection_id: uuid.UUID | None = None
    gsc_site_url: str | None = Field(default=None, max_length=500)
    ga4_property_db_id: uuid.UUID | None = None
    sitemap_url: str | None = Field(default=None, max_length=500)
    seo_settings_json: dict[str, Any] = Field(default_factory=dict)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class SeoWebsiteUpdateDTO(_StrictDTO):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    location_id: uuid.UUID | None = None
    location_ids: list[uuid.UUID] | None = None
    preferred_domain_mode: Literal["HTTPS_WWW", "HTTPS_APEX", "ANY_HTTPS"] | None = None
    gsc_connection_id: uuid.UUID | None = None
    gsc_site_url: str | None = Field(default=None, max_length=500)
    ga4_property_db_id: uuid.UUID | None = None
    sitemap_url: str | None = Field(default=None, max_length=500)
    seo_settings_json: dict[str, Any] | None = None
    metadata_json: dict[str, Any] | None = None
    is_active: bool | None = None


class SeoWebsiteDTO(_OrmDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    project_id: uuid.UUID | None = None
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    name: str
    website_url: str
    normalized_url: str
    primary_domain: str
    preferred_domain_mode: str
    verification_status: str
    gsc_connection_id: uuid.UUID | None = None
    gsc_site_url: str | None = None
    ga4_property_db_id: uuid.UUID | None = None
    sitemap_url: str | None = None
    robots_txt_url: str | None = None
    seo_settings_json: dict[str, Any] = Field(default_factory=dict)
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    last_audit_at: datetime | None = None
    latest_health_score: int | None = None
    is_active: bool
    linked_location_ids: list[uuid.UUID] = Field(default_factory=list)
    created_at: datetime


class SeoDomainCreateDTO(_StrictDTO):
    website_id: uuid.UUID
    domain_name: str = Field(min_length=3, max_length=255)
    is_primary: bool = False
    preferred_host: str | None = Field(default=None, max_length=255)


class SeoDomainDTO(_OrmDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    website_id: uuid.UUID
    domain_name: str
    is_primary: bool
    preferred_host: str | None = None
    verification_status: str
    verified_method: str | None = None
    verified_at: datetime | None = None
    created_at: datetime


class DomainVerificationChallengeRequestDTO(_StrictDTO):
    method: Literal["DNS_TXT", "HTML_FILE", "META_TAG"]


class DomainVerificationVerifyRequestDTO(_StrictDTO):
    verification_id: uuid.UUID | None = None
    simulate_verified: bool | None = None


class SeoDomainVerificationDTO(_OrmDTO):
    id: uuid.UUID
    domain_id: uuid.UUID
    method: str
    challenge_token: str
    expected_record_target: str
    expected_record_value: str
    status: str
    attempt_count: int
    last_checked_at: datetime | None = None
    verified_at: datetime | None = None
    failure_reason: str | None = None
    evidence_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# ── Keywords ──────────────────────────────────────────────────────────────────


class SeoKeywordGroupCreateDTO(_StrictDTO):
    website_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    intent_category: Literal[
        "BRANDED",
        "NON_BRANDED",
        "INFORMATIONAL",
        "COMMERCIAL",
        "TRANSACTIONAL",
        "LOCAL",
        "COMPETITOR",
    ] = "NON_BRANDED"


class SeoKeywordGroupDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    name: str
    description: str | None = None
    intent_category: str
    created_at: datetime


class SeoKeywordCreateDTO(_StrictDTO):
    website_id: uuid.UUID
    keyword_group_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    keyword_text: str = Field(min_length=1, max_length=255)
    intent_category: Literal[
        "BRANDED",
        "NON_BRANDED",
        "INFORMATIONAL",
        "COMMERCIAL",
        "TRANSACTIONAL",
        "LOCAL",
        "COMPETITOR",
    ] = "NON_BRANDED"
    status: Literal["ACTIVE", "PAUSED", "OPPORTUNITY", "ARCHIVED"] = "ACTIVE"
    target_url: str | None = Field(default=None, max_length=500)
    country_code: str = Field(default="ALL", min_length=2, max_length=8)
    device_type: Literal["ALL", "DESKTOP", "MOBILE", "TABLET"] = "ALL"
    language_code: str = Field(default="en", min_length=2, max_length=16)
    tags_json: list[str] = Field(default_factory=list, max_length=20)


class SeoKeywordUpdateDTO(_StrictDTO):
    keyword_group_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    intent_category: (
        Literal[
            "BRANDED",
            "NON_BRANDED",
            "INFORMATIONAL",
            "COMMERCIAL",
            "TRANSACTIONAL",
            "LOCAL",
            "COMPETITOR",
        ]
        | None
    ) = None
    status: Literal["ACTIVE", "PAUSED", "OPPORTUNITY", "ARCHIVED"] | None = None
    target_url: str | None = Field(default=None, max_length=500)
    tags_json: list[str] | None = None


class SeoKeywordDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    keyword_group_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    keyword_text: str
    intent_category: str
    status: str
    target_url: str | None = None
    country_code: str
    device_type: str
    language_code: str
    tags_json: list[str] = Field(default_factory=list)
    latest_clicks: int | None = None
    latest_impressions: int | None = None
    latest_ctr: Decimal | None = None
    latest_avg_position: Decimal | None = None
    latest_search_volume: int | None = None
    latest_difficulty: Decimal | None = None
    volume_provenance: str
    position_provenance: str
    data_source: str
    last_observed_at: datetime | None = None
    created_at: datetime


class SeoKeywordObservationDTO(_OrmDTO):
    id: uuid.UUID
    keyword_id: uuid.UUID
    observed_date: date
    data_source: str
    provenance_type: str
    clicks: int | None = None
    impressions: int | None = None
    ctr: Decimal | None = None
    avg_position: Decimal | None = None
    search_volume: int | None = None
    keyword_difficulty: Decimal | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


# ── Audits & Page Analysis ────────────────────────────────────────────────────


class SeoAuditRunRequestDTO(_StrictDTO):
    website_id: uuid.UUID
    max_pages: int | None = Field(default=None, ge=1, le=200)
    max_depth: int | None = Field(default=None, ge=0, le=8)
    respect_robots_txt: bool | None = None
    run_async: bool = False


class SeoAuditScheduleCreateDTO(_StrictDTO):
    website_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    frequency: Literal["DAILY", "WEEKLY", "BIWEEKLY", "MONTHLY"] = "WEEKLY"
    timezone_name: str = Field(default="UTC", min_length=2, max_length=64)
    max_pages: int = Field(default=25, ge=1, le=200)
    max_depth: int = Field(default=3, ge=1, le=8)
    respect_robots_txt: bool = True


class SeoAuditScheduleDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    name: str
    frequency: str
    timezone_name: str
    max_pages: int
    max_depth: int
    respect_robots_txt: bool
    is_active: bool
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    created_at: datetime


class SeoAuditJobDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    schedule_id: uuid.UUID | None = None
    trigger_type: str
    status: str
    seed_url: str
    max_pages: int
    max_depth: int
    respect_robots_txt: bool
    pages_crawled: int
    pages_skipped: int
    issues_detected: int
    critical_issues: int
    overall_health_score: int | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    sanitized_error: str | None = None
    created_at: datetime


class SeoAuditResultDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    audit_job_id: uuid.UUID
    score_disclaimer: str
    overall_score: int
    technical_score: int
    on_page_score: int
    structured_data_score: int
    accessibility_ux_score: int
    robots_txt_present: bool
    sitemap_present: bool
    https_enforced: bool
    summary_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SeoPageSnapshotDTO(_OrmDTO):
    id: uuid.UUID
    audit_job_id: uuid.UUID
    page_url: str
    canonical_url: str | None = None
    status_code: int
    response_time_ms: int
    crawl_depth: int
    content_type: str | None = None
    title: str | None = None
    meta_description: str | None = None
    h1_count: int
    word_count: int
    images_total: int
    images_missing_alt: int
    internal_links_count: int
    external_links_count: int
    is_indexable: bool
    has_viewport_meta: bool
    open_graph_json: dict[str, Any] = Field(default_factory=dict)
    twitter_card_json: dict[str, Any] = Field(default_factory=dict)
    structured_data_types_json: list[str] = Field(default_factory=list)
    analysis_json: dict[str, Any] = Field(default_factory=dict)


class SeoIssueDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    audit_job_id: uuid.UUID
    category: str
    severity: str
    rule_code: str
    title: str
    description: str
    affected_url: str
    recommended_fix: str
    evidence_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SeoAuditExecutionLogDTO(_OrmDTO):
    id: uuid.UUID
    audit_job_id: uuid.UUID
    level: str
    event_code: str
    target_url: str | None = None
    message: str
    details_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# ── Recommendations ───────────────────────────────────────────────────────────


class SeoRecommendationUpdateDTO(_StrictDTO):
    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED", "DISMISSED"] | None = None
    assigned_to_user_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SeoRecommendationDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    source: str
    affected_resource: str
    title: str
    description: str
    priority: str
    evidence_json: dict[str, Any] = Field(default_factory=dict)
    suggested_action: str
    status: str
    assigned_to_user_id: uuid.UUID | None = None
    notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# ── Competitors, Backlinks, Local SEO, SMO & AI Optimization ──────────────────


class SeoCompetitorCreateDTO(_StrictDTO):
    website_id: uuid.UUID | None = None
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    competitor_name: str = Field(min_length=2, max_length=200)
    competitor_url: str = Field(min_length=8, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)


class SeoCompetitorDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID | None = None
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    competitor_name: str
    competitor_domain: str
    competitor_url: str
    notes: str | None = None
    last_analyzed_at: datetime | None = None
    latest_health_score: int | None = None
    latest_snapshot_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SeoBacklinkObservationDTO(_OrmDTO):
    id: uuid.UUID
    website_id: uuid.UUID
    provider_key: str
    referring_domain: str
    source_url: str
    target_url: str
    anchor_text: str | None = None
    link_type: str
    link_status: str
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None


class SeoSocialOptimizationAnalyzeDTO(_StrictDTO):
    business_id: uuid.UUID
    platforms: list[
        Literal["facebook", "instagram", "linkedin", "x", "youtube", "pinterest", "gbp"]
    ] = Field(
        default_factory=lambda: ["facebook", "instagram", "linkedin", "x", "youtube", "pinterest"]
    )
    sample_caption: str | None = Field(default=None, max_length=3000)
    target_url: str | None = Field(default=None, max_length=500)


class SeoSocialOptimizationReportDTO(_OrmDTO):
    id: uuid.UUID
    business_id: uuid.UUID
    platform: str
    account_ref: str
    account_name: str
    profile_completeness_score: int
    publishing_consistency_score: int
    discoverability_score: int
    posts_last_30d: int
    engagement_rate_pct: Decimal | None = None
    bio_recommendations_json: list[str] = Field(default_factory=list)
    hashtag_suggestions_json: list[str] = Field(default_factory=list)
    media_recommendations_json: list[str] = Field(default_factory=list)
    link_optimization_json: dict[str, Any] = Field(default_factory=dict)
    findings_json: list[dict[str, Any]] = Field(default_factory=list)
    limitations_note: str
    created_at: datetime


class SeoAiOptimizeRequestDTO(_StrictDTO):
    website_id: uuid.UUID | None = None
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    platform: str = Field(default="seo", max_length=48)
    audience: str | None = Field(default=None, max_length=500)
    keyword_group_id: uuid.UUID | None = None
    keywords: list[str] = Field(default_factory=list, max_length=20)
    content_type: Literal[
        "SEO_BRIEF",
        "METADATA_OPTIMIZATION",
        "HEADING_FAQ_STRUCTURE",
        "CONTENT_REFRESH",
        "INTERNAL_LINKING",
        "SOCIAL_CAPTION",
        "GBP_REVIEW_REPLY_SUGGESTION",
    ] = "SEO_BRIEF"
    source_url: str | None = Field(default=None, max_length=500)
    source_text: str | None = Field(default=None, max_length=6000)


class LandingPageCroAnalyzeRequestDTO(_StrictDTO):
    url: str = Field(min_length=8, max_length=1000)
    business_id: uuid.UUID
    website_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    target_audience: str | None = Field(default=None, max_length=500)
    conversion_goal: str | None = Field(default=None, max_length=300)
    provider_key: str = Field(default="openai", max_length=64)
    model_key: str = Field(default="gpt-4o", max_length=64)
    save_recommendations: bool = False


class LandingPageCroTipDTO(BaseModel):
    rank: int
    category: str
    impact: Literal["HIGH", "MEDIUM", "LOW"] | str
    title: str
    current_issue: str
    recommended_fix: str
    copy_rewrite: str | None = None


class LandingPageCroAnalyzeResponseDTO(BaseModel):
    url: str
    final_url: str
    status_code: int
    response_time_ms: int
    provider_key: str
    model_key: str
    is_sandbox: bool
    tokens_used: int
    failover_trail: list[dict[str, Any]] = Field(default_factory=list)
    overall_score: int
    dimension_scores: dict[str, int] = Field(default_factory=dict)
    roast_summary: str
    strengths: list[str] = Field(default_factory=list)
    critical_blockers: list[str] = Field(default_factory=list)
    optimization_tips: list[LandingPageCroTipDTO] = Field(default_factory=list)
    page_signals: dict[str, Any] = Field(default_factory=dict)
    saved_recommendation_ids: list[uuid.UUID] = Field(default_factory=list)
