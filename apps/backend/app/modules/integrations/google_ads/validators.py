"""
Strict Domain Validators & Policy Guardrails for Google Ads API v26.
Enforces customer ID formatting, exact micros conversions, campaign/bidding/ad-group/keyword
compatibility matrices, mandatory EU political ad declarations, RSA/RDA limits, SSRF Final URLs,
GAQL metric/segment validation, single-currency protection, and spend-affecting confirmations.
"""

from __future__ import annotations

import os
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.ssrf import validate_external_url, validate_external_url_sync


def _should_resolve_dns() -> bool:
    """Skip live DNS lookups in sandbox/testing while retaining host/IP/scheme SSRF guards."""
    settings = get_settings()
    return not (
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )


GOOGLE_ADS_SCOPE_ADWORDS = "https://www.googleapis.com/auth/adwords"
GOOGLE_ADS_DEFAULT_SCOPES: list[str] = [GOOGLE_ADS_SCOPE_ADWORDS, "openid", "email"]

MICROS_PER_UNIT = Decimal("1000000")
CUSTOMER_ID_DIGITS_RE = re.compile(r"^\d{10}$")

# Campaign channel -> supported AdGroup types (None when AssetGroup is required like Performance Max)
CAMPAIGN_AD_GROUP_COMPATIBILITY: dict[str, set[str]] = {
    "SEARCH": {"SEARCH_STANDARD", "SEARCH_DYNAMIC_ADS"},
    "DISPLAY": {"DISPLAY_STANDARD"},
    "SHOPPING": {"SHOPPING_PRODUCT_ADS"},
    "VIDEO": {"VIDEO_STANDARD", "VIDEO_RESPONSIVE", "VIDEO_BUMPER"},
    "DEMAND_GEN": {"DEMAND_GEN"},
    "PERFORMANCE_MAX": set(),  # Uses AssetGroups, never traditional keyword AdGroups
}

# Campaign channel -> allowed bidding strategies
CAMPAIGN_BIDDING_COMPATIBILITY: dict[str, set[str]] = {
    "SEARCH": {
        "MANUAL_CPC",
        "MAXIMIZE_CLICKS",
        "MAXIMIZE_CONVERSIONS",
        "MAXIMIZE_CONVERSION_VALUE",
        "TARGET_CPA",
        "TARGET_ROAS",
    },
    "DISPLAY": {
        "MANUAL_CPC",
        "MANUAL_CPM",
        "MAXIMIZE_CLICKS",
        "MAXIMIZE_CONVERSIONS",
        "TARGET_CPA",
    },
    "SHOPPING": {
        "MANUAL_CPC",
        "MAXIMIZE_CLICKS",
        "MAXIMIZE_CONVERSION_VALUE",
        "TARGET_ROAS",
    },
    "VIDEO": {
        "MANUAL_CPM",
        "MAXIMIZE_CONVERSIONS",
        "TARGET_CPA",
    },
    "PERFORMANCE_MAX": {
        "MAXIMIZE_CONVERSIONS",
        "MAXIMIZE_CONVERSION_VALUE",
        "TARGET_CPA",
        "TARGET_ROAS",
    },
    "DEMAND_GEN": {
        "MAXIMIZE_CLICKS",
        "MAXIMIZE_CONVERSIONS",
        "MAXIMIZE_CONVERSION_VALUE",
        "TARGET_CPA",
        "TARGET_ROAS",
    },
}

# Campaign channel -> supported Ad formats
CAMPAIGN_AD_TYPE_COMPATIBILITY: dict[str, set[str]] = {
    "SEARCH": {"RESPONSIVE_SEARCH_AD"},
    "DISPLAY": {"RESPONSIVE_DISPLAY_AD"},
    "VIDEO": {"VIDEO_RESPONSIVE_AD"},
    "DEMAND_GEN": {"DEMAND_GEN_MULTI_ASSET_AD", "VIDEO_RESPONSIVE_AD", "RESPONSIVE_DISPLAY_AD"},
    "SHOPPING": set(),  # Product ads driven automatically by Merchant Center feed
    "PERFORMANCE_MAX": set(),  # Driven via AssetGroupAsset
}

POSITIVE_KEYWORD_CHANNELS = frozenset({"SEARCH"})
NEGATIVE_KEYWORD_CHANNELS = frozenset({"SEARCH", "DISPLAY", "SHOPPING", "VIDEO"})

VALID_REPORT_METRICS = frozenset(
    {
        "impressions",
        "clicks",
        "cost_micros",
        "average_cpc",
        "ctr",
        "conversions",
        "conversions_value",
        "conversions_from_interactions_rate",
        "cost_per_conversion",
        "roas",
    }
)
VALID_REPORT_SEGMENTS = frozenset({"NONE", "DATE", "DEVICE"})
VALID_MATCH_TYPES = frozenset({"EXACT", "PHRASE", "BROAD"})
VALID_DEVICES = frozenset({"MOBILE", "DESKTOP", "TABLET", "CONNECTED_TV"})

UNSUPPORTED_GOOGLE_ADS_OPERATIONS: dict[str, str] = {
    "ads.bypass_policy_review": (
        "Google Ads API never permits bypassing automated or manual ad policy review. "
        "Newly created ads remain in PENDING_REVIEW until reviewed by Google."
    ),
    "ads.pmax_traditional_ad_groups": (
        "Performance Max campaigns do not support traditional keyword AdGroups. "
        "Configure AssetGroups and Search Themes instead."
    ),
    "ads.webhooks.realtime_events": (
        "Google Ads API does not emit real-time HTTP push webhooks for campaign spend or ad status. "
        "SocionAI synchronizes updates via hourly GAQL polling."
    ),
    "ads.auto_install_tracking_tag": (
        "SocionAI discovers Google Ads conversion actions read-only and cannot modify your website's "
        "gtag.js, GTM, or Enhanced Conversions code automatically."
    ),
    "ads.guaranteed_spend_enforcement": (
        "Google Ads CampaignBudget values represent configuration caps and cannot guarantee "
        "zero overdelivery against Google billing systems."
    ),
}


def get_optional_developer_token_from_env() -> str | None:
    """
    Loads legacy GOOGLE_ADS_DEVELOPER_TOKEN from env if configured.
    Note: Developer tokens were sunset Sep 9, 2026 in favor of Google Cloud Project access tiers.
    """
    raw = os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN", "").strip()
    return raw or None


def mask_google_ads_secrets(text: str, extra_secret: str | None = None) -> str:
    """Redacts legacy developer tokens and Bearer tokens from error strings and logs."""
    cleaned = text or ""
    for candidate in (extra_secret, get_optional_developer_token_from_env()):
        if candidate and len(candidate) >= 4:
            cleaned = cleaned.replace(candidate, "***GADS_DEV_TOKEN_REDACTED***")
    cleaned = re.sub(
        r"Bearer\s+[A-Za-z0-9._\-]{8,}", "Bearer ***TOKEN_REDACTED***", cleaned, flags=re.IGNORECASE
    )
    return cleaned


def normalize_customer_id(raw_id: str) -> str:
    """Normalizes 123-456-7890 -> 1234567890 and validates 10-digit customer ID."""
    digits = re.sub(r"[-\s]", "", (raw_id or "").strip())
    if not CUSTOMER_ID_DIGITS_RE.match(digits):
        raise ValidationException(
            "Google Ads customer_id must be a 10-digit numeric ID (e.g. '123-456-7890' or '1234567890')."
        )
    return digits


def to_micros(amount: Decimal | float | int | str) -> int:
    """Converts currency units (e.g., 25.50 USD) cleanly into exact integer micros."""
    dec = Decimal(str(amount))
    if dec < Decimal("0"):
        raise ValidationException("Monetary amount cannot be negative.")
    return int((dec * MICROS_PER_UNIT).to_integral_value(rounding=ROUND_HALF_UP))


def micros_to_decimal_str(micros: int | None) -> str:
    """Formats exact integer micros back to fixed 2-decimal currency display string."""
    if micros is None:
        return "0.00"
    dec = (Decimal(int(micros)) / MICROS_PER_UNIT).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return str(dec)


def raise_unsupported_google_ads_operation(operation: str) -> None:
    """Rejects known unsupported Google Ads API behaviors explicitly with HTTP 422."""
    reason = UNSUPPORTED_GOOGLE_ADS_OPERATIONS.get(
        operation,
        f"Operation '{operation}' is not supported by the official Google Ads API v26 specification.",
    )
    raise BasePlatformException(
        message=reason,
        code="UNSUPPORTED_PROVIDER_OPERATION",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        details={"operation": operation},
    )


def validate_campaign_configuration(
    *,
    channel_type: str,
    bidding_strategy_type: str,
    contains_eu_political_advertising: str,
    target_cpa_micros: int | None = None,
    target_roas: float | None = None,
    network_settings: dict[str, Any] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> None:
    """Validates Google Ads API v26 campaign type, bidding compatibility & EU political declaration."""
    ch = channel_type.upper()
    if ch not in CAMPAIGN_BIDDING_COMPATIBILITY:
        raise ValidationException(f"Unsupported Google Ads campaign channel type '{channel_type}'.")

    if contains_eu_political_advertising not in (
        "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
        "CONTAINS_EU_POLITICAL_ADVERTISING",
    ):
        raise ValidationException(
            "Google Ads API v25/v26 requires explicit 'contains_eu_political_advertising' declaration "
            "('DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING' or 'CONTAINS_EU_POLITICAL_ADVERTISING')."
        )

    bid = bidding_strategy_type.upper()
    allowed_bids = CAMPAIGN_BIDDING_COMPATIBILITY[ch]
    if bid not in allowed_bids:
        raise BasePlatformException(
            message=f"Bidding strategy '{bid}' is incompatible with '{ch}' campaigns. Supported strategies: {sorted(allowed_bids)}.",
            code="GOOGLE_ADS_INCOMPATIBLE_BIDDING",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"channel_type": ch, "bidding_strategy_type": bid},
        )

    if target_cpa_micros is not None and target_cpa_micros <= 0:
        raise ValidationException("target_cpa_micros must be strictly positive when set.")
    if target_roas is not None and target_roas <= 0:
        raise ValidationException("target_roas must be strictly positive when set.")
    if start_date and end_date and end_date < start_date:
        raise ValidationException("Campaign end_date cannot precede start_date.")

    if (
        network_settings
        and ch == "PERFORMANCE_MAX"
        and network_settings.get("target_search_network")
    ):
        raise ValidationException(
            "Performance Max campaigns manage placements automatically; manual search partner toggles are incompatible."
        )


def validate_spend_confirmation(
    *,
    is_spend_affecting: bool,
    confirm_spend_action: bool,
    amount_micros: int | None = None,
    max_ceiling_micros: int | None = None,
    action_label: str = "spend-affecting mutation",
) -> None:
    """Blocks campaign activation or budget increases lacking explicit user confirmation or exceeding caps."""
    if is_spend_affecting and not confirm_spend_action:
        raise BasePlatformException(
            message=f"Explicit user confirmation ('confirm_spend_action=true') is required before {action_label}.",
            code="SPEND_CONFIRMATION_REQUIRED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"action": action_label},
        )
    if (
        amount_micros is not None
        and max_ceiling_micros is not None
        and amount_micros > max_ceiling_micros
    ):
        raise BasePlatformException(
            message=(
                f"Configured daily budget ({micros_to_decimal_str(amount_micros)}) exceeds safety ceiling "
                f"({micros_to_decimal_str(max_ceiling_micros)})."
            ),
            code="BUDGET_SAFETY_CEILING_EXCEEDED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"amount_micros": amount_micros, "max_ceiling_micros": max_ceiling_micros},
        )


def validate_ad_group_for_campaign(
    *, channel_type: str, ad_group_type: str, is_asset_group: bool = False
) -> str:
    """Enforces Google Ads channel-to-AdGroup structure rules."""
    ch = channel_type.upper()
    if ch == "PERFORMANCE_MAX":
        if not is_asset_group:
            raise BasePlatformException(
                message="Performance Max campaigns do not use traditional AdGroups; set is_asset_group=true for AssetGroup definitions.",
                code="UNSUPPORTED_PROVIDER_OPERATION",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        return "ASSET_GROUP"

    allowed = CAMPAIGN_AD_GROUP_COMPATIBILITY.get(ch, set())
    agt = ad_group_type.upper()
    if agt not in allowed:
        raise BasePlatformException(
            message=f"AdGroup type '{agt}' is invalid for '{ch}' campaigns. Allowed: {sorted(allowed)}.",
            code="GOOGLE_ADS_INCOMPATIBLE_AD_GROUP",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    return agt


async def validate_ad_payload(
    *,
    channel_type: str,
    ad_type: str,
    headlines: list[dict[str, Any]],
    descriptions: list[dict[str, Any]],
    final_urls: list[str],
    path1: str | None = None,
    path2: str | None = None,
    business_name: str | None = None,
) -> None:
    """Validates RSA/RDA/Video structural limits, display paths, and SSRF-safe final URLs."""
    ch = channel_type.upper()
    at = ad_type.upper()
    allowed_ads = CAMPAIGN_AD_TYPE_COMPATIBILITY.get(ch, set())
    if at not in allowed_ads:
        raise BasePlatformException(
            message=f"Ad format '{at}' is incompatible with '{ch}' campaigns. Supported: {sorted(allowed_ads)}.",
            code="GOOGLE_ADS_INCOMPATIBLE_AD_TYPE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    if not final_urls:
        raise ValidationException(
            "At least one valid final URL is required for Google Ads creatives."
        )
    resolve_dns = _should_resolve_dns()
    for url in final_urls:
        await validate_external_url(url, resolve_dns=resolve_dns)

    if path2 and not path1:
        raise ValidationException(
            "Google Ads RSA error CANNOT_SET_PATH2_WITHOUT_PATH1: 'path1' must be set before 'path2'."
        )
    if path1 and len(path1) > 15:
        raise ValidationException("RSA path1 must be 15 characters or fewer.")
    if path2 and len(path2) > 15:
        raise ValidationException("RSA path2 must be 15 characters or fewer.")

    headline_texts = [
        str(h.get("text", "")).strip() for h in headlines if str(h.get("text", "")).strip()
    ]
    desc_texts = [
        str(d.get("text", "")).strip() for d in descriptions if str(d.get("text", "")).strip()
    ]

    if at == "RESPONSIVE_SEARCH_AD":
        if not (3 <= len(headline_texts) <= 15):
            raise ValidationException("Responsive Search Ads require 3 to 15 unique headlines.")
        if len({t.lower() for t in headline_texts}) != len(headline_texts):
            raise ValidationException("Responsive Search Ad headlines must be unique.")
        if any(len(t) > 30 for t in headline_texts):
            raise ValidationException(
                "Each Responsive Search Ad headline must be <= 30 characters."
            )
        if not (2 <= len(desc_texts) <= 4):
            raise ValidationException("Responsive Search Ads require 2 to 4 unique descriptions.")
        if len({t.lower() for t in desc_texts}) != len(desc_texts):
            raise ValidationException("Responsive Search Ad descriptions must be unique.")
        if any(len(t) > 90 for t in desc_texts):
            raise ValidationException(
                "Each Responsive Search Ad description must be <= 90 characters."
            )
    elif at == "RESPONSIVE_DISPLAY_AD":
        if not business_name or len(business_name.strip()) > 25:
            raise ValidationException(
                "Responsive Display Ads require a business_name (<= 25 characters)."
            )
        if not (1 <= len(headline_texts) <= 5) or any(len(t) > 30 for t in headline_texts):
            raise ValidationException(
                "Responsive Display Ads require 1 to 5 headlines <= 30 characters."
            )
        if not (1 <= len(desc_texts) <= 5) or any(len(t) > 90 for t in desc_texts):
            raise ValidationException(
                "Responsive Display Ads require 1 to 5 descriptions <= 90 characters."
            )


def validate_keyword_operation(
    *,
    channel_type: str,
    text: str,
    match_type: str,
    is_negative: bool,
) -> tuple[str, str]:
    """Enforces Google Ads keyword & match-type rules per campaign channel."""
    ch = channel_type.upper()
    mt = match_type.upper()
    if mt not in VALID_MATCH_TYPES:
        raise ValidationException(
            f"Invalid Google Ads match_type '{match_type}'. Allowed: EXACT, PHRASE, BROAD."
        )

    clean_text = text.strip()
    if not clean_text or len(clean_text) > 80 or len(clean_text.split()) > 10:
        raise ValidationException("Keyword text must be 1–80 characters and at most 10 words.")

    if is_negative:
        if ch not in NEGATIVE_KEYWORD_CHANNELS:
            raise BasePlatformException(
                message=f"Campaign-level negative keywords via standard criteria are restricted on '{ch}'.",
                code="GOOGLE_ADS_UNSUPPORTED_TARGETING",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    else:
        if ch not in POSITIVE_KEYWORD_CHANNELS:
            raise BasePlatformException(
                message=f"Positive keywords are only supported for SEARCH campaigns (unsupported on '{ch}').",
                code="GOOGLE_ADS_INCOMPATIBLE_TARGETING",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    return clean_text, mt


def validate_targeting_payload(
    *, channel_type: str, targeting: dict[str, Any] | None
) -> dict[str, Any]:
    """Validates geo, language, device, and audience targeting against campaign channel support."""
    if not targeting:
        return {}
    ch = channel_type.upper()
    devices = [str(d).upper() for d in (targeting.get("devices") or [])]
    invalid_dev = [d for d in devices if d not in VALID_DEVICES]
    if invalid_dev:
        raise ValidationException(f"Invalid device targeting values: {invalid_dev}")
    if ch == "PERFORMANCE_MAX" and targeting.get("ad_group_bid_modifiers"):
        raise ValidationException("Performance Max ignores manual ad-group device bid modifiers.")
    return {
        "locations": [str(x).strip() for x in (targeting.get("locations") or []) if str(x).strip()],
        "languages": [str(x).strip() for x in (targeting.get("languages") or []) if str(x).strip()],
        "devices": devices,
        "audiences": [str(x).strip() for x in (targeting.get("audiences") or []) if str(x).strip()],
    }


def validate_report_query(
    *,
    entity_level: str,
    segment_by: str,
    metrics: list[str],
    start_date: str,
    end_date: str,
) -> None:
    """Rejects incompatible GAQL entity/segment/metric combinations before querying Google Ads."""
    lvl = entity_level.upper()
    seg = segment_by.upper()
    if lvl not in {"ACCOUNT", "CAMPAIGN", "AD_GROUP", "AD", "KEYWORD"}:
        raise ValidationException(f"Unsupported report entity_level '{entity_level}'.")
    if seg not in VALID_REPORT_SEGMENTS:
        raise ValidationException(
            f"Unsupported report segment_by '{segment_by}'. Allowed: NONE, DATE, DEVICE."
        )
    if lvl == "KEYWORD" and seg == "DEVICE":
        # Compatible in search keyword_view unless conversions conversion-adjustment mixed, allowed cleanly
        pass
    invalid_metrics = [m for m in metrics if m not in VALID_REPORT_METRICS]
    if invalid_metrics:
        raise ValidationException(f"Unsupported GAQL metrics requested: {invalid_metrics}")
    if start_date > end_date:
        raise ValidationException("Report start_date cannot be after end_date.")


def validate_final_url_sync(url: str) -> str:
    """Synchronous SSRF check helper for DTO pre-validation where required."""
    return validate_external_url_sync(url, resolve_dns=_should_resolve_dns())
