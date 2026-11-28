"""HTTP Client Tests for GA4 Admin API v1beta & Data API v1beta using httpx.MockTransport."""

from __future__ import annotations

import json

import httpx
import pytest

from app.modules.integrations.google_analytics.client import (
    GoogleAnalyticsHttpClient,
    GoogleAnalyticsProviderException,
)


@pytest.mark.asyncio
async def test_ga4_client_pagination_reporting_and_check_compatibility() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        url = str(request.url)
        if "accountSummaries" in url:
            if "pageToken=p2" not in url:
                return httpx.Response(
                    200,
                    json={
                        "accountSummaries": [{"account": "accounts/1111", "displayName": "Org A"}],
                        "nextPageToken": "p2",
                    },
                )
            return httpx.Response(
                200,
                json={"accountSummaries": [{"account": "accounts/2222", "displayName": "Org B"}]},
            )
        if ":checkCompatibility" in url:
            return httpx.Response(
                200,
                json={
                    "dimensionCompatibilities": [
                        {"dimensionMetadata": {"apiName": "country"}, "compatibility": "COMPATIBLE"}
                    ],
                    "metricCompatibilities": [
                        {
                            "metricMetadata": {"apiName": "activeUsers"},
                            "compatibility": "COMPATIBLE",
                        }
                    ],
                },
            )
        if ":runReport" in url:
            body = json.loads(request.content.decode("utf-8"))
            assert body.get("returnPropertyQuota") is True
            return httpx.Response(
                200,
                json={
                    "dimensionHeaders": [{"name": "country"}],
                    "metricHeaders": [{"name": "activeUsers"}],
                    "rows": [
                        {
                            "dimensionValues": [{"value": "United States"}],
                            "metricValues": [{"value": "1250"}],
                        }
                    ],
                    "rowCount": 1,
                    "propertyQuota": {"tokensPerHour": {"consumed": 5, "remaining": 39995}},
                    "metadata": {"currencyCode": "USD", "subjectToThresholding": True},
                },
            )
        if ":runRealtimeReport" in url:
            return httpx.Response(
                200,
                json={
                    "dimensionHeaders": [{"name": "minutesAgo"}],
                    "metricHeaders": [{"name": "activeUsers"}],
                    "rows": [
                        {"dimensionValues": [{"value": "01"}], "metricValues": [{"value": "42"}]}
                    ],
                    "rowCount": 1,
                },
            )
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    client = GoogleAnalyticsHttpClient(transport=httpx.MockTransport(handler))
    accounts = await client.list_account_summaries(access_token="live_tok")
    assert len(accounts) == 2

    compat = await client.check_compatibility(
        access_token="live_tok",
        property_id="412345678",
        dimensions=["country"],
        metrics=["activeUsers"],
    )
    assert compat["dimensionCompatibilities"][0]["compatibility"] == "COMPATIBLE"

    rep = await client.run_report(
        access_token="live_tok",
        property_id="412345678",
        payload={"dateRanges": [{"startDate": "2026-11-01", "endDate": "2026-11-27"}]},
    )
    assert rep["metadata"]["subjectToThresholding"] is True
    assert rep["propertyQuota"]["tokensPerHour"]["remaining"] == 39995

    rt = await client.run_realtime_report(
        access_token="live_tok", property_id="412345678", payload={"dimensions": []}
    )
    assert rt["rows"][0]["metricValues"][0]["value"] == "42"


@pytest.mark.asyncio
async def test_ga4_client_normalizes_quota_permission_and_revoked_errors() -> None:
    def err_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "quota" in url or "Quota" in url or request.headers.get("Authorization") == "Bearer q":
            return httpx.Response(
                429,
                headers={"Retry-After": "1800"},
                json={
                    "error": {"status": "RESOURCE_EXHAUSTED", "message": "Core tokens exhausted"}
                },
            )
        if request.headers.get("Authorization") == "Bearer forbid":
            return httpx.Response(
                403, json={"error": {"status": "PERMISSION_DENIED", "message": "No property role"}}
            )
        return httpx.Response(401, json={"error": {"message": "Invalid credentials"}})

    client = GoogleAnalyticsHttpClient(transport=httpx.MockTransport(err_handler))
    with pytest.raises(GoogleAnalyticsProviderException) as q_exc:
        await client.list_account_summaries(access_token="q")
    assert q_exc.value.code == "GA4_QUOTA_EXHAUSTED"
    assert q_exc.value.retry_after_seconds == 1800

    with pytest.raises(GoogleAnalyticsProviderException) as p_exc:
        await client.get_property(access_token="forbid", property_id="412345678")
    assert p_exc.value.code == "GA4_INSUFFICIENT_PERMISSIONS"
    assert p_exc.value.status_code == 403

    with pytest.raises(GoogleAnalyticsProviderException) as auth_exc:
        await client.get_property(access_token="expired", property_id="412345678")
    assert auth_exc.value.code == "OAUTH_REVOKED"
    assert auth_exc.value.status_code == 401
