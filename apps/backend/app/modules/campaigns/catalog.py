"""
Authoritative Campaign Objectives & Connected Channel Capability Registry.
Honest platform capability enforcement: never promises unsupported operations
(e.g., YouTube/LinkedIn direct advertising spend APIs when only organic APIs are integrated,
or WhatsApp marketing without approved templates).
"""

from __future__ import annotations

from app.modules.campaigns.models import CampaignObjective
from app.modules.campaigns.schemas import (
    CampaignObjectiveDescriptorDTO,
    ChannelCapabilityDescriptorDTO,
)

OBJECTIVE_CATALOG: list[CampaignObjectiveDescriptorDTO] = [
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.BRAND_AWARENESS.value,
        label="Brand Awareness",
        description="Maximize brand recall across organic social channels, video, and local presence.",
        recommended_channels=["meta_facebook", "meta_instagram", "youtube", "linkedin"],
        primary_kpi="impressions",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.REACH.value,
        label="Reach",
        description="Expand unique audience reach across connected social and community channels.",
        recommended_channels=["meta_facebook", "meta_instagram", "x", "pinterest"],
        primary_kpi="reach",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.TRAFFIC.value,
        label="Website Traffic",
        description="Drive qualified UTM-tracked visits across search, social links, and pins.",
        recommended_channels=["google_ads", "linkedin", "x", "pinterest", "meta_facebook"],
        primary_kpi="clicks",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.ENGAGEMENT.value,
        label="Community Engagement",
        description="Increase reactions, comments, shares, and replies managed via Unified Inbox.",
        recommended_channels=["meta_instagram", "meta_facebook", "linkedin", "x", "youtube"],
        primary_kpi="engagements",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.LEAD_GENERATION.value,
        label="Lead Generation",
        description="Capture inbound enquiries via Google Ads, WhatsApp CTA, and social posts.",
        recommended_channels=["google_ads", "whatsapp_business", "linkedin", "meta_facebook"],
        primary_kpi="leads",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.CONVERSIONS.value,
        label="Conversions & Revenue",
        description="Optimize landing page conversions tracked via GA4 attribution and Google Ads.",
        recommended_channels=["google_ads", "google_analytics", "meta_facebook"],
        primary_kpi="conversions",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.APP_PROMOTION.value,
        label="App Promotion",
        description="Promote mobile downloads and app re-engagement with UTM campaign attribution.",
        recommended_channels=["google_ads", "meta_instagram", "youtube"],
        primary_kpi="conversions",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.VIDEO_VIEWS.value,
        label="Video Views",
        description="Distribute AI-enhanced or studio video assets across YouTube, Reels, and X.",
        recommended_channels=["youtube", "meta_instagram", "meta_facebook", "x"],
        primary_kpi="video_views",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.LOCAL_STORE_VISITS.value,
        label="Local Store Visits",
        description="Promote branch offers, Google Business Profile updates, and local WhatsApp alerts.",
        recommended_channels=["google_business_profile", "google_ads", "whatsapp_business"],
        primary_kpi="clicks",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.PRODUCT_LAUNCH.value,
        label="Product Launch",
        description="Coordinated multi-wave teaser, launch-day publishing, and follow-up sequence.",
        recommended_channels=["meta_instagram", "linkedin", "x", "youtube", "pinterest"],
        primary_kpi="reach",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.EVENT_PROMOTION.value,
        label="Event Promotion",
        description="Drive event registrations and reminders with countdown publishing & templates.",
        recommended_channels=["linkedin", "meta_facebook", "whatsapp_business", "x"],
        primary_kpi="leads",
    ),
    CampaignObjectiveDescriptorDTO(
        code=CampaignObjective.CUSTOMER_RETENTION.value,
        label="Customer Retention",
        description="Re-engage existing opted-in customers via WhatsApp templates and loyalty content.",
        recommended_channels=["whatsapp_business", "google_business_profile", "meta_instagram"],
        primary_kpi="engagements",
    ),
]

CHANNEL_CAPABILITY_REGISTRY: dict[str, ChannelCapabilityDescriptorDTO] = {
    "google_business_profile": ChannelCapabilityDescriptorDTO(
        provider_key="google_business_profile",
        label="Google Business Profile",
        supported_modes=["LOCAL_POST", "ORGANIC_POST"],
        capability_status="SUPPORTED",
        notes="Supports Local Posts and branch updates; review deletion is unsupported by GBP API.",
    ),
    "meta_facebook": ChannelCapabilityDescriptorDTO(
        provider_key="meta_facebook",
        label="Facebook Pages (Meta)",
        supported_modes=["ORGANIC_POST", "SCHEDULED_POST"],
        capability_status="SUPPORTED",
        notes="Pages publishing supported; personal profile posting is not supported by Meta API.",
    ),
    "meta_instagram": ChannelCapabilityDescriptorDTO(
        provider_key="meta_instagram",
        label="Instagram Professional",
        supported_modes=["ORGANIC_POST", "CAROUSEL", "REELS"],
        capability_status="SUPPORTED",
        notes="Respects 50 posts/24h Meta ceiling and container status polling.",
    ),
    "linkedin": ChannelCapabilityDescriptorDTO(
        provider_key="linkedin",
        label="LinkedIn",
        supported_modes=["ORGANIC_POST", "ARTICLE_SHARE"],
        capability_status="SUPPORTED",
        notes="Organization and Member organic sharing supported; paid ad spend requires Ads tier.",
    ),
    "x": ChannelCapabilityDescriptorDTO(
        provider_key="x",
        label="X (Twitter)",
        supported_modes=["ORGANIC_POST", "THREAD"],
        capability_status="SUPPORTED",
        notes="Uses BYOK tier rules; search/engagement streams subject to X API tier limits.",
    ),
    "youtube": ChannelCapabilityDescriptorDTO(
        provider_key="youtube",
        label="YouTube",
        supported_modes=["VIDEO_UPLOAD", "PLAYLIST_FEATURE"],
        capability_status="SUPPORTED",
        notes="Resumable video upload & playlist orchestration supported.",
    ),
    "pinterest": ChannelCapabilityDescriptorDTO(
        provider_key="pinterest",
        label="Pinterest",
        supported_modes=["PIN_PUBLISH", "BOARD_PIN"],
        capability_status="SUPPORTED",
        notes="Supports board & pin creation; DM inbox messaging is unsupported by Pinterest API.",
    ),
    "whatsapp_business": ChannelCapabilityDescriptorDTO(
        provider_key="whatsapp_business",
        label="WhatsApp Business Cloud",
        supported_modes=["WHATSAPP_TEMPLATE", "OPTED_IN_BROADCAST"],
        capability_status="SUPPORTED",
        notes="Marketing broadcasts require pre-approved Meta templates and verified opt-in consent.",
    ),
    "google_ads": ChannelCapabilityDescriptorDTO(
        provider_key="google_ads",
        label="Google Ads",
        supported_modes=["PAID_SEARCH", "PAID_DISPLAY", "PERFORMANCE_MAX"],
        capability_status="SUPPORTED",
        notes="Reuses GoogleAdsCampaign ledger; sandbox mode simulates telemetry with zero live spend.",
    ),
    "google_analytics": ChannelCapabilityDescriptorDTO(
        provider_key="google_analytics",
        label="Google Analytics 4 (GA4)",
        supported_modes=["GA4_ATTRIBUTION"],
        capability_status="SUPPORTED",
        notes="Read-only conversion & UTM attribution sync from configured GA4 properties.",
    ),
}
