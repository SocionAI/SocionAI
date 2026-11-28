"""Unit tests for GoogleAdsAdapter (OAuth PKCE, MCC discovery, health & sandbox scenarios)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.modules.integrations.google_ads.adapter import GoogleAdsAdapter
from app.modules.integrations.google_ads.client import GoogleAdsProviderException


@pytest.mark.asyncio
async def test_google_ads_adapter_oauth_pkce_and_mcc_discovery() -> None:
    adapter = GoogleAdsAdapter(sandbox_mode=True)
    url = adapter.get_authorization_url(
        provider_key="google_ads",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        client_id="cid_1",
        redirect_uri="http://localhost:3001/integrations/callback",
        state="state_xyz",
        scopes=["https://www.googleapis.com/auth/adwords"],
        code_challenge="chal_123",
    )
    assert "adwords" in url
    assert "code_challenge=chal_123" in url
    assert "access_type=offline" in url

    bundle = await adapter.exchange_authorization_code(
        provider_key="google_ads",
        token_url="https://oauth2.googleapis.com/token",
        code="auth_code_1",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid_1",
        client_secret="sec_1",
        code_verifier="ver_123",
    )
    assert bundle.access_token.startswith("sandbox_gads_at_")
    assert bundle.refresh_token is not None

    refreshed = await adapter.refresh_token(
        provider_key="google_ads",
        token_url="https://oauth2.googleapis.com/token",
        refresh_token=bundle.refresh_token,
        client_id="cid_1",
        client_secret="sec_1",
    )
    assert refreshed.access_token.startswith("sandbox_gads_at_ref_")

    accounts = await adapter.discover_accounts(
        provider_key="google_ads",
        access_token=bundle.access_token,
        scopes=["https://www.googleapis.com/auth/adwords"],
    )
    assert len(accounts) == 3
    assert any(a.account_type == "GOOGLE_ADS_MCC" for a in accounts)
    assert any(a.provider_metadata.get("currency_code") == "EUR" for a in accounts)
    assert (
        adapter.verify_webhook(
            provider_key="google_ads", payload_bytes=b"{}", headers={}, signing_secret="s"
        ).is_valid
        is False
    )


@pytest.mark.asyncio
async def test_google_ads_adapter_sandbox_error_scenarios() -> None:
    with pytest.raises(GoogleAdsProviderException) as exc_daily:
        await GoogleAdsAdapter(
            sandbox_mode=True, sandbox_scenario="rate_limited_daily"
        ).discover_hierarchy(access_token="tok")
    assert exc_daily.value.code == "GOOGLE_ADS_DAILY_QUOTA_EXHAUSTED"

    with pytest.raises(GoogleAdsProviderException) as exc_test:
        await GoogleAdsAdapter(
            sandbox_mode=True, sandbox_scenario="test_only_restricted"
        ).discover_hierarchy(access_token="tok")
    assert exc_test.value.code == "GOOGLE_ADS_TEST_ACCESS_ONLY"

    health_suspended = await GoogleAdsAdapter(
        sandbox_mode=True, sandbox_scenario="suspended_account"
    ).validate_connection(
        provider_key="google_ads",
        access_token="tok",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    assert health_suspended.healthy is False
    assert health_suspended.status == "ACCOUNT_SUSPENDED"

    health_expired = await GoogleAdsAdapter(sandbox_mode=True).validate_connection(
        provider_key="google_ads",
        access_token="tok",
        token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    assert health_expired.healthy is False
    assert health_expired.status == "TOKEN_EXPIRED"
