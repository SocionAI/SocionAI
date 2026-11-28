"""Unit tests for Google Ads v26 domain validators, micros conversions, compatibility & safety guards."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.google_ads.validators import (
    mask_google_ads_secrets,
    micros_to_decimal_str,
    normalize_customer_id,
    raise_unsupported_google_ads_operation,
    to_micros,
    validate_ad_group_for_campaign,
    validate_ad_payload,
    validate_campaign_configuration,
    validate_keyword_operation,
    validate_report_query,
    validate_spend_confirmation,
)


def test_micros_and_customer_id_normalization() -> None:
    assert normalize_customer_id("123-456-7890") == "1234567890"
    assert to_micros(Decimal("25.50")) == 25_500_000
    assert to_micros("0.01") == 10_000
    assert micros_to_decimal_str(25_500_000) == "25.50"
    assert micros_to_decimal_str(None) == "0.00"

    with pytest.raises(ValidationException):
        normalize_customer_id("bad-id")
    with pytest.raises(ValidationException):
        to_micros("-1.00")


def test_campaign_channel_bidding_and_eu_political_validation() -> None:
    validate_campaign_configuration(
        channel_type="SEARCH",
        bidding_strategy_type="MANUAL_CPC",
        contains_eu_political_advertising="DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
    )

    with pytest.raises(BasePlatformException) as exc_bid:
        validate_campaign_configuration(
            channel_type="PERFORMANCE_MAX",
            bidding_strategy_type="MANUAL_CPC",
            contains_eu_political_advertising="DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
        )
    assert exc_bid.value.code == "GOOGLE_ADS_INCOMPATIBLE_BIDDING"
    assert exc_bid.value.status_code == 422

    with pytest.raises(ValidationException):
        validate_campaign_configuration(
            channel_type="SEARCH",
            bidding_strategy_type="MAXIMIZE_CONVERSIONS",
            contains_eu_political_advertising="UNSPECIFIED",
        )


def test_spend_confirmation_and_budget_ceiling() -> None:
    with pytest.raises(BasePlatformException) as exc_conf:
        validate_spend_confirmation(
            is_spend_affecting=True,
            confirm_spend_action=False,
            amount_micros=25_000_000,
            max_ceiling_micros=100_000_000,
            action_label="activating campaign",
        )
    assert exc_conf.value.code == "SPEND_CONFIRMATION_REQUIRED"

    with pytest.raises(BasePlatformException) as exc_cap:
        validate_spend_confirmation(
            is_spend_affecting=True,
            confirm_spend_action=True,
            amount_micros=600_000_000,
            max_ceiling_micros=500_000_000,
            action_label="raising budget",
        )
    assert exc_cap.value.code == "BUDGET_SAFETY_CEILING_EXCEEDED"


def test_ad_group_pmax_and_keyword_compatibility() -> None:
    with pytest.raises(BasePlatformException) as exc_pmax:
        validate_ad_group_for_campaign(
            channel_type="PERFORMANCE_MAX", ad_group_type="SEARCH_STANDARD", is_asset_group=False
        )
    assert exc_pmax.value.status_code == 422

    assert (
        validate_ad_group_for_campaign(
            channel_type="PERFORMANCE_MAX", ad_group_type="ASSET_GROUP", is_asset_group=True
        )
        == "ASSET_GROUP"
    )

    assert validate_keyword_operation(
        channel_type="SEARCH", text="  ai marketing ", match_type="exact", is_negative=False
    ) == ("ai marketing", "EXACT")

    with pytest.raises(BasePlatformException) as exc_kw:
        validate_keyword_operation(
            channel_type="PERFORMANCE_MAX", text="ai tools", match_type="PHRASE", is_negative=False
        )
    assert exc_kw.value.code == "GOOGLE_ADS_INCOMPATIBLE_TARGETING"


@pytest.mark.asyncio
async def test_rsa_limits_paths_and_ssrf_url_blocking() -> None:
    await validate_ad_payload(
        channel_type="SEARCH",
        ad_type="RESPONSIVE_SEARCH_AD",
        headlines=[{"text": "Headline One"}, {"text": "Headline Two"}, {"text": "Headline Three"}],
        descriptions=[
            {"text": "Description One valid text"},
            {"text": "Description Two valid text"},
        ],
        final_urls=["https://example.com/offer"],
        path1="deals",
        path2="save",
    )

    with pytest.raises(ValidationException, match="CANNOT_SET_PATH2_WITHOUT_PATH1"):
        await validate_ad_payload(
            channel_type="SEARCH",
            ad_type="RESPONSIVE_SEARCH_AD",
            headlines=[{"text": "A"}, {"text": "B"}, {"text": "C"}],
            descriptions=[{"text": "Desc one"}, {"text": "Desc two"}],
            final_urls=["https://example.com/offer"],
            path2="orphan",
        )

    with pytest.raises(ValidationException, match="30 characters"):
        await validate_ad_payload(
            channel_type="SEARCH",
            ad_type="RESPONSIVE_SEARCH_AD",
            headlines=[{"text": "X" * 31}, {"text": "B"}, {"text": "C"}],
            descriptions=[{"text": "Desc one"}, {"text": "Desc two"}],
            final_urls=["https://example.com/offer"],
        )

    with pytest.raises(BasePlatformException):
        await validate_ad_payload(
            channel_type="SEARCH",
            ad_type="RESPONSIVE_SEARCH_AD",
            headlines=[{"text": "A"}, {"text": "B"}, {"text": "C"}],
            descriptions=[{"text": "Desc one"}, {"text": "Desc two"}],
            final_urls=["http://127.0.0.1/secret"],
        )


def test_secret_masking_gaql_validation_and_unsupported_422() -> None:
    masked = mask_google_ads_secrets(
        "Err Bearer abcdef1234567890 devtok=xyz9999", extra_secret="xyz9999"
    )
    assert "abcdef1234567890" not in masked
    assert "xyz9999" not in masked

    validate_report_query(
        entity_level="CAMPAIGN",
        segment_by="DATE",
        metrics=["impressions", "clicks", "cost_micros"],
        start_date="2026-11-01",
        end_date="2026-11-27",
    )
    with pytest.raises(ValidationException):
        validate_report_query(
            entity_level="CAMPAIGN",
            segment_by="INVALID_SEG",
            metrics=["impressions"],
            start_date="2026-11-01",
            end_date="2026-11-27",
        )
    with pytest.raises(BasePlatformException) as exc_unsup:
        raise_unsupported_google_ads_operation("ads.bypass_policy_review")
    assert exc_unsup.value.status_code == 422
