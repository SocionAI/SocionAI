"""Tests for GA4 Data API v1beta & Admin API v1beta Validators."""

from __future__ import annotations

import pytest

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.google_analytics.validators import (
    GA4_SCOPE_EDIT,
    GA4_SCOPE_READONLY,
    compute_dimension_fingerprint,
    normalize_account_id,
    normalize_property_id,
    parse_ga4_date_range,
    validate_admin_mutation_guard,
    validate_custom_report_fields,
    validate_dimension_filter,
    validate_mapping_website_url,
    validate_order_bys,
)


def test_normalize_ga4_property_and_account_ids() -> None:
    assert normalize_property_id("properties/412345678") == "412345678"
    assert normalize_property_id("412345678") == "412345678"
    assert normalize_account_id("accounts/88112233") == "88112233"
    assert normalize_account_id("88112233") == "88112233"
    with pytest.raises(ValidationException):
        normalize_property_id("abc")
    with pytest.raises(ValidationException):
        normalize_account_id("acct-bad")


def test_parse_date_range_and_lookback_cap() -> None:
    start_d, end_d = parse_ga4_date_range("2026-11-10", "2026-11-27", max_lookback_days=90)
    assert start_d < end_d

    with pytest.raises(ValidationException):
        parse_ga4_date_range("2026-11-27", "2026-11-10")

    with pytest.raises(BasePlatformException) as exc_info:
        parse_ga4_date_range("2024-01-01", "2026-11-27", max_lookback_days=90)
    assert exc_info.value.code == "GA4_HISTORY_WINDOW_EXCEEDED"
    assert exc_info.value.status_code == 403


def test_rejects_deprecated_ua_pii_and_incompatible_item_fields() -> None:
    # Deprecated UA field
    with pytest.raises(BasePlatformException) as ua_exc:
        validate_custom_report_fields(dimensions=["date"], metrics=["ga:sessions"])
    assert ua_exc.value.code == "GA4_DEPRECATED_UA_FIELD"
    assert ua_exc.value.status_code == 422

    # Prohibited PII dimension
    with pytest.raises(BasePlatformException) as pii_exc:
        validate_custom_report_fields(dimensions=["userId"], metrics=["activeUsers"])
    assert pii_exc.value.code == "GA4_PROHIBITED_PII_FIELD"

    # Item dimension without item metric
    with pytest.raises(BasePlatformException) as item_exc:
        validate_custom_report_fields(dimensions=["itemName"], metrics=["activeUsers"])
    assert item_exc.value.code == "GA4_INCOMPATIBLE_ITEM_DIMENSIONS"

    # Item dimension mixed with session bounceRate
    with pytest.raises(BasePlatformException) as scope_exc:
        validate_custom_report_fields(
            dimensions=["itemName"], metrics=["itemsPurchased", "bounceRate"]
        )
    assert scope_exc.value.code == "GA4_INCOMPATIBLE_SCOPE_COMBINATION"

    # Custom property dimensions accepted + monetary currency warning emitted
    warnings = validate_custom_report_fields(
        dimensions=["sessionDefaultChannelGroup", "customEvent:branch_code"],
        metrics=["sessions", "purchaseRevenue"],
        custom_dimensions=[{"parameterName": "branch_code", "scope": "EVENT"}],
    )
    assert any("currency" in w.lower() for w in warnings)


def test_realtime_whitelist_and_filter_ordering_validation() -> None:
    warnings = validate_custom_report_fields(
        dimensions=["minutesAgo", "country", "deviceCategory"],
        metrics=["activeUsers", "keyEvents"],
        is_realtime=True,
    )
    assert "30 minutes" in warnings[0]

    with pytest.raises(BasePlatformException) as rt_exc:
        validate_custom_report_fields(
            dimensions=["sessionSource"], metrics=["activeUsers"], is_realtime=True
        )
    assert rt_exc.value.code == "GA4_REALTIME_INCOMPATIBLE_FIELDS"

    validate_dimension_filter({"field_name": "country", "match_type": "EXACT", "value": "US"})
    with pytest.raises(ValidationException):
        validate_dimension_filter(
            {"field_name": "country", "match_type": "DROP_TABLE", "value": "x"}
        )

    validate_order_bys(
        [{"field_name": "activeUsers", "direction": "DESCENDING"}],
        selected_dimensions=["country"],
        selected_metrics=["activeUsers"],
    )
    with pytest.raises(ValidationException):
        validate_order_bys(
            [{"field_name": "sessions", "direction": "DESCENDING"}],
            selected_dimensions=["country"],
            selected_metrics=["activeUsers"],
        )


@pytest.mark.asyncio
async def test_ssrf_mapping_url_and_admin_mutation_guards() -> None:
    ok_url = await validate_mapping_website_url("https://socionaigrowth.example.com")
    assert ok_url == "https://socionaigrowth.example.com"

    with pytest.raises(BasePlatformException):
        await validate_mapping_website_url("http://127.0.0.1/admin")

    with pytest.raises(BasePlatformException) as conf_exc:
        validate_admin_mutation_guard(granted_scopes=[GA4_SCOPE_EDIT], confirm_admin_change=False)
    assert conf_exc.value.code == "GA4_ADMIN_CONFIRMATION_REQUIRED"

    with pytest.raises(BasePlatformException) as scope_exc:
        validate_admin_mutation_guard(
            granted_scopes=[GA4_SCOPE_READONLY], confirm_admin_change=True
        )
    assert scope_exc.value.code == "GA4_EDIT_SCOPE_REQUIRED"

    fp1 = compute_dimension_fingerprint({"b": "2", "a": "1"})
    fp2 = compute_dimension_fingerprint({"a": "1", "b": "2"})
    assert fp1 == fp2 and len(fp1) == 64
