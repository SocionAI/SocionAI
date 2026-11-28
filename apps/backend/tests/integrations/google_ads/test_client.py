"""Unit tests for GoogleAdsHttpClient REST calls, MCC headers, token masking & Quota errors."""

from __future__ import annotations

import json

import httpx
import pytest

from app.modules.integrations.google_ads.client import (
    GoogleAdsHttpClient,
    translate_google_ads_error,
)


def test_translate_quota_permission_and_test_only_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_ADS_DEVELOPER_TOKEN", "secret_dev_tok_9876")
    resp_qps = httpx.Response(
        429,
        headers={"retry-after": "33"},
        json={
            "error": {
                "status": "RESOURCE_EXHAUSTED",
                "message": "Too many requests secret_dev_tok_9876",
                "details": [
                    {"errors": [{"errorCode": {"quotaError": "RESOURCE_TEMPORARILY_EXHAUSTED"}}]}
                ],
            }
        },
    )
    err_qps = translate_google_ads_error(resp_qps)
    assert err_qps.code == "GOOGLE_ADS_QPS_THROTTLED"
    assert err_qps.retry_after_seconds == 33
    assert "secret_dev_tok_9876" not in err_qps.message

    resp_daily = httpx.Response(
        429,
        json={
            "error": {
                "status": "RESOURCE_EXHAUSTED",
                "message": "Daily ops exhausted",
                "details": [{"errors": [{"errorCode": {"quotaError": "RESOURCE_EXHAUSTED"}}]}],
            }
        },
    )
    err_daily = translate_google_ads_error(resp_daily)
    assert err_daily.code == "GOOGLE_ADS_DAILY_QUOTA_EXHAUSTED"

    resp_test = httpx.Response(
        403,
        json={
            "error": {
                "status": "PERMISSION_DENIED",
                "message": "Only test accounts allowed",
                "details": [
                    {"errors": [{"errorCode": {"authorizationError": "TEST_ACCOUNT_ONLY"}}]}
                ],
            }
        },
    )
    err_test = translate_google_ads_error(resp_test)
    assert err_test.code == "GOOGLE_ADS_TEST_ACCESS_ONLY"
    assert err_test.status_code == 403


@pytest.mark.asyncio
async def test_google_ads_client_rest_headers_and_gaql_pagination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_ADS_DEVELOPER_TOKEN", "live_dev_token_abc")
    seen_headers: list[dict[str, str]] = []
    seen_bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(request.headers))
        if request.url.path.endswith("/customers:listAccessibleCustomers"):
            return httpx.Response(
                200,
                json={"resourceNames": ["customers/1112223334", "customers/5556667778"]},
            )
        body = json.loads(request.content.decode("utf-8"))
        seen_bodies.append(body)
        if request.url.path.endswith("/googleAds:search"):
            if not body.get("pageToken"):
                return httpx.Response(
                    200,
                    json={"results": [{"campaign": {"id": "1"}}], "nextPageToken": "tok_p2"},
                )
            return httpx.Response(200, json={"results": [{"campaign": {"id": "2"}}]})
        if request.url.path.endswith("/googleAds:searchStream"):
            return httpx.Response(
                200,
                json=[{"results": [{"customerClient": {"id": "5556667778", "manager": False}}]}],
            )
        if request.url.path.endswith("/campaigns:mutate"):
            return httpx.Response(
                200, json={"results": [{"resourceName": "customers/5556667778/campaigns/999"}]}
            )
        return httpx.Response(200, json={})

    client = GoogleAdsHttpClient(api_version="v26", transport=httpx.MockTransport(handler))
    res_names = await client.list_accessible_customers(access_token="access_tok_123")
    assert res_names == ["customers/1112223334", "customers/5556667778"]

    page1 = await client.search_gaql(
        customer_id="555-666-7778",
        login_customer_id="111-222-3334",
        access_token="access_tok_123",
        query="SELECT campaign.id FROM campaign",
    )
    assert page1["nextPageToken"] == "tok_p2"
    assert seen_headers[-1]["login-customer-id"] == "1112223334"
    assert seen_headers[-1]["developer-token"] == "live_dev_token_abc"

    stream_rows = await client.search_gaql_stream(
        customer_id="1112223334",
        access_token="access_tok_123",
        query="SELECT customer_client.id FROM customer_client",
    )
    assert len(stream_rows) == 1
    mut = await client.mutate_campaigns(
        customer_id="5556667778",
        login_customer_id="1112223334",
        access_token="access_tok_123",
        operations=[{"create": {"name": "Test Camp"}}],
    )
    assert mut["results"][0]["resourceName"].endswith("/999")
