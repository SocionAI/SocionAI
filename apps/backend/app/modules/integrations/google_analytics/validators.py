"""
Strict Domain Validators & Policy Guardrails for Google Analytics 4 (GA4) Integration.
Enforces GA4 property/account normalization, official GA4 Data API v1beta & Realtime
dimension/metric catalogs, Universal Analytics deprecation blocks, raw PII export prevention,
item-vs-session compatibility checks, SSRF-safe website URLs, date-window lookback bounds,
and canonical dimension fingerprinting for idempotent persistence.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.ssrf import validate_external_url

GA4_SCOPE_READONLY = "https://www.googleapis.com/auth/analytics.readonly"
GA4_SCOPE_EDIT = "https://www.googleapis.com/auth/analytics.edit"
GA4_DEFAULT_SCOPES: list[str] = [GA4_SCOPE_READONLY, "openid", "email"]

PROPERTY_ID_RE = re.compile(r"^(?:properties/)?(\d{5,20})$")
ACCOUNT_ID_RE = re.compile(r"^(?:accounts/)?(\d{4,20})$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Deprecated Universal Analytics & prohibited PII fields
DEPRECATED_UA_FIELDS: set[str] = {
    "ga:users",
    "ga:sessions",
    "ga:pageviews",
    "ga:bounceRate",
    "ga:goalCompletionsAll",
    "ga:transactionRevenue",
    "conversions",
    "goalCompletionsAll",
    "uniquePageviews",
}

PROHIBITED_PII_FIELDS: set[str] = {
    "userId",
    "clientId",
    "userPseudoId",
    "email",
    "phone",
    "ipAddress",
    "fullName",
}

# Verified GA4 Data API v1beta Historical Dimensions by Scope/Category
GA4_STANDARD_DIMENSIONS: set[str] = {
    "date",
    "yearMonth",
    "sessionSource",
    "sessionMedium",
    "sessionSourceMedium",
    "sessionCampaignName",
    "sessionCampaignId",
    "sessionDefaultChannelGroup",
    "sessionGoogleAdsCampaignName",
    "sessionGoogleAdsCampaignId",
    "sessionGoogleAdsAdGroupName",
    "sessionGoogleAdsKeyword",
    "firstUserSource",
    "firstUserMedium",
    "firstUserCampaignName",
    "firstUserDefaultChannelGroup",
    "deviceCategory",
    "operatingSystem",
    "browser",
    "country",
    "countryId",
    "region",
    "city",
    "landingPage",
    "landingPagePlusQueryString",
    "pagePath",
    "pagePathPlusQueryString",
    "pageTitle",
    "eventName",
    "streamId",
    "streamName",
    "currencyCode",
}

# Item-scoped E-commerce dimensions (require item-scoped or purchase metrics)
GA4_ITEM_DIMENSIONS: set[str] = {
    "itemId",
    "itemName",
    "itemBrand",
    "itemCategory",
    "itemListName",
}

GA4_ITEM_COMPATIBLE_METRICS: set[str] = {
    "itemsViewed",
    "itemsAddedToCart",
    "itemsCheckedOut",
    "itemsPurchased",
    "itemRevenue",
}

# Verified GA4 Data API v1beta Historical Metrics
GA4_STANDARD_METRICS: set[str] = {
    "activeUsers",
    "totalUsers",
    "newUsers",
    "returningUsers",
    "sessions",
    "engagedSessions",
    "engagementRate",
    "bounceRate",
    "userEngagementDuration",
    "averageSessionDuration",
    "screenPageViews",
    "screenPageViewsPerSession",
    "eventCount",
    "eventsPerSession",
    "eventValue",
    "keyEvents",
    "sessionKeyEventRate",
    "userKeyEventRate",
    "ecommercePurchases",
    "purchaseRevenue",
    "totalRevenue",
    "itemsPurchased",
    "itemsAddedToCart",
    "itemsCheckedOut",
    "itemsViewed",
    "itemRevenue",
    "addToCarts",
    "checkouts",
    "advertiserAdClicks",
    "advertiserAdCost",
    "advertiserAdImpressions",
    "returnOnAdSpend",
}

# Metrics that are monetary and require explicit property currency metadata
GA4_MONETARY_METRICS: set[str] = {
    "eventValue",
    "purchaseRevenue",
    "totalRevenue",
    "itemRevenue",
    "advertiserAdCost",
}

# Verified GA4 Realtime Data API v1beta Dimensions & Metrics (trailing 30m only)
GA4_REALTIME_DIMENSIONS: set[str] = {
    "minutesAgo",
    "country",
    "countryId",
    "city",
    "deviceCategory",
    "unifiedScreenName",
    "eventName",
    "streamId",
    "streamName",
    "platform",
}

GA4_REALTIME_METRICS: set[str] = {
    "activeUsers",
    "screenPageViews",
    "eventCount",
    "keyEvents",
}

GA4_ORDERING_OPERATORS: set[str] = {"ASCENDING", "DESCENDING"}
GA4_FILTER_MATCH_TYPES: set[str] = {
    "EXACT",
    "BEGINS_WITH",
    "ENDS_WITH",
    "CONTAINS",
    "FULL_REGEXP",
}


def normalize_property_id(raw_property_id: str) -> str:
    """Normalizes 'properties/123456' or '123456' into numeric GA4 property ID."""
    match = PROPERTY_ID_RE.match(raw_property_id.strip())
    if not match:
        raise ValidationException(
            f"Invalid GA4 property ID '{raw_property_id}'. Expected digits or 'properties/<digits>'."
        )
    return match.group(1)


def normalize_account_id(raw_account_id: str) -> str:
    """Normalizes 'accounts/12345' or '12345' into numeric GA4 account ID."""
    match = ACCOUNT_ID_RE.match(raw_account_id.strip())
    if not match:
        raise ValidationException(
            f"Invalid GA4 account ID '{raw_account_id}'. Expected digits or 'accounts/<digits>'."
        )
    return match.group(1)


def _should_resolve_dns() -> bool:
    settings = get_settings()
    return not (
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )


async def validate_mapping_website_url(website_url: str | None) -> str | None:
    """Applies SSRF safeguards on customer website URLs mapped to GA4 properties."""
    if not website_url:
        return None
    cleaned = website_url.strip()
    if not cleaned:
        return None
    await validate_external_url(cleaned, resolve_dns=_should_resolve_dns())
    return cleaned


def parse_ga4_date_range(
    start_date: str,
    end_date: str,
    *,
    max_lookback_days: int | None = None,
) -> tuple[date, date]:
    """Validates YYYY-MM-DD bounds, prevents inversion, and enforces subscription history caps."""
    if not ISO_DATE_RE.match(start_date) or not ISO_DATE_RE.match(end_date):
        raise ValidationException("GA4 report dates must be formatted as YYYY-MM-DD.")
    try:
        start_d = date.fromisoformat(start_date)
        end_d = date.fromisoformat(end_date)
    except ValueError as exc:
        raise ValidationException("Invalid calendar date supplied for GA4 report.") from exc

    if start_d > end_d:
        raise ValidationException("GA4 report start_date cannot be after end_date.")

    today_utc = datetime.now(timezone.utc).date()
    if max_lookback_days is not None and max_lookback_days > 0:
        span_from_today = (today_utc - start_d).days
        if span_from_today > max_lookback_days:
            raise BasePlatformException(
                message=(
                    f"Requested start_date ({start_date}) exceeds plan GA4 historical lookback "
                    f"entitlement ({max_lookback_days} days)."
                ),
                code="GA4_HISTORY_WINDOW_EXCEEDED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
    return start_d, end_d


def validate_custom_report_fields(
    *,
    dimensions: list[str],
    metrics: list[str],
    custom_dimensions: list[dict[str, Any]] | None = None,
    custom_metrics: list[dict[str, Any]] | None = None,
    row_limit: int = 100,
    is_realtime: bool = False,
) -> list[str]:
    """
    Validates GA4 dimensions/metrics strictly against current GA4 Data API v1beta schemas
    plus property-specific registered customDimensions/customMetrics.
    Returns compatibility notes/warnings when applicable.
    """
    if not metrics:
        raise ValidationException("At least one GA4 metric must be selected.")
    if row_limit < 1 or row_limit > 250000:
        raise ValidationException("GA4 Data API row_limit must be between 1 and 250,000.")

    settings = get_settings()
    if row_limit > settings.GOOGLE_ANALYTICS_MAX_REPORT_ROWS and not is_realtime:
        raise ValidationException(
            f"Requested row_limit {row_limit} exceeds configured safety cap "
            f"({settings.GOOGLE_ANALYTICS_MAX_REPORT_ROWS}). Use pagination offset instead."
        )

    all_fields = dimensions + metrics
    for field in all_fields:
        if field in DEPRECATED_UA_FIELDS or field.startswith("ga:"):
            raise BasePlatformException(
                message=(
                    f"Deprecated Universal Analytics field '{field}' is not supported by GA4 Data API v1beta. "
                    "Use GA4 metrics such as 'keyEvents' or 'screenPageViews'."
                ),
                code="GA4_DEPRECATED_UA_FIELD",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if field in PROHIBITED_PII_FIELDS:
            raise BasePlatformException(
                message=(
                    f"Field '{field}' is prohibited under Google Analytics Privacy & PII Terms of Service."
                ),
                code="GA4_PROHIBITED_PII_FIELD",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

    if is_realtime:
        bad_dims = [d for d in dimensions if d not in GA4_REALTIME_DIMENSIONS]
        bad_mets = [m for m in metrics if m not in GA4_REALTIME_METRICS]
        if bad_dims or bad_mets:
            raise BasePlatformException(
                message=(
                    "Incompatible Realtime GA4 query fields. "
                    f"Unsupported realtime dimensions={bad_dims}, metrics={bad_mets}."
                ),
                code="GA4_REALTIME_INCOMPATIBLE_FIELDS",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        return [
            "Realtime data reflects only the trailing 30 minutes (60 minutes on Analytics 360) "
            "and excludes standard historical attribution."
        ]

    custom_dim_names = {
        f"customEvent:{cd.get('parameterName')}"
        if cd.get("scope") != "USER"
        else f"customUser:{cd.get('parameterName')}"
        for cd in (custom_dimensions or [])
        if cd.get("parameterName")
    } | {str(cd.get("apiName")) for cd in (custom_dimensions or []) if cd.get("apiName")}

    custom_met_names = {
        f"customEvent:{cm.get('parameterName')}"
        for cm in (custom_metrics or [])
        if cm.get("parameterName")
    } | {str(cm.get("apiName")) for cm in (custom_metrics or []) if cm.get("apiName")}

    allowed_dims = GA4_STANDARD_DIMENSIONS | GA4_ITEM_DIMENSIONS | custom_dim_names
    allowed_mets = GA4_STANDARD_METRICS | custom_met_names

    bad_dims = [d for d in dimensions if d not in allowed_dims]
    bad_mets = [m for m in metrics if m not in allowed_mets]
    if bad_dims or bad_mets:
        raise BasePlatformException(
            message=(
                f"Unknown or unapproved GA4 fields requested: dimensions={bad_dims}, metrics={bad_mets}."
            ),
            code="GA4_INVALID_REPORT_FIELDS",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    # Official GA4 Item-Scope Compatibility Guard: itemName / itemId cannot mix cleanly without item metrics
    has_item_dim = any(d in GA4_ITEM_DIMENSIONS for d in dimensions)
    has_item_met = any(m in GA4_ITEM_COMPATIBLE_METRICS for m in metrics)
    if has_item_dim and not has_item_met:
        raise BasePlatformException(
            message=(
                "Item-scoped dimensions (e.g., itemName, itemId) require at least one item-scoped "
                "e-commerce metric such as 'itemsPurchased' or 'itemRevenue'."
            ),
            code="GA4_INCOMPATIBLE_ITEM_DIMENSIONS",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if has_item_dim and any(
        m in {"sessions", "engagedSessions", "engagementRate", "bounceRate"} for m in metrics
    ):
        raise BasePlatformException(
            message=(
                "GA4 Data API v1beta rejects mixing item-scoped dimensions (itemName) with "
                "session-scoped engagement metrics (sessions, bounceRate)."
            ),
            code="GA4_INCOMPATIBLE_SCOPE_COMBINATION",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    # First-user vs session source mixing warning (valid in some cases, warned for attribution clarity)
    warnings: list[str] = []
    if any(d.startswith("firstUser") for d in dimensions) and any(
        d.startswith("sessionGoogleAds") for d in dimensions
    ):
        warnings.append(
            "Combining user-scoped acquisition dimensions (firstUser*) with session-scoped Google Ads "
            "dimensions mixes attribution windows; interpret carefully."
        )
    if any(m in GA4_MONETARY_METRICS for m in metrics):
        warnings.append("Monetary metrics use the target GA4 property currency only.")
    return warnings


def validate_dimension_filter(
    dimension_filter: dict[str, Any] | None, *, allowed_dimensions: set[str] | None = None
) -> None:
    """Validates simplified safe structured filter specification from frontend."""
    if not dimension_filter:
        return
    field = str(dimension_filter.get("field_name", "")).strip()
    match_type = str(dimension_filter.get("match_type", "EXACT")).upper()
    value = dimension_filter.get("value")
    if not field or value is None:
        raise ValidationException("GA4 dimension filter requires 'field_name' and 'value'.")
    if match_type not in GA4_FILTER_MATCH_TYPES:
        raise ValidationException(
            f"Unsupported GA4 filter match_type '{match_type}'. Allowed: {sorted(GA4_FILTER_MATCH_TYPES)}."
        )
    allowed = allowed_dimensions or (
        GA4_STANDARD_DIMENSIONS | GA4_ITEM_DIMENSIONS | GA4_REALTIME_DIMENSIONS
    )
    if field not in allowed and not field.startswith(("customEvent:", "customUser:")):
        raise ValidationException(f"Unsupported filter dimension '{field}'.")


def validate_order_bys(
    order_bys: list[dict[str, Any]] | None,
    *,
    selected_dimensions: list[str],
    selected_metrics: list[str],
) -> None:
    """Ensures sort directives only reference metrics/dimensions in the active query."""
    for ob in order_bys or []:
        field = str(ob.get("field_name", "")).strip()
        direction = str(ob.get("direction", "DESCENDING")).upper()
        if direction not in GA4_ORDERING_OPERATORS:
            raise ValidationException(
                f"Invalid order_by direction '{direction}'. Expected ASCENDING or DESCENDING."
            )
        if field not in selected_dimensions and field not in selected_metrics:
            raise ValidationException(
                f"Order-by field '{field}' must be present in requested dimensions or metrics."
            )


def compute_dimension_fingerprint(dimensions: dict[str, Any]) -> str:
    """Generates canonical SHA-256 fingerprint for idempotent metric record upserts."""
    canonical = json.dumps(dimensions, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_metric_decimal(raw_val: str | int | float | Decimal) -> Decimal:
    """Safely converts GA4 Data API stringified numeric response values into Decimal."""
    try:
        return Decimal(str(raw_val)).quantize(Decimal("0.000001"))
    except Exception:
        return Decimal("0.000000")


def validate_admin_mutation_guard(*, granted_scopes: list[str], confirm_admin_change: bool) -> None:
    """Blocks automatic Admin API mutations unless explicit write scope & confirmation are present."""
    if not confirm_admin_change:
        raise BasePlatformException(
            message=(
                "Modifying Google Analytics property configurations requires explicit user "
                "confirmation (confirm_admin_change=true)."
            ),
            code="GA4_ADMIN_CONFIRMATION_REQUIRED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if GA4_SCOPE_EDIT not in granted_scopes:
        raise BasePlatformException(
            message=(
                "Connected Google Analytics authorization is read-only (analytics.readonly). "
                "Reauthorize with 'analytics.edit' scope before modifying property configurations."
            ),
            code="GA4_EDIT_SCOPE_REQUIRED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
