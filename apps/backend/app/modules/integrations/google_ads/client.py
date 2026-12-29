"""
Official Google Ads REST API v26 Client (async httpx).
Handles customers:listAccessibleCustomers, paginated googleAds:search (pageToken) & searchStream,
CampaignBudget/Campaign/AdGroup/AdGroupAd/AdGroupCriterion/CampaignCriterion mutates,
login-customer-id MCC header injection, optional legacy developer-token masking,
and QuotaError (RESOURCE_EXHAUSTED vs RESOURCE_TEMPORARILY_EXHAUSTED) translation.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.modules.integrations.google_ads.validators import (
    get_optional_developer_token_from_env,
    mask_google_ads_secrets,
    normalize_customer_id,
)


class GoogleAdsProviderException(BasePlatformException):
    """Normalized exception translating Google Ads REST v26 error payloads."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "GOOGLE_ADS_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        gads_error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        payload_details = dict(details or {})
        if retry_after_seconds is not None:
            payload_details["retry_after_seconds"] = retry_after_seconds
        if gads_error_code:
            payload_details["gads_error_code"] = gads_error_code
        super().__init__(
            message=mask_google_ads_secrets(message),
            code=code,
            status_code=status_code,
            details=payload_details,
        )
        self.retry_after_seconds = retry_after_seconds
        self.gads_error_code = gads_error_code


def translate_google_ads_error(response: httpx.Response) -> GoogleAdsProviderException:
    """Translates Google Ads v26 error JSON into normalized SocionAI exceptions."""
    retry_after_raw = response.headers.get("retry-after") or response.headers.get("Retry-After")
    retry_after = int(retry_after_raw) if retry_after_raw and retry_after_raw.isdigit() else None
    try:
        body = response.json()
    except Exception:
        body = {"error": {"message": response.text[:300] or "Upstream Google Ads API error"}}

    err = body.get("error", {}) if isinstance(body, dict) else {}
    raw_msg = mask_google_ads_secrets(str(err.get("message") or "Google Ads API request failed."))
    err_status = str(err.get("status") or "").upper()
    gads_codes: list[str] = []
    for det in err.get("details") or []:
        for e_item in det.get("errors") or []:
            ec = e_item.get("errorCode") or {}
            for k, v in ec.items():
                gads_codes.append(f"{k}:{v}")
    top_code = gads_codes[0] if gads_codes else err_status or None
    joined_codes = " ".join(gads_codes).upper()

    if response.status_code == 401 or err_status == "UNAUTHENTICATED":
        return GoogleAdsProviderException(
            "Google Ads OAuth access token is expired or revoked. Reauthorization required.",
            code="GOOGLE_ADS_UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            gads_error_code=top_code,
        )

    if (
        response.status_code == 429
        or err_status == "RESOURCE_EXHAUSTED"
        or "RESOURCE_TEMPORARILY_EXHAUSTED" in joined_codes
        or "RESOURCE_EXHAUSTED" in joined_codes
    ):
        is_temp = "RESOURCE_TEMPORARILY_EXHAUSTED" in joined_codes or retry_after is not None
        return GoogleAdsProviderException(
            (
                f"Google Ads QPS velocity throttle active (RESOURCE_TEMPORARILY_EXHAUSTED). Retry in {retry_after or 60}s."
                if is_temp
                else "Google Ads daily Cloud Project operation quota exhausted (RESOURCE_EXHAUSTED)."
            ),
            code="GOOGLE_ADS_QPS_THROTTLED" if is_temp else "GOOGLE_ADS_DAILY_QUOTA_EXHAUSTED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or (60 if is_temp else 3600),
            gads_error_code=top_code or "RESOURCE_EXHAUSTED",
        )

    if (
        response.status_code == 403
        or "PERMISSION_DENIED" in err_status
        or "USER_PERMISSION_DENIED" in joined_codes
    ):
        if "TEST_ACCOUNT_ONLY" in joined_codes or "DEVELOPER_TOKEN" in joined_codes:
            return GoogleAdsProviderException(
                "Google Cloud Project access level is restricted to Test Accounts only; apply for Explorer/Basic/Standard access for production customer IDs.",
                code="GOOGLE_ADS_TEST_ACCESS_ONLY",
                status_code=status.HTTP_403_FORBIDDEN,
                gads_error_code=top_code,
            )
        return GoogleAdsProviderException(
            f"Google Ads permission denied (check user role or MCC login-customer-id): {raw_msg}",
            code="GOOGLE_ADS_PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
            gads_error_code=top_code,
        )

    if "OPERATION_NOT_PERMITTED_FOR_CAMPAIGN_TYPE" in joined_codes:
        return GoogleAdsProviderException(
            f"Unsupported campaign structure or bidding operation: {raw_msg}",
            code="GOOGLE_ADS_UNSUPPORTED_FOR_CAMPAIGN_TYPE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            gads_error_code=top_code,
        )

    if response.status_code == 400:
        return GoogleAdsProviderException(
            f"Google Ads validation error: {raw_msg}",
            code="GOOGLE_ADS_BAD_REQUEST",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            gads_error_code=top_code,
        )

    return GoogleAdsProviderException(
        f"Google Ads API upstream failure ({response.status_code}): {raw_msg}",
        code="GOOGLE_ADS_UPSTREAM_ERROR",
        status_code=status.HTTP_502_BAD_GATEWAY,
        gads_error_code=top_code,
    )


class GoogleAdsHttpClient:
    """Async httpx REST client for Google Ads API v26."""

    def __init__(
        self,
        *,
        api_version: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        settings = get_settings()
        self.api_version = api_version or settings.GOOGLE_ADS_API_VERSION
        self.base_url = (base_url or settings.GOOGLE_ADS_API_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.transport = transport

    def _endpoint(self, path: str) -> str:
        clean = path.lstrip("/")
        return f"{self.base_url}/{self.api_version}/{clean}"

    def build_headers(
        self,
        *,
        access_token: str,
        login_customer_id: str | None = None,
    ) -> dict[str, str]:
        headers: dict[str, str] = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        if login_customer_id:
            headers["login-customer-id"] = normalize_customer_id(login_customer_id)
        # Optional legacy header only when explicitly configured; ignored by Google post-Sep 2026
        dev_tok = get_optional_developer_token_from_env()
        if dev_tok and not dev_tok.startswith("mock_"):
            headers["developer-token"] = dev_tok
        return headers

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        access_token: str,
        login_customer_id: str | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        url = self._endpoint(path)
        headers = self.build_headers(access_token=access_token, login_customer_id=login_customer_id)
        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            resp = await client.request(method, url, headers=headers, json=json_body)
        if resp.status_code >= 400:
            raise translate_google_ads_error(resp)
        return resp.json() if resp.content else {}

    async def list_accessible_customers(self, *, access_token: str) -> list[str]:
        data = await self._request_json(
            "GET",
            "customers:listAccessibleCustomers",
            access_token=access_token,
        )
        return [str(r) for r in (data.get("resourceNames") or [])]

    async def search_gaql(
        self,
        *,
        customer_id: str,
        access_token: str,
        query: str,
        login_customer_id: str | None = None,
        page_token: str | None = None,
        page_size: int = 1000,
    ) -> dict[str, Any]:
        cid = normalize_customer_id(customer_id)
        payload: dict[str, Any] = {"query": query, "pageSize": min(10000, max(1, page_size))}
        if page_token:
            payload["pageToken"] = page_token
        return await self._request_json(
            "POST",
            f"customers/{cid}/googleAds:search",
            access_token=access_token,
            login_customer_id=login_customer_id,
            json_body=payload,
        )

    async def search_gaql_stream(
        self,
        *,
        customer_id: str,
        access_token: str,
        query: str,
        login_customer_id: str | None = None,
    ) -> list[dict[str, Any]]:
        cid = normalize_customer_id(customer_id)
        chunks = await self._request_json(
            "POST",
            f"customers/{cid}/googleAds:searchStream",
            access_token=access_token,
            login_customer_id=login_customer_id,
            json_body={"query": query},
        )
        rows: list[dict[str, Any]] = []
        if isinstance(chunks, list):
            for chunk in chunks:
                if isinstance(chunk, dict):
                    rows.extend(chunk.get("results") or [])
        elif isinstance(chunks, dict):
            rows.extend(chunks.get("results") or [])
        return rows

    async def mutate_service(
        self,
        *,
        customer_id: str,
        service_suffix: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
        validate_only: bool = False,
    ) -> dict[str, Any]:
        cid = normalize_customer_id(customer_id)
        body: dict[str, Any] = {"operations": operations}
        if validate_only:
            body["validateOnly"] = True
        return await self._request_json(
            "POST",
            f"customers/{cid}/{service_suffix}",
            access_token=access_token,
            login_customer_id=login_customer_id,
            json_body=body,
        )

    async def mutate_campaign_budgets(
        self,
        *,
        customer_id: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.mutate_service(
            customer_id=customer_id,
            service_suffix="campaignBudgets:mutate",
            access_token=access_token,
            operations=operations,
            login_customer_id=login_customer_id,
        )

    async def mutate_campaigns(
        self,
        *,
        customer_id: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.mutate_service(
            customer_id=customer_id,
            service_suffix="campaigns:mutate",
            access_token=access_token,
            operations=operations,
            login_customer_id=login_customer_id,
        )

    async def mutate_ad_groups(
        self,
        *,
        customer_id: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.mutate_service(
            customer_id=customer_id,
            service_suffix="adGroups:mutate",
            access_token=access_token,
            operations=operations,
            login_customer_id=login_customer_id,
        )

    async def mutate_ad_group_ads(
        self,
        *,
        customer_id: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.mutate_service(
            customer_id=customer_id,
            service_suffix="adGroupAds:mutate",
            access_token=access_token,
            operations=operations,
            login_customer_id=login_customer_id,
        )

    async def mutate_ad_group_criteria(
        self,
        *,
        customer_id: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.mutate_service(
            customer_id=customer_id,
            service_suffix="adGroupCriteria:mutate",
            access_token=access_token,
            operations=operations,
            login_customer_id=login_customer_id,
        )

    async def mutate_campaign_criteria(
        self,
        *,
        customer_id: str,
        access_token: str,
        operations: list[dict[str, Any]],
        login_customer_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.mutate_service(
            customer_id=customer_id,
            service_suffix="campaignCriteria:mutate",
            access_token=access_token,
            operations=operations,
            login_customer_id=login_customer_id,
        )
