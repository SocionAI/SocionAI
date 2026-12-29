"""
Google Analytics 4 (GA4) Channel Adapter implementing IntegrationProviderAdapterPort.
Supports Google OAuth 2.0 + PKCE, Admin API v1beta account/property/stream/custom metadata
discovery, Data API v1beta runReport/runRealtimeReport/checkCompatibility/getMetadata,
quota/thresholding/sampling visibility, and deterministic sandbox simulation.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import status

from app.core.config import get_settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.google_analytics.client import (
    GoogleAnalyticsHttpClient,
    GoogleAnalyticsProviderException,
)
from app.modules.integrations.google_analytics.validators import (
    GA4_DEFAULT_SCOPES,
    normalize_account_id,
    normalize_property_id,
    validate_custom_report_fields,
)
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.ports.base import (
    CapabilitySpec,
    ConnectionHealthResult,
    DiscoveredExternalAccount,
    IntegrationProviderAdapterPort,
    OAuthTokenBundle,
    SyncPageResult,
    WebhookVerificationResult,
)


def _seed_numeric_id(seed: str, length: int = 9) -> str:
    digest = int(hashlib.sha256(seed.encode("utf-8")).hexdigest(), 16)
    raw = str(digest % (10**length)).zfill(length)
    return "4" + raw[1:]


def _sandbox_account_summaries(access_token: str) -> list[dict[str, Any]]:
    acct_id = _seed_numeric_id(f"ga4_acct:{access_token}", 8)
    prop_web_id = _seed_numeric_id(f"ga4_prop_web:{access_token}", 9)
    prop_emea_id = _seed_numeric_id(f"ga4_prop_emea:{access_token}", 9)
    return [
        {
            "name": f"accountSummaries/{acct_id}",
            "account": f"accounts/{acct_id}",
            "displayName": "SocionAI Digital Analytics Enterprise",
            "propertySummaries": [
                {
                    "property": f"properties/{prop_web_id}",
                    "displayName": "SocionAI Global Storefront (US Web + App)",
                    "propertyType": "PROPERTY_TYPE_ORDINARY",
                    "parent": f"accounts/{acct_id}",
                    "currencyCode": "USD",
                    "timeZone": "America/New_York",
                    "industryCategory": "BUSINESS_AND_INDUSTRIAL_MARKETS",
                    "serviceLevel": "GOOGLE_ANALYTICS_STANDARD",
                    "ecommerceEnabled": True,
                    "googleSignalsActive": False,
                },
                {
                    "property": f"properties/{prop_emea_id}",
                    "displayName": "SocionAI EMEA Brand Portal",
                    "propertyType": "PROPERTY_TYPE_ORDINARY",
                    "parent": f"accounts/{acct_id}",
                    "currencyCode": "EUR",
                    "timeZone": "Europe/Berlin",
                    "industryCategory": "TECHNOLOGY",
                    "serviceLevel": "GOOGLE_ANALYTICS_STANDARD",
                    "ecommerceEnabled": False,
                    "googleSignalsActive": True,
                },
            ],
        }
    ]


class GoogleAnalyticsAdapter(IntegrationProviderAdapterPort):
    """Production-capable GA4 Data & Admin API v1beta adapter with deterministic sandbox."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self._sandbox_mode = (
            sandbox_mode
            if sandbox_mode is not None
            else (
                settings.ENABLE_SANDBOX_MODE
                or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            )
        )
        self._client = GoogleAnalyticsHttpClient(transport=transport)
        self._has_custom_transport = transport is not None

    def _use_mock(self, token: str = "") -> bool:
        if self._has_custom_transport:
            return False
        return self._sandbox_mode or token.startswith("mock_")

    def _check_sandbox_fault(self, token: str) -> str:
        scenario = get_settings().GOOGLE_ANALYTICS_SANDBOX_SCENARIO
        low = token.lower()
        if "revoked" in low or scenario == "revoked":
            raise GoogleAnalyticsProviderException(
                "Google Analytics OAuth token expired or revoked.",
                code="OAUTH_REVOKED",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        if "quota_exhausted" in low or scenario == "quota_exhausted":
            raise GoogleAnalyticsProviderException(
                "Google Analytics Data API property core quota exhausted (40,000 tokens/hr).",
                code="GA4_QUOTA_EXHAUSTED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                retry_after_seconds=3600,
            )
        if "insufficient_permissions" in low or scenario == "insufficient_permissions":
            raise GoogleAnalyticsProviderException(
                "Authenticated Google account lacks Viewer/Analyst access on the requested GA4 property.",
                code="GA4_INSUFFICIENT_PERMISSIONS",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if "no_properties" in low or scenario == "no_properties":
            return "no_properties"
        if "thresholded" in low or scenario == "thresholded":
            return "thresholded"
        if "ecommerce_disabled" in low or scenario == "ecommerce_disabled":
            return "ecommerce_disabled"
        return "healthy"

    # ── IntegrationProviderAdapterPort Methods ────────────────────────────────

    def get_authorization_url(
        self,
        *,
        provider_key: str,
        authorize_url: str,
        client_id: str,
        redirect_uri: str,
        state: str,
        scopes: list[str],
        code_challenge: str | None = None,
        nonce: str | None = None,
        extra_params: dict[str, Any] | None = None,
    ) -> str:
        query: dict[str, str] = {
            "client_id": client_id or get_settings().GOOGLE_CLIENT_ID or "mock_google_client_id",
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes or GA4_DEFAULT_SCOPES),
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
        if code_challenge:
            query["code_challenge"] = code_challenge
            query["code_challenge_method"] = "S256"
        if extra_params:
            for k, v in extra_params.items():
                query.setdefault(k, str(v))
        return f"{authorize_url}?{urlencode(query)}"

    async def exchange_authorization_code(
        self,
        *,
        provider_key: str,
        token_url: str,
        code: str,
        redirect_uri: str,
        client_id: str,
        client_secret: str,
        code_verifier: str | None = None,
        scopes: list[str] | None = None,
    ) -> OAuthTokenBundle:
        if self._use_mock(code):
            digest = hashlib.sha256(f"ga4:{code}".encode("utf-8")).hexdigest()[:16]
            return OAuthTokenBundle(
                access_token=f"mock_ga4_at_{digest}",
                refresh_token=f"mock_ga4_rt_{digest}",
                token_type="Bearer",
                expires_in_seconds=3600,
                refresh_expires_in_seconds=None,
                granted_scopes=list(scopes or GA4_DEFAULT_SCOPES),
                raw_metadata={"sandbox": True},
            )
        payload = await self._client.exchange_code(
            token_url=token_url,
            client_id=client_id,
            client_secret=client_secret,
            code=code,
            redirect_uri=redirect_uri,
            code_verifier=code_verifier,
        )
        scopes_str = str(payload.get("scope", ""))
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token"),
            id_token=payload.get("id_token"),
            token_type=str(payload.get("token_type", "Bearer")),
            expires_in_seconds=int(payload.get("expires_in", 3600)),
            granted_scopes=scopes_str.split() if scopes_str else list(scopes or GA4_DEFAULT_SCOPES),
            raw_metadata=payload,
        )

    async def refresh_token(
        self,
        *,
        provider_key: str,
        token_url: str,
        refresh_token: str,
        client_id: str,
        client_secret: str,
    ) -> OAuthTokenBundle:
        if self._use_mock(refresh_token):
            self._check_sandbox_fault(refresh_token)
            digest = hashlib.sha256(f"ga4_ref:{refresh_token}".encode("utf-8")).hexdigest()[:16]
            return OAuthTokenBundle(
                access_token=f"mock_ga4_at_{digest}",
                refresh_token=refresh_token,
                token_type="Bearer",
                expires_in_seconds=3600,
                granted_scopes=list(GA4_DEFAULT_SCOPES),
                raw_metadata={"sandbox_refreshed": True},
            )
        payload = await self._client.refresh_access_token(
            token_url=token_url,
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
        )
        scopes_str = str(payload.get("scope", ""))
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token") or refresh_token,
            id_token=payload.get("id_token"),
            token_type=str(payload.get("token_type", "Bearer")),
            expires_in_seconds=int(payload.get("expires_in", 3600)),
            granted_scopes=scopes_str.split() if scopes_str else list(GA4_DEFAULT_SCOPES),
            raw_metadata=payload,
        )

    async def revoke_token(
        self,
        *,
        provider_key: str,
        revoke_url: str | None,
        token: str,
        client_id: str,
        client_secret: str,
    ) -> bool:
        if self._use_mock(token):
            return True
        if not revoke_url:
            return False
        return await self._client.revoke_token(revoke_url=revoke_url, token=token)

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        summaries = await self.list_account_summaries(access_token=access_token)
        if not summaries:
            return DiscoveredExternalAccount(
                provider_account_id="no_ga4_account",
                account_name="accounts/none",
                display_name="No Accessible GA4 Accounts",
                account_type="GA4_USER",
                granted_scopes=scopes,
            )
        first = summaries[0]
        aid = normalize_account_id(str(first.get("account", "")))
        return DiscoveredExternalAccount(
            provider_account_id=aid,
            account_name=f"accounts/{aid}",
            display_name=str(first.get("displayName", f"GA4 Account {aid}")),
            account_type="GA4_ACCOUNT",
            granted_scopes=scopes,
            provider_metadata=first,
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        summaries = await self.list_account_summaries(access_token=access_token)
        discovered: list[DiscoveredExternalAccount] = []
        for acct in summaries:
            raw_aid = str(acct.get("account", ""))
            aid = normalize_account_id(raw_aid) if raw_aid else "unknown"
            acct_name = str(acct.get("displayName", f"GA4 Account {aid}"))
            for prop in acct.get("propertySummaries", []):
                raw_pid = str(prop.get("property", ""))
                pid = normalize_property_id(raw_pid) if raw_pid else "unknown"
                discovered.append(
                    DiscoveredExternalAccount(
                        provider_account_id=pid,
                        account_name=f"properties/{pid}",
                        display_name=str(prop.get("displayName", f"Property {pid}")),
                        account_type="GA4_PROPERTY",
                        granted_scopes=scopes,
                        available_capabilities=["ga4.accounts.read", "ga4.reports.standard"],
                        provider_metadata={
                            "account_id": aid,
                            "account_display_name": acct_name,
                            "currency": str(prop.get("currencyCode", "USD")),
                            "timezone": str(prop.get("timeZone", "UTC")),
                            "property_type": prop.get("propertyType", "PROPERTY_TYPE_ORDINARY"),
                            "resource_name": f"properties/{pid}",
                        },
                    )
                )
        return discovered

    async def validate_connection(
        self,
        *,
        provider_key: str,
        access_token: str,
        token_expires_at: datetime | None,
    ) -> ConnectionHealthResult:
        now = datetime.now(timezone.utc)
        if token_expires_at is not None and token_expires_at <= now:
            return ConnectionHealthResult(
                healthy=False,
                status="TOKEN_EXPIRED",
                token_valid=False,
                sanitized_message="Google Analytics OAuth token has expired and requires refresh/reauth.",
                checked_at=now,
            )
        if self._use_mock(access_token):
            try:
                scenario = self._check_sandbox_fault(access_token)
            except GoogleAnalyticsProviderException as exc:
                return ConnectionHealthResult(
                    healthy=False,
                    status=exc.code,
                    token_valid=exc.status_code != status.HTTP_401_UNAUTHORIZED,
                    sanitized_message=exc.message,
                    checked_at=now,
                )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message=f"Google Analytics 4 Data & Admin API v1beta healthy ({scenario}).",
                checked_at=now,
            )
        try:
            summaries = await self._client.list_account_summaries(access_token=access_token)
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message=f"Verified {len(summaries)} accessible GA4 account summaries.",
                checked_at=now,
            )
        except GoogleAnalyticsProviderException as exc:
            return ConnectionHealthResult(
                healthy=False,
                status=exc.code,
                token_valid=exc.status_code != status.HTTP_401_UNAUTHORIZED,
                sanitized_message=exc.message,
                checked_at=now,
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        spec = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.GOOGLE_ANALYTICS.value)
        return list(spec.capabilities) if spec else []

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        return WebhookVerificationResult(
            is_valid=False,
            event_id="",
            event_type="UNSUPPORTED",
            sanitized_reason="Google Analytics 4 does not provide push webhooks; SocionAI uses quota-aware polling.",
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        if self._use_mock(access_token) and "simulate_rate_limit" in access_token:
            return SyncPageResult(
                items_processed=0,
                next_cursor=None,
                has_more=False,
                rate_limit_remaining=0,
                rate_limit_limit=100,
                retry_after_seconds=60,
                metadata={"simulated_429": True, "resource_type": resource_type},
            )
        if cursor == "page_2" and self._use_mock(access_token):
            discovered = await self.discover_accounts(
                provider_key=provider_key,
                access_token=access_token,
                scopes=list(GA4_DEFAULT_SCOPES),
            )
            return SyncPageResult(
                items_processed=len(discovered) if discovered else 2,
                next_cursor=None,
                has_more=False,
                rate_limit_remaining=39993,
                rate_limit_limit=40000,
                metadata={"resource_type": resource_type, "page": 2},
            )
        summaries = await self.list_account_summaries(access_token=access_token)
        discovered = await self.discover_accounts(
            provider_key=provider_key, access_token=access_token, scopes=list(GA4_DEFAULT_SCOPES)
        )
        first_page_count = len(summaries) + len(discovered)
        if self._use_mock(access_token) and first_page_count > 0:
            return SyncPageResult(
                items_processed=first_page_count,
                next_cursor="page_2",
                has_more=True,
                rate_limit_remaining=39995,
                rate_limit_limit=40000,
                metadata={"resource_type": resource_type, "page": 1},
            )
        return SyncPageResult(
            items_processed=first_page_count,
            next_cursor=None,
            has_more=False,
            rate_limit_remaining=39995,
            rate_limit_limit=40000,
            metadata={"resource_type": resource_type, "page": 1},
        )

    async def publish_post(
        self,
        *,
        provider_key: str,
        access_token: str,
        external_account_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        raise GoogleAnalyticsProviderException(
            "Google Analytics 4 is a read-only web/app analytics platform; social post publishing is unsupported.",
            code="UNSUPPORTED_PROVIDER_OPERATION",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    # ── Specialized GA4 Admin & Data API Operations ───────────────────────────

    async def list_account_summaries(self, *, access_token: str) -> list[dict[str, Any]]:
        if self._use_mock(access_token):
            scenario = self._check_sandbox_fault(access_token)
            if scenario == "no_properties":
                return []
            return _sandbox_account_summaries(access_token)
        return await self._client.list_account_summaries(access_token=access_token)

    async def fetch_property_admin_metadata(
        self, *, access_token: str, property_id: str, seed_summary: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        pid = normalize_property_id(property_id)
        if self._use_mock(access_token):
            scenario = self._check_sandbox_fault(access_token)
            summary = seed_summary or {}
            currency = str(summary.get("currencyCode", "USD"))
            is_ecommerce = (
                False
                if scenario == "ecommerce_disabled"
                else bool(summary.get("ecommerceEnabled", currency == "USD"))
            )
            signals_active = scenario == "thresholded" or bool(
                summary.get("googleSignalsActive", currency == "EUR")
            )
            created_iso = "2025-03-14T10:15:00Z"
            streams = [
                {
                    "name": f"properties/{pid}/dataStreams/71001",
                    "streamId": "71001",
                    "type": "WEB_DATA_STREAM",
                    "displayName": f"{summary.get('displayName', 'SocionAI')} Web Stream",
                    "createTime": created_iso,
                    "webStreamData": {
                        "measurementId": f"G-{pid[:8]}",
                        "defaultUri": (
                            "https://socionaigrowth.example.com"
                            if currency == "USD"
                            else "https://emea.socionaigrowth.example.com"
                        ),
                    },
                    "enhancedMeasurementEnabled": True,
                }
            ]
            if currency == "USD":
                streams.append(
                    {
                        "name": f"properties/{pid}/dataStreams/71002",
                        "streamId": "71002",
                        "type": "IOS_APP_DATA_STREAM",
                        "displayName": "SocionAI Growth iOS App",
                        "createTime": created_iso,
                        "iosAppStreamData": {
                            "firebaseAppId": f"1:8001122:ios:{pid[:6]}",
                            "bundleId": "com.socionai.growth.ios",
                        },
                        "enhancedMeasurementEnabled": False,
                    }
                )
            return {
                "property": {
                    "name": f"properties/{pid}",
                    "displayName": summary.get("displayName", f"GA4 Property {pid}"),
                    "propertyType": summary.get("propertyType", "PROPERTY_TYPE_ORDINARY"),
                    "serviceLevel": summary.get("serviceLevel", "GOOGLE_ANALYTICS_STANDARD"),
                    "timeZone": summary.get("timeZone", "America/New_York"),
                    "currencyCode": currency,
                    "industryCategory": summary.get(
                        "industryCategory", "BUSINESS_AND_INDUSTRIAL_MARKETS"
                    ),
                    "createTime": created_iso,
                    "parent": summary.get("parent", f"accounts/{pid[:6]}"),
                },
                "dataStreams": streams,
                "customDimensions": [
                    {
                        "name": f"properties/{pid}/customDimensions/cd1",
                        "parameterName": "plan_tier",
                        "apiName": "customUser:plan_tier",
                        "displayName": "Plan Tier",
                        "scope": "USER",
                    },
                    {
                        "name": f"properties/{pid}/customDimensions/cd2",
                        "parameterName": "branch_code",
                        "apiName": "customEvent:branch_code",
                        "displayName": "Branch Code",
                        "scope": "EVENT",
                    },
                ],
                "customMetrics": [
                    {
                        "name": f"properties/{pid}/customMetrics/cm1",
                        "parameterName": "lead_score",
                        "apiName": "customEvent:lead_score",
                        "displayName": "Lead Quality Score",
                        "measurementUnit": "STANDARD",
                    }
                ],
                "keyEvents": [
                    {
                        "name": f"properties/{pid}/keyEvents/generate_lead",
                        "eventName": "generate_lead",
                        "countingMethod": "ONCE_PER_EVENT",
                    },
                    {
                        "name": f"properties/{pid}/keyEvents/purchase",
                        "eventName": "purchase",
                        "countingMethod": "ONCE_PER_EVENT",
                    },
                ],
                "googleAdsLinks": (
                    [
                        {
                            "name": f"properties/{pid}/googleAdsLinks/link1",
                            "customerId": "5556667778",
                            "adsPersonalizationEnabled": True,
                            "canManageClients": False,
                        }
                    ]
                    if currency == "USD"
                    else []
                ),
                "dataRetentionSettings": {
                    "name": f"properties/{pid}/dataRetentionSettings",
                    "eventDataRetention": "FOURTEEN_MONTHS",
                    "resetUserDataOnNewActivity": True,
                },
                "ecommerceEnabled": is_ecommerce,
                "googleSignalsActive": signals_active,
            }

        prop = await self._client.get_property(access_token=access_token, property_id=pid)
        streams = await self._client.list_data_streams(access_token=access_token, property_id=pid)
        cust_dims = await self._client.list_custom_dimensions(
            access_token=access_token, property_id=pid
        )
        cust_mets = await self._client.list_custom_metrics(
            access_token=access_token, property_id=pid
        )
        key_evts = await self._client.list_key_events(access_token=access_token, property_id=pid)
        ads_links = await self._client.list_google_ads_links(
            access_token=access_token, property_id=pid
        )
        retention = await self._client.get_data_retention_settings(
            access_token=access_token, property_id=pid
        )
        return {
            "property": prop,
            "dataStreams": streams,
            "customDimensions": cust_dims,
            "customMetrics": cust_mets,
            "keyEvents": key_evts,
            "googleAdsLinks": ads_links,
            "dataRetentionSettings": retention,
            "ecommerceEnabled": any(
                k.get("eventName") == "purchase" for k in key_evts if isinstance(k, dict)
            ),
            "googleSignalsActive": False,
        }

    async def check_report_compatibility(
        self,
        *,
        access_token: str,
        property_id: str,
        dimensions: list[str],
        metrics: list[str],
        custom_dimensions: list[dict[str, Any]] | None = None,
        custom_metrics: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        pid = normalize_property_id(property_id)
        warnings = validate_custom_report_fields(
            dimensions=dimensions,
            metrics=metrics,
            custom_dimensions=custom_dimensions,
            custom_metrics=custom_metrics,
        )
        if self._use_mock(access_token):
            self._check_sandbox_fault(access_token)
            return {
                "compatible": True,
                "dimensionCompatibilities": [
                    {"dimensionMetadata": {"apiName": d}, "compatibility": "COMPATIBLE"}
                    for d in dimensions
                ],
                "metricCompatibilities": [
                    {"metricMetadata": {"apiName": m}, "compatibility": "COMPATIBLE"}
                    for m in metrics
                ],
                "warnings": warnings,
            }
        res = await self._client.check_compatibility(
            access_token=access_token,
            property_id=pid,
            dimensions=dimensions,
            metrics=metrics,
        )
        incompat_dims = [
            d.get("dimensionMetadata", {}).get("apiName")
            for d in res.get("dimensionCompatibilities", [])
            if d.get("compatibility") != "COMPATIBLE"
        ]
        incompat_mets = [
            m.get("metricMetadata", {}).get("apiName")
            for m in res.get("metricCompatibilities", [])
            if m.get("compatibility") != "COMPATIBLE"
        ]
        return {
            "compatible": not incompat_dims and not incompat_mets,
            "incompatible_dimensions": incompat_dims,
            "incompatible_metrics": incompat_mets,
            "warnings": warnings,
            "raw": res,
        }

    async def run_report(
        self,
        *,
        access_token: str,
        property_id: str,
        dimensions: list[str],
        metrics: list[str],
        start_date: str,
        end_date: str,
        dimension_filter: dict[str, Any] | None = None,
        order_bys: list[dict[str, Any]] | None = None,
        row_limit: int = 100,
        offset: int = 0,
        property_currency: str = "USD",
        property_timezone: str = "UTC",
        ecommerce_enabled: bool = True,
        google_signals_active: bool = False,
    ) -> dict[str, Any]:
        pid = normalize_property_id(property_id)
        if self._use_mock(access_token):
            scenario = self._check_sandbox_fault(access_token)
            thresholded = scenario == "thresholded" or google_signals_active
            ecom_on = ecommerce_enabled and scenario != "ecommerce_disabled"
            rows = _build_sandbox_report_rows(
                property_id=pid,
                dimensions=dimensions,
                metrics=metrics,
                start_date=start_date,
                end_date=end_date,
                ecommerce_enabled=ecom_on,
                row_limit=row_limit,
                offset=offset,
            )
            return {
                "rows": rows,
                "rowCount": len(rows),
                "metadata": {
                    "currencyCode": property_currency,
                    "timeZone": property_timezone,
                    "subjectToThresholding": thresholded,
                    "samplingMetadatas": [],
                    "dataLossFromOtherRow": thresholded,
                },
                "quota": {
                    "core_tokens_consumed": 4,
                    "core_tokens_remaining": 39996,
                    "daily_tokens_remaining": 199996,
                },
            }

        payload: dict[str, Any] = {
            "dateRanges": [{"startDate": start_date, "endDate": end_date}],
            "dimensions": [{"name": d} for d in dimensions],
            "metrics": [{"name": m} for m in metrics],
            "limit": str(row_limit),
            "offset": str(offset),
        }
        if dimension_filter:
            payload["dimensionFilter"] = {
                "filter": {
                    "fieldName": dimension_filter["field_name"],
                    "stringFilter": {
                        "matchType": dimension_filter.get("match_type", "EXACT").upper(),
                        "value": str(dimension_filter["value"]),
                    },
                }
            }
        if order_bys:
            converted_orders: list[dict[str, Any]] = []
            for ob in order_bys:
                desc_flag = str(ob.get("direction", "DESCENDING")).upper() == "DESCENDING"
                fn = str(ob["field_name"])
                if fn in metrics:
                    converted_orders.append({"metric": {"metricName": fn}, "desc": desc_flag})
                else:
                    converted_orders.append({"dimension": {"dimensionName": fn}, "desc": desc_flag})
            payload["orderBys"] = converted_orders

        raw = await self._client.run_report(
            access_token=access_token, property_id=pid, payload=payload
        )
        return _normalize_data_api_response(raw, metrics=metrics, dimensions=dimensions)

    async def run_realtime_report(
        self,
        *,
        access_token: str,
        property_id: str,
        dimensions: list[str],
        metrics: list[str],
        row_limit: int = 50,
    ) -> dict[str, Any]:
        pid = normalize_property_id(property_id)
        if self._use_mock(access_token):
            self._check_sandbox_fault(access_token)
            rows = _build_sandbox_realtime_rows(
                dimensions=dimensions, metrics=metrics, row_limit=row_limit
            )
            return {
                "rows": rows,
                "rowCount": len(rows),
                "metadata": {"windowMinutes": 30, "realtimeOnly": True},
                "quota": {
                    "realtime_tokens_consumed": 2,
                    "realtime_tokens_remaining": 39998,
                },
            }

        payload = {
            "dimensions": [{"name": d} for d in dimensions],
            "metrics": [{"name": m} for m in metrics],
            "limit": row_limit,
        }
        raw = await self._client.run_realtime_report(
            access_token=access_token, property_id=pid, payload=payload
        )
        return _normalize_data_api_response(
            raw, metrics=metrics, dimensions=dimensions, is_realtime=True
        )


def _normalize_data_api_response(
    raw: dict[str, Any],
    *,
    dimensions: list[str],
    metrics: list[str],
    is_realtime: bool = False,
) -> dict[str, Any]:
    dim_headers = [
        h.get("name", d) for h, d in zip(raw.get("dimensionHeaders", []), dimensions, strict=False)
    ] or dimensions
    met_headers = [
        h.get("name", m) for h, m in zip(raw.get("metricHeaders", []), metrics, strict=False)
    ] or metrics

    rows_out: list[dict[str, Any]] = []
    for r in raw.get("rows", []):
        dims = {
            name: val.get("value", "")
            for name, val in zip(dim_headers, r.get("dimensionValues", []), strict=False)
        }
        mets = {
            name: val.get("value", "0")
            for name, val in zip(met_headers, r.get("metricValues", []), strict=False)
        }
        rows_out.append({"dimensions": dims, "metrics": mets})

    pq = raw.get("propertyQuota", {})
    meta = raw.get("metadata", {})
    if is_realtime:
        quota_out = {
            "realtime_tokens_consumed": int(pq.get("tokensPerHour", {}).get("consumed", 1)),
            "realtime_tokens_remaining": pq.get("tokensPerHour", {}).get("remaining"),
        }
    else:
        quota_out = {
            "core_tokens_consumed": int(pq.get("tokensPerHour", {}).get("consumed", 1)),
            "core_tokens_remaining": pq.get("tokensPerHour", {}).get("remaining"),
            "daily_tokens_remaining": pq.get("tokensPerDay", {}).get("remaining"),
        }

    return {
        "rows": rows_out,
        "rowCount": int(raw.get("rowCount", len(rows_out))),
        "metadata": {
            "currencyCode": meta.get("currencyCode", "USD"),
            "timeZone": meta.get("timeZone", "UTC"),
            "subjectToThresholding": bool(meta.get("subjectToThresholding", False)),
            "samplingMetadatas": meta.get("samplingMetadatas", []),
            "dataLossFromOtherRow": bool(meta.get("dataLossFromOtherRow", False)),
        },
        "quota": quota_out,
    }


def _build_sandbox_report_rows(
    *,
    property_id: str,
    dimensions: list[str],
    metrics: list[str],
    start_date: str,
    end_date: str,
    ecommerce_enabled: bool,
    row_limit: int,
    offset: int,
) -> list[dict[str, Any]]:
    seed_rows: list[tuple[dict[str, str], dict[str, str]]] = [
        (
            {
                "date": end_date.replace("-", ""),
                "yearMonth": end_date[:7].replace("-", ""),
                "sessionSource": "google",
                "sessionMedium": "cpc",
                "sessionSourceMedium": "google / cpc",
                "sessionCampaignName": "Q4 Enterprise Search Growth",
                "sessionCampaignId": "214908112",
                "sessionDefaultChannelGroup": "Paid Search",
                "sessionGoogleAdsCampaignName": "Q4 Enterprise Search Growth",
                "sessionGoogleAdsCampaignId": "214908112",
                "sessionGoogleAdsAdGroupName": "Core Intent Group",
                "sessionGoogleAdsKeyword": "enterprise marketing automation",
                "firstUserSource": "google",
                "firstUserMedium": "cpc",
                "firstUserCampaignName": "Q4 Enterprise Search Growth",
                "firstUserDefaultChannelGroup": "Paid Search",
                "deviceCategory": "desktop",
                "operatingSystem": "Windows",
                "browser": "Chrome",
                "country": "United States",
                "countryId": "US",
                "region": "New York",
                "city": "New York",
                "landingPage": "/solutions/enterprise",
                "landingPagePlusQueryString": "/solutions/enterprise?utm_source=google&utm_medium=cpc",
                "pagePath": "/solutions/enterprise",
                "pagePathPlusQueryString": "/solutions/enterprise",
                "pageTitle": "SocionAI Enterprise Solutions",
                "eventName": "generate_lead",
                "itemId": "SKU-ENT-01",
                "itemName": "SocionAI Annual Growth Suite",
                "itemBrand": "SocionAI",
                "itemCategory": "SaaS Subscriptions",
            },
            {
                "activeUsers": "1420",
                "totalUsers": "1580",
                "newUsers": "1110",
                "returningUsers": "470",
                "sessions": "1940",
                "engagedSessions": "1415",
                "engagementRate": "0.729381",
                "bounceRate": "0.270619",
                "userEngagementDuration": "218400",
                "averageSessionDuration": "154.25",
                "screenPageViews": "5120",
                "screenPageViewsPerSession": "2.639175",
                "eventCount": "14800",
                "eventsPerSession": "7.628866",
                "eventValue": "9450.00" if ecommerce_enabled else "0.00",
                "keyEvents": "86",
                "sessionKeyEventRate": "0.044330",
                "userKeyEventRate": "0.060563",
                "ecommercePurchases": "24" if ecommerce_enabled else "0",
                "purchaseRevenue": "9450.00" if ecommerce_enabled else "0.00",
                "totalRevenue": "9450.00" if ecommerce_enabled else "0.00",
                "itemsPurchased": "28" if ecommerce_enabled else "0",
                "itemsAddedToCart": "64" if ecommerce_enabled else "0",
                "itemsCheckedOut": "39" if ecommerce_enabled else "0",
                "itemsViewed": "410" if ecommerce_enabled else "0",
                "itemRevenue": "9450.00" if ecommerce_enabled else "0.00",
                "addToCarts": "64" if ecommerce_enabled else "0",
                "checkouts": "39" if ecommerce_enabled else "0",
                "advertiserAdClicks": "680",
                "advertiserAdCost": "1240.50",
                "advertiserAdImpressions": "18400",
                "returnOnAdSpend": "7.617896",
            },
        ),
        (
            {
                "date": start_date.replace("-", ""),
                "yearMonth": start_date[:7].replace("-", ""),
                "sessionSource": "linkedin.com",
                "sessionMedium": "social",
                "sessionSourceMedium": "linkedin.com / social",
                "sessionCampaignName": "B2B Thought Leadership",
                "sessionCampaignId": "social_li_01",
                "sessionDefaultChannelGroup": "Organic Social",
                "sessionGoogleAdsCampaignName": "(not set)",
                "sessionGoogleAdsCampaignId": "(not set)",
                "sessionGoogleAdsAdGroupName": "(not set)",
                "sessionGoogleAdsKeyword": "(not set)",
                "firstUserSource": "linkedin.com",
                "firstUserMedium": "social",
                "firstUserCampaignName": "B2B Thought Leadership",
                "firstUserDefaultChannelGroup": "Organic Social",
                "deviceCategory": "mobile",
                "operatingSystem": "iOS",
                "browser": "Safari",
                "country": "Germany",
                "countryId": "DE",
                "region": "Berlin",
                "city": "Berlin",
                "landingPage": "/blog/ai-marketing",
                "landingPagePlusQueryString": "/blog/ai-marketing?utm_source=linkedin&utm_medium=social",
                "pagePath": "/blog/ai-marketing",
                "pagePathPlusQueryString": "/blog/ai-marketing",
                "pageTitle": "AI Growth Playbook",
                "eventName": "page_view",
                "itemId": "SKU-PRO-02",
                "itemName": "Partner Agency Add-on",
                "itemBrand": "SocionAI",
                "itemCategory": "Add-ons",
            },
            {
                "activeUsers": "890",
                "totalUsers": "960",
                "newUsers": "640",
                "returningUsers": "320",
                "sessions": "1150",
                "engagedSessions": "780",
                "engagementRate": "0.678261",
                "bounceRate": "0.321739",
                "userEngagementDuration": "112500",
                "averageSessionDuration": "126.40",
                "screenPageViews": "2840",
                "screenPageViewsPerSession": "2.469565",
                "eventCount": "7400",
                "eventsPerSession": "6.434783",
                "eventValue": "2950.00" if ecommerce_enabled else "0.00",
                "keyEvents": "32",
                "sessionKeyEventRate": "0.027826",
                "userKeyEventRate": "0.035955",
                "ecommercePurchases": "9" if ecommerce_enabled else "0",
                "purchaseRevenue": "2950.00" if ecommerce_enabled else "0.00",
                "totalRevenue": "2950.00" if ecommerce_enabled else "0.00",
                "itemsPurchased": "11" if ecommerce_enabled else "0",
                "itemsAddedToCart": "28" if ecommerce_enabled else "0",
                "itemsCheckedOut": "14" if ecommerce_enabled else "0",
                "itemsViewed": "230" if ecommerce_enabled else "0",
                "itemRevenue": "2950.00" if ecommerce_enabled else "0.00",
                "addToCarts": "28" if ecommerce_enabled else "0",
                "checkouts": "14" if ecommerce_enabled else "0",
                "advertiserAdClicks": "0",
                "advertiserAdCost": "0.00",
                "advertiserAdImpressions": "0",
                "returnOnAdSpend": "0.000000",
            },
        ),
    ]
    sliced = seed_rows[offset : offset + row_limit]
    out: list[dict[str, Any]] = []
    for dim_pool, met_pool in sliced:
        out.append(
            {
                "dimensions": {
                    d: dim_pool.get(d, f"mock_{d}_{property_id[:4]}") for d in dimensions
                },
                "metrics": {m: met_pool.get(m, "0") for m in metrics},
            }
        )
    return out


def _build_sandbox_realtime_rows(
    *, dimensions: list[str], metrics: list[str], row_limit: int
) -> list[dict[str, Any]]:
    seed_rows = [
        (
            {
                "minutesAgo": "02",
                "country": "United States",
                "countryId": "US",
                "city": "New York",
                "deviceCategory": "desktop",
                "unifiedScreenName": "SocionAI Enterprise Solutions",
                "eventName": "page_view",
                "platform": "web",
            },
            {
                "activeUsers": "34",
                "screenPageViews": "61",
                "eventCount": "148",
                "keyEvents": "3",
            },
        ),
        (
            {
                "minutesAgo": "08",
                "country": "United Kingdom",
                "countryId": "GB",
                "city": "London",
                "deviceCategory": "mobile",
                "unifiedScreenName": "Pricing & Plans",
                "eventName": "generate_lead",
                "platform": "web",
            },
            {
                "activeUsers": "19",
                "screenPageViews": "32",
                "eventCount": "74",
                "keyEvents": "2",
            },
        ),
    ]
    return [
        {
            "dimensions": {d: dp.get(d, "(not set)") for d in dimensions},
            "metrics": {m: mp.get(m, "0") for m in metrics},
        }
        for dp, mp in seed_rows[:row_limit]
    ]
