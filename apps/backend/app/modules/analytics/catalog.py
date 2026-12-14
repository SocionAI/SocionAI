"""
Normalized Analytics Metric Catalog, Provider Capability Matrix, and Reusable BI Templates.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics.models import AnalyticsMetricDefinition, BiReportTemplate

SUPPORTED_PLATFORMS: tuple[str, ...] = (
    "gbp",
    "facebook",
    "instagram",
    "linkedin",
    "x",
    "youtube",
    "pinterest",
    "whatsapp",
    "google_ads",
    "google_analytics",
)

PLATFORM_DISPLAY_NAMES: dict[str, str] = {
    "gbp": "Google Business Profile",
    "facebook": "Facebook Pages",
    "instagram": "Instagram Professional",
    "linkedin": "LinkedIn",
    "x": "X (Twitter)",
    "youtube": "YouTube",
    "pinterest": "Pinterest",
    "whatsapp": "WhatsApp Business",
    "google_ads": "Google Ads",
    "google_analytics": "Google Analytics 4",
}


@dataclass(frozen=True)
class MetricSpec:
    metric_key: str
    display_name: str
    category: str
    unit: str
    aggregation_type: str
    supported_providers: tuple[str, ...]
    is_financial: bool = False
    is_advertising: bool = False
    description: str = ""


METRIC_SPECS: tuple[MetricSpec, ...] = (
    MetricSpec(
        metric_key="impressions",
        display_name="Impressions",
        category="visibility",
        unit="count",
        aggregation_type="SUM",
        supported_providers=(
            "gbp",
            "facebook",
            "instagram",
            "linkedin",
            "x",
            "pinterest",
            "google_ads",
        ),
        description="Total content, profile, or ad impressions reported by connected providers.",
    ),
    MetricSpec(
        metric_key="reach",
        display_name="Reach",
        category="visibility",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("facebook", "instagram"),
        description="Unique accounts reached where supported by provider APIs.",
    ),
    MetricSpec(
        metric_key="engagement",
        display_name="Engagements",
        category="engagement",
        unit="count",
        aggregation_type="SUM",
        supported_providers=(
            "gbp",
            "facebook",
            "instagram",
            "linkedin",
            "x",
            "youtube",
            "pinterest",
        ),
        description="Total likes, comments, shares, saves, clicks, or business interactions.",
    ),
    MetricSpec(
        metric_key="engagement_rate",
        display_name="Engagement Rate",
        category="engagement",
        unit="percent",
        aggregation_type="RATIO",
        supported_providers=("facebook", "instagram", "linkedin", "x", "pinterest"),
        description="Engagement divided by impressions where both numerator and denominator exist.",
    ),
    MetricSpec(
        metric_key="followers",
        display_name="Followers / Subscribers",
        category="audience",
        unit="count",
        aggregation_type="LAST",
        supported_providers=("facebook", "instagram", "linkedin", "x", "youtube", "pinterest"),
        description="Latest reported follower or subscriber count per connected account.",
    ),
    MetricSpec(
        metric_key="followers_gained",
        display_name="Net Audience Growth",
        category="audience",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("linkedin", "youtube", "facebook", "instagram"),
        description="Net new followers or subscribers gained during the period.",
    ),
    MetricSpec(
        metric_key="profile_views",
        display_name="Profile & Page Views",
        category="visibility",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("gbp", "facebook", "instagram", "linkedin", "x", "google_analytics"),
        description="Profile impressions/page views reported by supported platforms.",
    ),
    MetricSpec(
        metric_key="website_clicks",
        display_name="Website Clicks",
        category="traffic",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("gbp", "pinterest", "x", "linkedin"),
        description="Outbound website clicks from social profiles, pins, or GBP listings.",
    ),
    MetricSpec(
        metric_key="clicks",
        display_name="Clicks",
        category="traffic",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("gbp", "linkedin", "x", "pinterest", "google_ads"),
        description="Total link, ad, pin, or profile action clicks.",
    ),
    MetricSpec(
        metric_key="calls",
        display_name="Call Clicks",
        category="local_seo",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("gbp",),
        description="Google Business Profile phone call clicks.",
    ),
    MetricSpec(
        metric_key="direction_requests",
        display_name="Direction Requests",
        category="local_seo",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("gbp",),
        description="Google Business Profile driving direction requests.",
    ),
    MetricSpec(
        metric_key="reviews_count",
        display_name="Reviews Received",
        category="reputation",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("gbp",),
        description="Customer reviews recorded within the reporting window.",
    ),
    MetricSpec(
        metric_key="average_review_rating",
        display_name="Average Rating",
        category="reputation",
        unit="rating",
        aggregation_type="AVG",
        supported_providers=("gbp",),
        description="Average star rating (1.0 - 5.0) from verified customer reviews.",
    ),
    MetricSpec(
        metric_key="sessions",
        display_name="Website Sessions",
        category="web",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("google_analytics",),
        description="Google Analytics 4 website sessions.",
    ),
    MetricSpec(
        metric_key="users",
        display_name="Website Users",
        category="web",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("google_analytics",),
        description="Active website users reported by Google Analytics 4.",
    ),
    MetricSpec(
        metric_key="new_users",
        display_name="New Users",
        category="web",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("google_analytics",),
        description="New users reported by Google Analytics 4.",
    ),
    MetricSpec(
        metric_key="views",
        display_name="Video Views",
        category="video",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("youtube", "pinterest", "instagram", "facebook"),
        description="Video views across connected video channels.",
    ),
    MetricSpec(
        metric_key="watch_time_minutes",
        display_name="Watch Time (Minutes)",
        category="video",
        unit="minutes",
        aggregation_type="SUM",
        supported_providers=("youtube", "pinterest"),
        description="Estimated total minutes watched.",
    ),
    MetricSpec(
        metric_key="saves",
        display_name="Saves",
        category="engagement",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("pinterest", "instagram", "x"),
        description="Content saves/bookmarks.",
    ),
    MetricSpec(
        metric_key="messages_sent",
        display_name="Messages Sent",
        category="messaging",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("whatsapp",),
        description="WhatsApp Business outbound messages sent.",
    ),
    MetricSpec(
        metric_key="messages_delivered",
        display_name="Messages Delivered",
        category="messaging",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("whatsapp",),
        description="WhatsApp Business messages delivered.",
    ),
    MetricSpec(
        metric_key="messages_read",
        display_name="Messages Read",
        category="messaging",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("whatsapp",),
        description="WhatsApp Business messages read by recipients.",
    ),
    MetricSpec(
        metric_key="messages_failed",
        display_name="Messages Failed",
        category="messaging",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("whatsapp",),
        description="WhatsApp Business messages failed to deliver.",
    ),
    MetricSpec(
        metric_key="conversions",
        display_name="Conversions",
        category="conversion",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("google_ads", "google_analytics"),
        description="Tracked conversions reported by Google Ads and Google Analytics 4.",
    ),
    MetricSpec(
        metric_key="conversion_rate",
        display_name="Conversion Rate",
        category="conversion",
        unit="percent",
        aggregation_type="RATIO",
        supported_providers=("google_ads", "google_analytics"),
        description="Conversions divided by clicks or sessions.",
    ),
    MetricSpec(
        metric_key="leads",
        display_name="Leads Generated",
        category="conversion",
        unit="count",
        aggregation_type="SUM",
        supported_providers=("google_ads", "google_analytics", "gbp"),
        description="Attributed leads from campaigns and tracked conversion events.",
    ),
    MetricSpec(
        metric_key="spend",
        display_name="Marketing & Ad Spend",
        category="advertising",
        unit="currency",
        aggregation_type="SUM",
        supported_providers=("google_ads", "whatsapp"),
        is_financial=True,
        is_advertising=True,
        description="Verified advertising and messaging spend in account currency.",
    ),
    MetricSpec(
        metric_key="cpc",
        display_name="Cost Per Click (CPC)",
        category="advertising",
        unit="currency",
        aggregation_type="RATIO",
        supported_providers=("google_ads",),
        is_financial=True,
        is_advertising=True,
        description="Average spend per click across paid campaigns.",
    ),
    MetricSpec(
        metric_key="cpl",
        display_name="Cost Per Lead (CPL)",
        category="advertising",
        unit="currency",
        aggregation_type="RATIO",
        supported_providers=("google_ads",),
        is_financial=True,
        is_advertising=True,
        description="Verified spend divided by tracked leads.",
    ),
    MetricSpec(
        metric_key="cpa",
        display_name="Cost Per Acquisition (CPA)",
        category="advertising",
        unit="currency",
        aggregation_type="RATIO",
        supported_providers=("google_ads",),
        is_financial=True,
        is_advertising=True,
        description="Verified spend divided by tracked conversions.",
    ),
    MetricSpec(
        metric_key="conversion_value",
        display_name="Conversion Value / Revenue",
        category="advertising",
        unit="currency",
        aggregation_type="SUM",
        supported_providers=("google_ads", "google_analytics"),
        is_financial=True,
        is_advertising=True,
        description="Reported conversion or e-commerce value when configured.",
    ),
    MetricSpec(
        metric_key="roas",
        display_name="Return on Ad Spend (ROAS)",
        category="advertising",
        unit="ratio",
        aggregation_type="RATIO",
        supported_providers=("google_ads",),
        is_financial=True,
        is_advertising=True,
        description="Conversion value divided by ad spend (only when conversion value exists).",
    ),
)

METRIC_SPEC_BY_KEY: dict[str, MetricSpec] = {spec.metric_key: spec for spec in METRIC_SPECS}


PLATFORM_CAPABILITY_MATRIX: dict[str, dict[str, Any]] = {
    "gbp": {
        "display_name": "Google Business Profile",
        "supported_metrics": [
            "impressions",
            "profile_views",
            "website_clicks",
            "calls",
            "direction_requests",
            "engagement",
            "reviews_count",
            "average_review_rating",
        ],
        "dimensions": ["location", "search_keywords", "surface_type"],
        "api_notes": "Business Profile Performance API v1 + My Business Reviews v4.",
        "unsupported_notes": "Follower count and paid ad spend are not exposed by GBP APIs.",
    },
    "facebook": {
        "display_name": "Facebook Pages",
        "supported_metrics": [
            "reach",
            "impressions",
            "engagement",
            "engagement_rate",
            "followers",
            "followers_gained",
            "profile_views",
            "views",
        ],
        "dimensions": ["page", "post", "content_type"],
        "api_notes": "Meta Graph API Page Insights (read_insights + pages_read_engagement).",
        "unsupported_notes": "Personal profile insights are unsupported by Meta API.",
    },
    "instagram": {
        "display_name": "Instagram Professional",
        "supported_metrics": [
            "reach",
            "impressions",
            "engagement",
            "engagement_rate",
            "followers",
            "followers_gained",
            "profile_views",
            "views",
            "saves",
        ],
        "dimensions": ["ig_account", "media_product_type", "media"],
        "api_notes": "Instagram Graph API Insights (Reels plays, saves, reach, profile_views).",
        "unsupported_notes": "Personal IG accounts cannot query Graph Insights.",
    },
    "linkedin": {
        "display_name": "LinkedIn",
        "supported_metrics": [
            "impressions",
            "clicks",
            "engagement",
            "engagement_rate",
            "followers",
            "followers_gained",
            "profile_views",
        ],
        "dimensions": ["organization_page", "post", "audience_breakdown"],
        "api_notes": "Organizational Entity Follower & Share Statistics (rw_organization_admin).",
        "unsupported_notes": "Personal LinkedIn profile analytics are restricted by LinkedIn API.",
    },
    "x": {
        "display_name": "X (Twitter)",
        "supported_metrics": [
            "impressions",
            "engagement",
            "engagement_rate",
            "followers",
            "clicks",
            "website_clicks",
            "profile_views",
        ],
        "dimensions": ["account", "post"],
        "api_notes": "X API v2 public + 30-day non_public_metrics via customer BYOK credentials.",
        "unsupported_notes": "Non-public metrics expire after 30 days and require BYOK API tier.",
    },
    "youtube": {
        "display_name": "YouTube",
        "supported_metrics": [
            "views",
            "watch_time_minutes",
            "followers",
            "followers_gained",
            "engagement",
        ],
        "dimensions": ["channel", "video", "traffic_source"],
        "api_notes": "YouTube Analytics API v2 (~48h reporting latency on recent metrics).",
        "unsupported_notes": "Monetary AdSense revenue requires separate AdSense permissions.",
    },
    "pinterest": {
        "display_name": "Pinterest",
        "supported_metrics": [
            "impressions",
            "saves",
            "clicks",
            "outbound_clicks",
            "engagement",
            "engagement_rate",
            "views",
            "watch_time_minutes",
        ],
        "dimensions": ["account", "board", "pin"],
        "api_notes": "Pinterest API v5 User Account & Pin Analytics.",
        "unsupported_notes": "Audience age/gender demographics require qualifying account volume.",
    },
    "whatsapp": {
        "display_name": "WhatsApp Business",
        "supported_metrics": [
            "messages_sent",
            "messages_delivered",
            "messages_read",
            "messages_failed",
            "spend",
        ],
        "dimensions": ["phone_number", "template_category", "country_code"],
        "api_notes": "Meta Cloud API Conversation & Template Analytics.",
        "unsupported_notes": "Social impressions/followers do not apply to WhatsApp messaging.",
    },
    "google_ads": {
        "display_name": "Google Ads",
        "supported_metrics": [
            "spend",
            "impressions",
            "clicks",
            "ctr",
            "cpc",
            "conversions",
            "conversion_rate",
            "cpa",
            "cpl",
            "conversion_value",
            "roas",
        ],
        "dimensions": ["customer_account", "campaign", "ad_group"],
        "api_notes": "Google Ads API v17 GAQL reporting (ROAS populated when conversion value exists).",
        "unsupported_notes": "Organic social follower metrics do not apply to Google Ads.",
    },
    "google_analytics": {
        "display_name": "Google Analytics 4",
        "supported_metrics": [
            "sessions",
            "users",
            "new_users",
            "profile_views",
            "conversions",
            "conversion_rate",
            "conversion_value",
        ],
        "dimensions": ["property", "source_medium", "landing_page", "campaign_utm"],
        "api_notes": "GA4 Data API v1 runReport (e-commerce revenue shown only when configured).",
        "unsupported_notes": "Paid spend belongs to linked Google Ads accounts, not native GA4 hits.",
    },
}


SYSTEM_REPORT_TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "template_key": "monthly_marketing_performance",
        "name": "Monthly Marketing Performance",
        "category": "executive",
        "description": "Executive cross-channel overview covering impressions, engagement, web traffic, conversions, and ad efficiency.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": list(SUPPORTED_PLATFORMS),
            "metrics": [
                "impressions",
                "reach",
                "engagement",
                "sessions",
                "conversions",
                "spend",
                "roas",
            ],
            "dimensions": ["date", "platform"],
            "sections": [
                {
                    "id": "kpi_summary",
                    "title": "Executive KPI Summary",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "trend_chart",
                    "title": "30-Day Performance Trend",
                    "visualization": "line_chart",
                    "order": 2,
                },
                {
                    "id": "platform_mix",
                    "title": "Channel Breakdown",
                    "visualization": "bar_chart",
                    "order": 3,
                },
                {
                    "id": "data_freshness",
                    "title": "Sync & Availability Audit",
                    "visualization": "table",
                    "order": 4,
                },
            ],
        },
    },
    {
        "template_key": "weekly_social_media_performance",
        "name": "Weekly Social Media Performance",
        "category": "social",
        "description": "7-day social reach, follower momentum, and top creative outputs across Meta, LinkedIn, X, YouTube, and Pinterest.",
        "default_config": {
            "date_preset": "last_7d",
            "compare_previous_period": True,
            "platforms": ["facebook", "instagram", "linkedin", "x", "youtube", "pinterest"],
            "metrics": [
                "impressions",
                "reach",
                "engagement",
                "engagement_rate",
                "followers_gained",
                "views",
            ],
            "dimensions": ["date", "platform", "content_type"],
            "sections": [
                {
                    "id": "social_kpis",
                    "title": "Social KPI Cards",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "social_trend",
                    "title": "7-Day Engagement Trend",
                    "visualization": "area_chart",
                    "order": 2,
                },
                {
                    "id": "top_posts",
                    "title": "Top Performing Content",
                    "visualization": "table",
                    "order": 3,
                },
            ],
        },
    },
    {
        "template_key": "gbp_local_performance",
        "name": "Google Business Profile Performance",
        "category": "local_seo",
        "description": "Local search visibility, calls, website clicks, direction requests, review trends, and location comparisons.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["gbp"],
            "metrics": [
                "impressions",
                "website_clicks",
                "calls",
                "direction_requests",
                "reviews_count",
                "average_review_rating",
            ],
            "dimensions": ["date", "location", "search_keywords"],
            "sections": [
                {
                    "id": "gbp_kpis",
                    "title": "Local Interaction Metrics",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "gbp_locations",
                    "title": "Location Comparison",
                    "visualization": "bar_chart",
                    "order": 2,
                },
                {
                    "id": "gbp_keywords",
                    "title": "Search Queries & Reviews",
                    "visualization": "table",
                    "order": 3,
                },
            ],
        },
    },
    {
        "template_key": "advertising_performance",
        "name": "Advertising Performance",
        "category": "advertising",
        "description": "Paid acquisition spend, CPC, CTR, conversions, CPA, and conversion value / ROAS where conversion value is tracked.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["google_ads"],
            "metrics": [
                "spend",
                "impressions",
                "clicks",
                "cpc",
                "conversions",
                "cpa",
                "conversion_value",
                "roas",
            ],
            "dimensions": ["date", "campaign"],
            "sections": [
                {
                    "id": "ads_kpis",
                    "title": "Paid Media Efficiency",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "ads_trend",
                    "title": "Spend vs Conversions Trend",
                    "visualization": "line_chart",
                    "order": 2,
                },
                {
                    "id": "ads_campaigns",
                    "title": "Google Ads Campaign Table",
                    "visualization": "table",
                    "order": 3,
                },
            ],
        },
    },
    {
        "template_key": "campaign_performance",
        "name": "Campaign Performance",
        "category": "campaigns",
        "description": "Planned vs actual campaign spend, channel outcomes, UTM attribution, and ROI comparison.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["google_ads", "google_analytics", "facebook", "instagram", "linkedin"],
            "metrics": [
                "spend",
                "impressions",
                "clicks",
                "leads",
                "conversions",
                "conversion_value",
                "roas",
            ],
            "dimensions": ["campaign", "utm_source"],
            "sections": [
                {
                    "id": "campaign_kpis",
                    "title": "Campaign Outcomes",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "campaign_bars",
                    "title": "Budget vs Actual Spend",
                    "visualization": "bar_chart",
                    "order": 2,
                },
                {
                    "id": "campaign_table",
                    "title": "Campaign & UTM Attribution",
                    "visualization": "table",
                    "order": 3,
                },
            ],
        },
    },
    {
        "template_key": "content_performance",
        "name": "Content Performance",
        "category": "content",
        "description": "Top/lowest performing posts, engagement by format and publishing hour, and reuse candidates.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": False,
            "platforms": ["facebook", "instagram", "linkedin", "x", "youtube", "pinterest", "gbp"],
            "metrics": ["impressions", "engagement", "engagement_rate", "clicks", "views"],
            "dimensions": ["content_type", "platform", "publish_hour"],
            "sections": [
                {
                    "id": "content_format",
                    "title": "Engagement by Format",
                    "visualization": "bar_chart",
                    "order": 1,
                },
                {
                    "id": "top_content",
                    "title": "Top & Reuse Candidates",
                    "visualization": "table",
                    "order": 2,
                },
                {
                    "id": "lowest_content",
                    "title": "Lowest Performing Posts",
                    "visualization": "table",
                    "order": 3,
                },
            ],
        },
    },
    {
        "template_key": "agency_client_reporting",
        "name": "Agency Client Reporting",
        "category": "agency",
        "description": "Delegated client portfolio comparison strictly scoped to authorized agency relationships.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": [
                "gbp",
                "facebook",
                "instagram",
                "linkedin",
                "google_ads",
                "google_analytics",
            ],
            "metrics": ["impressions", "engagement", "leads", "conversions", "spend", "roas"],
            "dimensions": ["business_id", "platform"],
            "sections": [
                {
                    "id": "agency_kpis",
                    "title": "Portfolio Totals",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "client_comparison",
                    "title": "Authorized Client Comparison",
                    "visualization": "table",
                    "order": 2,
                },
            ],
        },
    },
    {
        "template_key": "multi_location_reporting",
        "name": "Multi-Location Business Reporting",
        "category": "locations",
        "description": "Branch-level comparison of impressions, calls, website clicks, directions, and reviews across locations.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["gbp", "facebook", "instagram"],
            "metrics": [
                "impressions",
                "website_clicks",
                "calls",
                "direction_requests",
                "reviews_count",
                "average_review_rating",
            ],
            "dimensions": ["location_id", "business_id"],
            "sections": [
                {
                    "id": "loc_kpis",
                    "title": "Multi-Location Rollup",
                    "visualization": "metric_cards",
                    "order": 1,
                },
                {
                    "id": "loc_comparison",
                    "title": "Branch Comparison",
                    "visualization": "bar_chart",
                    "order": 2,
                },
                {
                    "id": "loc_table",
                    "title": "Location Scorecards",
                    "visualization": "table",
                    "order": 3,
                },
            ],
        },
    },
    {
        "template_key": "website_seo_audit",
        "name": "Website SEO Audit",
        "category": "seo",
        "description": "Comprehensive technical, on-page, structured data, and accessibility audit report.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["google_analytics", "gbp"],
            "metrics": ["impressions", "clicks", "website_clicks"],
            "dimensions": ["website_id", "category"],
            "sections": [
                {
                    "id": "audit_summary",
                    "title": "Website Audit Summary",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "technical_seo",
        "name": "Technical SEO",
        "category": "seo",
        "description": "HTTPS, crawlability, robots.txt, XML sitemap, canonicals, and response latency checks.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["google_analytics"],
            "metrics": ["impressions", "clicks"],
            "dimensions": ["website_id"],
            "sections": [
                {
                    "id": "tech_seo",
                    "title": "Technical SEO Findings",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "on_page_seo",
        "name": "On-Page SEO",
        "category": "seo",
        "description": "Titles, meta descriptions, headings, alt text, Open Graph, and URL structure.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": False,
            "platforms": ["google_analytics"],
            "metrics": ["impressions", "clicks"],
            "dimensions": ["page"],
            "sections": [
                {
                    "id": "onpage_seo",
                    "title": "On-Page SEO Scorecards",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "local_seo",
        "name": "Local SEO",
        "category": "seo",
        "description": "Branch NAP consistency, Google Business Profile verification, reviews, and local metrics.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["gbp"],
            "metrics": [
                "impressions",
                "website_clicks",
                "calls",
                "direction_requests",
                "reviews_count",
            ],
            "dimensions": ["location_id"],
            "sections": [
                {
                    "id": "local_seo",
                    "title": "Local SEO & NAP Consistency",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "keyword_performance",
        "name": "Keyword Performance",
        "category": "seo",
        "description": "Measured Search Console, GBP, and Ads keyword clicks, impressions, CTR, and position.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["gbp", "google_ads"],
            "metrics": ["impressions", "clicks"],
            "dimensions": ["keyword"],
            "sections": [
                {
                    "id": "kw_perf",
                    "title": "Keyword Performance",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "competitor_comparison",
        "name": "Competitor Comparison",
        "category": "seo",
        "description": "Publicly accessible competitor metadata, content topics, and response benchmarks.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": False,
            "platforms": [],
            "metrics": [],
            "dimensions": ["competitor_domain"],
            "sections": [
                {
                    "id": "comp_cmp",
                    "title": "Competitor Public Benchmarks",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "backlink_summary",
        "name": "Backlink Summary",
        "category": "seo",
        "description": "Referring domains and backlinks supplied by an authorized backlink provider.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": False,
            "platforms": [],
            "metrics": [],
            "dimensions": ["referring_domain"],
            "sections": [
                {
                    "id": "backlinks",
                    "title": "Backlink Observations",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "social_media_optimization",
        "name": "Social Media Optimization (SMO)",
        "category": "seo",
        "description": "Profile completeness, bio/hashtag/media recommendations, and publishing cadence across social channels.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["facebook", "instagram", "linkedin", "x", "youtube", "pinterest"],
            "metrics": ["impressions", "engagement", "engagement_rate", "followers"],
            "dimensions": ["platform"],
            "sections": [
                {"id": "smo", "title": "SMO Channel Health", "visualization": "table", "order": 1}
            ],
        },
    },
    {
        "template_key": "monthly_seo_performance",
        "name": "Monthly SEO Performance",
        "category": "seo",
        "description": "Executive monthly SEO & SMO performance, organic sessions, search clicks, and resolved issues.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["gbp", "google_analytics"],
            "metrics": ["impressions", "clicks", "profile_views"],
            "dimensions": ["website_id", "platform"],
            "sections": [
                {
                    "id": "monthly_seo",
                    "title": "Monthly SEO Executive Summary",
                    "visualization": "metric_cards",
                    "order": 1,
                }
            ],
        },
    },
    {
        "template_key": "multi_location_seo_performance",
        "name": "Multi-Location SEO Performance",
        "category": "seo",
        "description": "Branch-by-branch local search visibility, profile completeness, and storefront actions.",
        "default_config": {
            "date_preset": "last_30d",
            "compare_previous_period": True,
            "platforms": ["gbp", "google_analytics"],
            "metrics": ["impressions", "website_clicks", "calls", "direction_requests"],
            "dimensions": ["location_id", "business_id"],
            "sections": [
                {
                    "id": "multi_loc_seo",
                    "title": "Multi-Location SEO Scorecard",
                    "visualization": "table",
                    "order": 1,
                }
            ],
        },
    },
)


async def ensure_catalog_seeded(db: AsyncSession) -> None:
    """Idempotently and concurrency-safely seed metric definitions and system BI templates."""
    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"
    now = datetime.now(timezone.utc)

    if dialect_name == "postgresql":
        metric_rows = [
            {
                "id": uuid.uuid4(),
                "metric_key": spec.metric_key,
                "display_name": spec.display_name,
                "category": spec.category,
                "unit": spec.unit,
                "aggregation_type": spec.aggregation_type,
                "supported_providers_json": list(spec.supported_providers),
                "is_financial": spec.is_financial,
                "is_advertising": spec.is_advertising,
                "description": spec.description,
                "created_at": now,
                "updated_at": now,
            }
            for spec in METRIC_SPECS
        ]
        m_stmt = pg_insert(AnalyticsMetricDefinition).values(metric_rows)
        await db.execute(m_stmt.on_conflict_do_nothing(constraint="uq_analytics_metric_def_key"))

        template_rows = [
            {
                "id": uuid.uuid4(),
                "template_key": tmpl["template_key"],
                "name": tmpl["name"],
                "category": tmpl["category"],
                "description": tmpl["description"],
                "default_config_json": dict(tmpl["default_config"]),
                "is_system": True,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
            for tmpl in SYSTEM_REPORT_TEMPLATES
        ]
        t_stmt = pg_insert(BiReportTemplate).values(template_rows)
        await db.execute(t_stmt.on_conflict_do_nothing(constraint="uq_bi_report_template_key"))
        await db.flush()
        return

    existing_metrics = {
        row[0]: row[1]
        for row in (
            await db.execute(
                select(AnalyticsMetricDefinition.metric_key, AnalyticsMetricDefinition)
            )
        ).all()
    }
    for spec in METRIC_SPECS:
        obj = existing_metrics.get(spec.metric_key)
        if obj is None:
            db.add(
                AnalyticsMetricDefinition(
                    metric_key=spec.metric_key,
                    display_name=spec.display_name,
                    category=spec.category,
                    unit=spec.unit,
                    aggregation_type=spec.aggregation_type,
                    supported_providers_json=list(spec.supported_providers),
                    is_financial=spec.is_financial,
                    is_advertising=spec.is_advertising,
                    description=spec.description,
                )
            )
        else:
            obj.display_name = spec.display_name
            obj.category = spec.category
            obj.unit = spec.unit
            obj.aggregation_type = spec.aggregation_type
            obj.supported_providers_json = list(spec.supported_providers)
            obj.is_financial = spec.is_financial
            obj.is_advertising = spec.is_advertising
            obj.description = spec.description

    existing_templates = {
        row[0]: row[1]
        for row in (await db.execute(select(BiReportTemplate.template_key, BiReportTemplate))).all()
    }
    for tmpl in SYSTEM_REPORT_TEMPLATES:
        obj = existing_templates.get(tmpl["template_key"])
        if obj is None:
            db.add(
                BiReportTemplate(
                    template_key=tmpl["template_key"],
                    name=tmpl["name"],
                    category=tmpl["category"],
                    description=tmpl["description"],
                    default_config_json=dict(tmpl["default_config"]),
                    is_system=True,
                    is_active=True,
                )
            )
        else:
            obj.name = tmpl["name"]
            obj.category = tmpl["category"]
            obj.description = tmpl["description"]
            obj.default_config_json = dict(tmpl["default_config"])

    await db.flush()
