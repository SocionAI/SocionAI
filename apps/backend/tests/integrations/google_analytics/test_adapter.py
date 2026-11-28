"""Adapter Tests for GoogleAnalyticsAdapter (PKCE, Sandbox Scenarios, Data/Admin Port)."""

from __future__ import annotations

import pytest

from app.modules.integrations.google_analytics.adapter import GoogleAnalyticsAdapter
from app.modules.integrations.google_analytics.client import GoogleAnalyticsProviderException
from app.modules.integrations.models import ProviderKey


@pytest.mark.asyncio
async def test_ga4_adapter_oauth_discovery_reports_and_scenarios() -> None:
    adapter = GoogleAnalyticsAdapter(sandbox_mode=True)

    auth_url = adapter.get_authorization_url(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        client_id="cid_test",
        redirect_uri="http://localhost:3001/integrations/callback",
        state="state123",
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
        code_challenge="chal_s256",
    )
    assert "analytics.readonly" in auth_url
    assert "code_challenge=chal_s256" in auth_url

    bundle = await adapter.exchange_authorization_code(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        token_url="https://oauth2.googleapis.com/token",
        code="ga4_code_1",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid",
        client_secret="csec",
    )
    assert bundle.access_token.startswith("mock_ga4_at_")
    assert bundle.refresh_token is not None

    refreshed = await adapter.refresh_token(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        token_url="https://oauth2.googleapis.com/token",
        refresh_token=bundle.refresh_token,
        client_id="cid",
        client_secret="csec",
    )
    assert refreshed.access_token.startswith("mock_ga4_at_")

    top_acct = await adapter.get_connected_account(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        access_token=bundle.access_token,
        scopes=bundle.granted_scopes,
    )
    assert top_acct.account_type == "GA4_ACCOUNT"

    discovered = await adapter.discover_accounts(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        access_token=bundle.access_token,
        scopes=bundle.granted_scopes,
    )
    assert len(discovered) == 2
    assert {d.provider_metadata["currency"] for d in discovered} == {"USD", "EUR"}

    rep = await adapter.run_report(
        access_token=bundle.access_token,
        property_id=discovered[0].provider_account_id,
        dimensions=["sessionDefaultChannelGroup"],
        metrics=["activeUsers", "sessions", "keyEvents", "purchaseRevenue"],
        start_date="2026-11-01",
        end_date="2026-11-27",
        ecommerce_enabled=True,
    )
    assert rep["rowCount"] == 2
    assert rep["metadata"]["currencyCode"] == "USD"

    rt = await adapter.run_realtime_report(
        access_token=bundle.access_token,
        property_id=discovered[0].provider_account_id,
        dimensions=["minutesAgo", "country"],
        metrics=["activeUsers", "keyEvents"],
    )
    assert rt["metadata"]["realtimeOnly"] is True

    sync_res_page_1 = await adapter.fetch_sync_page(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        access_token=bundle.access_token,
        resource_type="properties",
    )
    assert sync_res_page_1.items_processed == 3
    assert sync_res_page_1.has_more is True
    assert sync_res_page_1.next_cursor == "page_2"

    sync_res_page_2 = await adapter.fetch_sync_page(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        access_token=bundle.access_token,
        resource_type="properties",
        cursor=sync_res_page_1.next_cursor,
    )
    assert sync_res_page_2.items_processed == 2
    assert sync_res_page_2.has_more is False
    assert sync_res_page_2.next_cursor is None


@pytest.mark.asyncio
async def test_ga4_adapter_fault_scenarios_and_unsupported_actions() -> None:
    adapter = GoogleAnalyticsAdapter(sandbox_mode=True)

    assert (
        await adapter.discover_accounts(
            provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
            access_token="mock_no_properties",
            scopes=[],
        )
        == []
    )

    thr = await adapter.run_report(
        access_token="mock_thresholded",
        property_id="412345678",
        dimensions=["date"],
        metrics=["activeUsers"],
        start_date="2026-11-01",
        end_date="2026-11-27",
    )
    assert thr["metadata"]["subjectToThresholding"] is True

    no_ec = await adapter.run_report(
        access_token="mock_ecommerce_disabled",
        property_id="412345678",
        dimensions=["itemName"],
        metrics=["itemsPurchased", "itemRevenue"],
        start_date="2026-11-01",
        end_date="2026-11-27",
    )
    assert no_ec["rows"][0]["metrics"]["itemsPurchased"] == "0"

    health = await adapter.validate_connection(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        access_token="mock_revoked",
        token_expires_at=None,
    )
    assert health.healthy is False
    assert health.token_valid is False

    with pytest.raises(GoogleAnalyticsProviderException) as q_exc:
        await adapter.run_report(
            access_token="mock_quota_exhausted",
            property_id="412345678",
            dimensions=["date"],
            metrics=["activeUsers"],
            start_date="2026-11-01",
            end_date="2026-11-27",
        )
    assert q_exc.value.status_code == 429

    with pytest.raises(GoogleAnalyticsProviderException) as pub_exc:
        await adapter.publish_post(
            provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
            access_token="mock_ok",
            external_account_id="412345678",
            payload={},
        )
    assert pub_exc.value.status_code == 422

    wh = adapter.verify_webhook(
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        headers={},
        payload_bytes=b"{}",
        signing_secret="none",
    )
    assert wh.is_valid is False
