"""
Google Ads API v26 Channel Adapter implementing IntegrationProviderAdapterPort.
Supports Google OAuth 2.0 + PKCE, MCC & child customer account discovery via
listAccessibleCustomers + customer_client GAQL, budget/campaign/ad-group/ad/keyword mutations,
read-only conversion_action discovery, currency-scoped GAQL reporting, and deterministic sandbox mode.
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
from app.modules.integrations.google_ads.client import (
    GoogleAdsHttpClient,
    GoogleAdsProviderException,
    translate_google_ads_error,
)
from app.modules.integrations.google_ads.validators import (
    GOOGLE_ADS_DEFAULT_SCOPES,
    normalize_customer_id,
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


def _seed_digits(seed: str, length: int = 10) -> str:
    h = int(hashlib.sha256(seed.encode("utf-8")).hexdigest(), 16)
    base = str(h % (10**length)).zfill(length)
    return "1" + base[1:] if base.startswith("0") else base


def _default_sandbox_customers(access_token: str) -> list[dict[str, Any]]:
    mcc_id = _seed_digits(f"mcc:{access_token}")
    usd_id = _seed_digits(f"usd:{access_token}")
    eur_id = _seed_digits(f"eur:{access_token}")
    return [
        {
            "customer_id": mcc_id,
            "resource_name": f"customers/{mcc_id}",
            "descriptive_name": "SocionAI Global Ads MCC Manager",
            "is_manager": True,
            "manager_customer_id": None,
            "login_customer_id": mcc_id,
            "hierarchy_level": 0,
            "currency_code": "USD",
            "time_zone": "America/New_York",
            "account_status": "ENABLED",
            "is_test_account": True,
            "billing_configured": True,
        },
        {
            "customer_id": usd_id,
            "resource_name": f"customers/{usd_id}",
            "descriptive_name": "SocionAI North America Search & PMax",
            "is_manager": False,
            "manager_customer_id": mcc_id,
            "login_customer_id": mcc_id,
            "hierarchy_level": 1,
            "currency_code": "USD",
            "time_zone": "America/New_York",
            "account_status": "ENABLED",
            "is_test_account": True,
            "billing_configured": True,
        },
        {
            "customer_id": eur_id,
            "resource_name": f"customers/{eur_id}",
            "descriptive_name": "SocionAI EMEA Demand Gen Account",
            "is_manager": False,
            "manager_customer_id": mcc_id,
            "login_customer_id": mcc_id,
            "hierarchy_level": 1,
            "currency_code": "EUR",
            "time_zone": "Europe/Berlin",
            "account_status": "ENABLED",
            "is_test_account": True,
            "billing_configured": False,
        },
    ]


class GoogleAdsAdapter(IntegrationProviderAdapterPort):
    """Unified Google Ads API v26 Adapter honoring ENABLE_SANDBOX_MODE strictly."""

    def __init__(
        self,
        *,
        sandbox_mode: bool = True,
        sandbox_scenario: str | None = None,
        client: GoogleAdsHttpClient | None = None,
    ):
        settings = get_settings()
        self.sandbox_mode = sandbox_mode
        self.sandbox_scenario = (sandbox_scenario or settings.GOOGLE_ADS_SANDBOX_SCENARIO).lower()
        self.client = client or GoogleAdsHttpClient()

    def _raise_if_error_scenario(self) -> None:
        sc = self.sandbox_scenario
        if sc == "rate_limited_daily":
            raise GoogleAdsProviderException(
                "Google Ads daily Cloud Project operation quota exhausted (RESOURCE_EXHAUSTED).",
                code="GOOGLE_ADS_DAILY_QUOTA_EXHAUSTED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                retry_after_seconds=3600,
                gads_error_code="QuotaError:RESOURCE_EXHAUSTED",
            )
        if sc == "qps_throttled":
            raise GoogleAdsProviderException(
                "Google Ads QPS velocity throttle active (RESOURCE_TEMPORARILY_EXHAUSTED).",
                code="GOOGLE_ADS_QPS_THROTTLED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                retry_after_seconds=45,
                gads_error_code="QuotaError:RESOURCE_TEMPORARILY_EXHAUSTED",
            )
        if sc == "unauthorized":
            raise GoogleAdsProviderException(
                "Google Ads OAuth access token is expired or revoked.",
                code="GOOGLE_ADS_UNAUTHORIZED",
                status_code=status.HTTP_401_UNAUTHORIZED,
                gads_error_code="AuthenticationError:OAUTH_TOKEN_REVOKED",
            )
        if sc == "test_only_restricted":
            raise GoogleAdsProviderException(
                "Cloud Project holds TEST access tier only; production customer ID access rejected.",
                code="GOOGLE_ADS_TEST_ACCESS_ONLY",
                status_code=status.HTTP_403_FORBIDDEN,
                gads_error_code="AuthorizationError:TEST_ACCOUNT_ONLY",
            )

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
        params: dict[str, Any] = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
            "scope": " ".join(scopes or GOOGLE_ADS_DEFAULT_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if nonce:
            params["nonce"] = nonce
        if extra_params:
            params.update(extra_params)
        return f"{authorize_url}?{urlencode(params)}"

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
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            digest = hashlib.sha256(code.encode("utf-8")).hexdigest()[:16]
            return OAuthTokenBundle(
                access_token=f"sandbox_gads_at_{digest}",
                refresh_token=f"sandbox_gads_rt_{digest}",
                token_type="Bearer",
                expires_in_seconds=3600,
                granted_scopes=list(scopes or GOOGLE_ADS_DEFAULT_SCOPES),
                provider_user_id=f"google_ads_user_{digest[:8]}",
                raw_metadata={
                    "project_access_level": get_settings().GOOGLE_ADS_PROJECT_ACCESS_LEVEL
                },
            )

        payload = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        if code_verifier:
            payload["code_verifier"] = code_verifier
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(token_url, data=payload)
        if resp.status_code >= 400:
            raise translate_google_ads_error(resp)
        data = resp.json()
        granted = str(data.get("scope") or "").split() or list(scopes or GOOGLE_ADS_DEFAULT_SCOPES)
        return OAuthTokenBundle(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            id_token=data.get("id_token"),
            token_type=data.get("token_type", "Bearer"),
            expires_in_seconds=int(data.get("expires_in", 3600)),
            granted_scopes=granted,
            raw_metadata={"project_access_level": get_settings().GOOGLE_ADS_PROJECT_ACCESS_LEVEL},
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
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            digest = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()[:16]
            return OAuthTokenBundle(
                access_token=f"sandbox_gads_at_ref_{digest}",
                refresh_token=refresh_token,
                token_type="Bearer",
                expires_in_seconds=3600,
                granted_scopes=list(GOOGLE_ADS_DEFAULT_SCOPES),
            )
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
            )
        if resp.status_code >= 400:
            raise translate_google_ads_error(resp)
        data = resp.json()
        return OAuthTokenBundle(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token") or refresh_token,
            token_type=data.get("token_type", "Bearer"),
            expires_in_seconds=int(data.get("expires_in", 3600)),
            granted_scopes=str(data.get("scope") or "").split(),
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
        if self.sandbox_mode:
            return True
        if not revoke_url:
            return False
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(revoke_url, params={"token": token})
        return resp.status_code in (200, 204)

    async def discover_hierarchy(
        self, *, access_token: str, login_customer_id: str | None = None
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            if self.sandbox_scenario == "no_accounts":
                return []
            items = _default_sandbox_customers(access_token)
            if self.sandbox_scenario == "suspended_account":
                for c in items:
                    if not c["is_manager"]:
                        c["account_status"] = "SUSPENDED"
            return items

        res_names = await self.client.list_accessible_customers(access_token=access_token)
        discovered: dict[str, dict[str, Any]] = {}
        gaql = (
            "SELECT customer_client.id, customer_client.client_customer, "
            "customer_client.descriptive_name, customer_client.currency_code, "
            "customer_client.time_zone, customer_client.manager, "
            "customer_client.status, customer_client.level, customer_client.test_account "
            "FROM customer_client"
        )
        for rname in res_names:
            root_cid = normalize_customer_id(rname.split("/")[-1])
            effective_login = (
                normalize_customer_id(login_customer_id) if login_customer_id else root_cid
            )
            rows = await self.client.search_gaql_stream(
                customer_id=root_cid,
                access_token=access_token,
                query=gaql,
                login_customer_id=effective_login,
            )
            for row in rows:
                cc = row.get("customerClient") or row.get("customer_client") or {}
                cid = normalize_customer_id(str(cc.get("id") or root_cid))
                lvl = int(cc.get("level") or 0)
                is_mgr = bool(cc.get("manager", False))
                discovered[cid] = {
                    "customer_id": cid,
                    "resource_name": cc.get("clientCustomer") or f"customers/{cid}",
                    "descriptive_name": cc.get("descriptiveName") or f"Google Ads {cid}",
                    "is_manager": is_mgr,
                    "manager_customer_id": root_cid if lvl > 0 else None,
                    "login_customer_id": effective_login,
                    "hierarchy_level": lvl,
                    "currency_code": str(cc.get("currencyCode") or "USD").upper(),
                    "time_zone": str(cc.get("timeZone") or "UTC"),
                    "account_status": str(cc.get("status") or "ENABLED").upper(),
                    "is_test_account": bool(cc.get("testAccount", False)),
                    "billing_configured": True,
                }
        return list(discovered.values())

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        items = await self.discover_hierarchy(access_token=access_token)
        if not items:
            return DiscoveredExternalAccount(
                provider_account_id="no_google_ads_customer",
                account_name="Google Ads Unlinked User",
                display_name="No Accessible Google Ads Accounts",
                account_type="GOOGLE_ADS_USER",
                granted_scopes=scopes,
            )
        top = items[0]
        return DiscoveredExternalAccount(
            provider_account_id=top["customer_id"],
            account_name=top["resource_name"],
            display_name=top["descriptive_name"],
            account_type="GOOGLE_ADS_MCC" if top["is_manager"] else "GOOGLE_ADS_CUSTOMER",
            granted_scopes=scopes,
            provider_metadata=top,
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        items = await self.discover_hierarchy(access_token=access_token)
        out: list[DiscoveredExternalAccount] = []
        for item in items:
            out.append(
                DiscoveredExternalAccount(
                    provider_account_id=item["customer_id"],
                    account_name=item["resource_name"],
                    display_name=item["descriptive_name"],
                    account_type="GOOGLE_ADS_MCC" if item["is_manager"] else "GOOGLE_ADS_CUSTOMER",
                    granted_scopes=scopes,
                    available_capabilities=[
                        "account.discovery",
                        "ads.reporting.gaql",
                        *(
                            []
                            if item["is_manager"]
                            else ["ads.campaigns.manage", "ads.budgets_bidding.manage"]
                        ),
                    ],
                    provider_metadata=item,
                )
            )
        return out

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
                sanitized_message="Google Ads OAuth token has expired and requires refresh/reauth.",
                checked_at=now,
            )
        try:
            items = await self.discover_hierarchy(access_token=access_token)
            if not items:
                return ConnectionHealthResult(
                    healthy=False,
                    status="NO_ACCOUNTS",
                    token_valid=True,
                    sanitized_message="OAuth valid, but no accessible Google Ads accounts discovered.",
                    checked_at=now,
                )
            suspended = any(i["account_status"] == "SUSPENDED" for i in items)
            if suspended:
                return ConnectionHealthResult(
                    healthy=False,
                    status="ACCOUNT_SUSPENDED",
                    token_valid=True,
                    sanitized_message="One or more linked Google Ads customer accounts are SUSPENDED.",
                    checked_at=now,
                    details={"accounts_count": len(items)},
                )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="Google Ads connection healthy.",
                checked_at=now,
                details={
                    "accounts_count": len(items),
                    "project_access_level": get_settings().GOOGLE_ADS_PROJECT_ACCESS_LEVEL,
                },
            )
        except GoogleAdsProviderException as exc:
            return ConnectionHealthResult(
                healthy=False,
                status=exc.code,
                token_valid=exc.status_code != status.HTTP_401_UNAUTHORIZED,
                sanitized_message=exc.message,
                checked_at=now,
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        spec = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.GOOGLE_ADS.value)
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
            sanitized_reason=(
                "Google Ads API does not emit HTTP push webhooks for campaign spend or metrics; "
                "SocionAI uses hourly GAQL polling."
            ),
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        accounts = await self.discover_hierarchy(access_token=access_token)
        return SyncPageResult(
            items_processed=len(accounts),
            has_more=False,
            next_cursor=None,
            metadata={
                "resource_type": resource_type,
                "customer_ids": [a["customer_id"] for a in accounts],
            },
        )

    # ── Domain Mutate & GAQL Reporting Operations (Live or Sandbox) ───────────

    async def upsert_budget_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
        name: str,
        amount_micros: int,
        delivery_method: str,
        explicitly_shared: bool,
        existing_resource_name: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            cid = normalize_customer_id(customer_id)
            bid = (
                existing_resource_name.split("/")[-1]
                if existing_resource_name
                else _seed_digits(f"budget:{cid}:{name}:{amount_micros}")
            )
            return {
                "external_budget_id": bid,
                "resource_name": existing_resource_name or f"customers/{cid}/campaignBudgets/{bid}",
            }

        payload = {
            "name": name,
            "amountMicros": str(amount_micros),
            "deliveryMethod": delivery_method,
            "explicitlyShared": explicitly_shared,
        }
        if existing_resource_name:
            payload["resourceName"] = existing_resource_name
            op = {"update": payload, "updateMask": "name,amountMicros,deliveryMethod"}
        else:
            op = {"create": payload}
        res = await self.client.mutate_campaign_budgets(
            customer_id=customer_id,
            login_customer_id=login_customer_id,
            access_token=access_token,
            operations=[op],
        )
        rname = (
            ((res.get("results") or [{}])[0]).get("resourceName")
            or f"customers/{customer_id}/campaignBudgets/unknown"
        )
        return {"external_budget_id": rname.split("/")[-1], "resource_name": rname}

    async def mutate_campaign_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
        payload: dict[str, Any],
        existing_resource_name: str | None = None,
        update_fields: list[str] | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            cid = normalize_customer_id(customer_id)
            camp_id = (
                existing_resource_name.split("/")[-1]
                if existing_resource_name
                else _seed_digits(
                    f"camp:{cid}:{payload.get('name', '')}:{datetime.now(timezone.utc).isoformat()}"
                )
            )
            return {
                "external_campaign_id": camp_id,
                "resource_name": existing_resource_name or f"customers/{cid}/campaigns/{camp_id}",
                "serving_status": "SERVING" if payload.get("status") == "ENABLED" else "NONE",
            }

        op = (
            {
                "update": {**payload, "resourceName": existing_resource_name},
                "updateMask": ",".join(update_fields or ["name", "status"]),
            }
            if existing_resource_name
            else {"create": payload}
        )
        res = await self.client.mutate_campaigns(
            customer_id=customer_id,
            login_customer_id=login_customer_id,
            access_token=access_token,
            operations=[op],
        )
        rname = (
            ((res.get("results") or [{}])[0]).get("resourceName")
            or f"customers/{customer_id}/campaigns/unknown"
        )
        return {
            "external_campaign_id": rname.split("/")[-1],
            "resource_name": rname,
            "serving_status": "SERVING" if payload.get("status") == "ENABLED" else "NONE",
        }

    async def create_ad_group_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
        campaign_resource_name: str,
        name: str,
        ad_group_type: str,
        cpc_bid_micros: int | None,
        is_asset_group: bool = False,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            cid = normalize_customer_id(customer_id)
            agid = _seed_digits(f"ag:{cid}:{name}:{ad_group_type}")
            prefix = "assetGroups" if is_asset_group else "adGroups"
            return {
                "external_ad_group_id": agid,
                "resource_name": f"customers/{cid}/{prefix}/{agid}",
            }

        if is_asset_group:
            res = await self.client.mutate_service(
                customer_id=customer_id,
                service_suffix="assetGroups:mutate",
                access_token=access_token,
                login_customer_id=login_customer_id,
                operations=[
                    {
                        "create": {
                            "name": name,
                            "campaign": campaign_resource_name,
                            "status": "ENABLED",
                        }
                    }
                ],
            )
        else:
            body: dict[str, Any] = {
                "name": name,
                "campaign": campaign_resource_name,
                "status": "ENABLED",
                "type": ad_group_type,
            }
            if cpc_bid_micros:
                body["cpcBidMicros"] = str(cpc_bid_micros)
            res = await self.client.mutate_ad_groups(
                customer_id=customer_id,
                login_customer_id=login_customer_id,
                access_token=access_token,
                operations=[{"create": body}],
            )
        rname = (
            ((res.get("results") or [{}])[0]).get("resourceName")
            or f"customers/{customer_id}/adGroups/unknown"
        )
        return {"external_ad_group_id": rname.split("/")[-1], "resource_name": rname}

    async def create_ad_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
        ad_group_resource_name: str,
        ad_payload: dict[str, Any],
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            cid = normalize_customer_id(customer_id)
            aid = _seed_digits(
                f"ad:{cid}:{ad_group_resource_name}:{datetime.now(timezone.utc).timestamp()}"
            )
            return {
                "external_ad_id": aid,
                "resource_name": f"{ad_group_resource_name.replace('adGroups', 'adGroupAds')}~{aid}",
                # Policy Honesty: New creatives ALWAYS start in PENDING_REVIEW
                "policy_approval_status": "PENDING_REVIEW",
                "policy_review_status": "REVIEW_IN_PROGRESS",
            }
        res = await self.client.mutate_ad_group_ads(
            customer_id=customer_id,
            login_customer_id=login_customer_id,
            access_token=access_token,
            operations=[
                {
                    "create": {
                        "adGroup": ad_group_resource_name,
                        "status": "ENABLED",
                        "ad": ad_payload,
                    }
                }
            ],
        )
        rname = (
            ((res.get("results") or [{}])[0]).get("resourceName")
            or f"{ad_group_resource_name}/adGroupAds/unknown"
        )
        return {
            "external_ad_id": rname.split("~")[-1],
            "resource_name": rname,
            "policy_approval_status": "PENDING_REVIEW",
            "policy_review_status": "REVIEW_IN_PROGRESS",
        }

    async def mutate_keyword_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
        campaign_resource_name: str,
        ad_group_resource_name: str | None,
        text: str,
        match_type: str,
        is_negative: bool,
        cpc_bid_micros: int | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            cid = normalize_customer_id(customer_id)
            kwid = _seed_digits(f"kw:{cid}:{text}:{match_type}:{is_negative}")
            return {
                "external_criterion_id": kwid,
                "resource_name": f"customers/{cid}/adGroupCriteria/{kwid}",
            }

        if is_negative and not ad_group_resource_name:
            op = {
                "create": {
                    "campaign": campaign_resource_name,
                    "negative": True,
                    "keyword": {"text": text, "matchType": match_type},
                }
            }
            res = await self.client.mutate_campaign_criteria(
                customer_id=customer_id,
                login_customer_id=login_customer_id,
                access_token=access_token,
                operations=[op],
            )
        else:
            crit: dict[str, Any] = {
                "adGroup": ad_group_resource_name,
                "status": "ENABLED",
                "negative": is_negative,
                "keyword": {"text": text, "matchType": match_type},
            }
            if cpc_bid_micros and not is_negative:
                crit["cpcBidMicros"] = str(cpc_bid_micros)
            res = await self.client.mutate_ad_group_criteria(
                customer_id=customer_id,
                login_customer_id=login_customer_id,
                access_token=access_token,
                operations=[{"create": crit}],
            )
        rname = (
            ((res.get("results") or [{}])[0]).get("resourceName")
            or f"customers/{customer_id}/adGroupCriteria/unknown"
        )
        return {"external_criterion_id": rname.split("~")[-1], "resource_name": rname}

    async def query_conversion_actions_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            cid = normalize_customer_id(customer_id)
            return [
                {
                    "external_conversion_action_id": f"{cid[:6]}01",
                    "resource_name": f"customers/{cid}/conversionActions/{cid[:6]}01",
                    "name": "Website Lead Form Submit",
                    "category": "SUBMIT_LEAD_FORM",
                    "action_type": "WEBPAGE",
                    "status": "ENABLED",
                    "counting_type": "ONE_PER_CLICK",
                    "attribution_model": "DATA_DRIVEN",
                    "primary_for_goal": True,
                    "all_conversions": 42.0,
                    "all_conversions_value": 4200.0,
                },
                {
                    "external_conversion_action_id": f"{cid[:6]}02",
                    "resource_name": f"customers/{cid}/conversionActions/{cid[:6]}02",
                    "name": "Completed Checkout Purchase",
                    "category": "PURCHASE",
                    "action_type": "WEBPAGE",
                    "status": "ENABLED",
                    "counting_type": "MANY_PER_CLICK",
                    "attribution_model": "DATA_DRIVEN",
                    "primary_for_goal": True,
                    "all_conversions": 18.0,
                    "all_conversions_value": 5400.0,
                },
            ]

        gaql = (
            "SELECT conversion_action.id, conversion_action.resource_name, conversion_action.name, "
            "conversion_action.category, conversion_action.type, conversion_action.status, "
            "conversion_action.counting_type, conversion_action.attribution_model_settings.attribution_model, "
            "conversion_action.primary_for_goal, metrics.all_conversions, metrics.all_conversions_value "
            "FROM conversion_action"
        )
        rows = await self.client.search_gaql_stream(
            customer_id=customer_id,
            login_customer_id=login_customer_id,
            access_token=access_token,
            query=gaql,
        )
        out: list[dict[str, Any]] = []
        for r in rows:
            ca = r.get("conversionAction") or {}
            metrics = r.get("metrics") or {}
            attr = ca.get("attributionModelSettings") or {}
            out.append(
                {
                    "external_conversion_action_id": str(ca.get("id") or ""),
                    "resource_name": str(ca.get("resourceName") or ""),
                    "name": str(ca.get("name") or "Conversion Action"),
                    "category": str(ca.get("category") or "DEFAULT"),
                    "action_type": str(ca.get("type") or "WEBPAGE"),
                    "status": str(ca.get("status") or "ENABLED"),
                    "counting_type": str(ca.get("countingType") or "ONE_PER_CLICK"),
                    "attribution_model": str(attr.get("attributionModel") or "DATA_DRIVEN"),
                    "primary_for_goal": bool(ca.get("primaryForGoal", True)),
                    "all_conversions": float(metrics.get("allConversions") or 0.0),
                    "all_conversions_value": float(metrics.get("allConversionsValue") or 0.0),
                }
            )
        return out

    async def query_gaql_report_remote(
        self,
        *,
        customer_id: str,
        login_customer_id: str | None,
        access_token: str,
        currency_code: str,
        entity_level: str,
        start_date: str,
        end_date: str,
        segment_by: str,
        entities: list[dict[str, str]],
    ) -> tuple[list[dict[str, Any]], int]:
        if self.sandbox_mode:
            self._raise_if_error_scenario()
            target_list = entities or [{"id": customer_id, "name": f"Google Ads {customer_id}"}]
            today = end_date
            rows: list[dict[str, Any]] = []
            for idx, ent in enumerate(target_list):
                clicks = 140 + (idx * 35)
                impressions = 2800 + (idx * 650)
                cost_micros = clicks * 1_450_000  # $1.45 avg CPC
                convs = round(clicks * 0.08, 2)
                conv_val = round(convs * 120.0, 2)
                rows.append(
                    {
                        "entity_level": entity_level,
                        "external_entity_id": ent["id"],
                        "entity_name": ent["name"],
                        "date_key": today,
                        "segment_key": "DESKTOP"
                        if segment_by == "DEVICE"
                        else (today if segment_by == "DATE" else "ALL"),
                        "currency_code": currency_code,
                        "impressions": impressions,
                        "clicks": clicks,
                        "cost_micros": cost_micros,
                        "average_cpc_micros": cost_micros // max(1, clicks),
                        "ctr": round(clicks / max(1, impressions), 4),
                        "conversions": convs,
                        "conversions_value": conv_val,
                        "conversion_rate": round(convs / max(1, clicks), 4),
                        "cost_per_conversion_micros": int(cost_micros / convs)
                        if convs > 0
                        else None,
                        "roas": round(conv_val / (cost_micros / 1_000_000), 4)
                        if cost_micros > 0
                        else None,
                    }
                )
            return rows, 1

        resource_map = {
            "ACCOUNT": ("customer", "customer.id", "customer.descriptive_name"),
            "CAMPAIGN": ("campaign", "campaign.id", "campaign.name"),
            "AD_GROUP": ("ad_group", "ad_group.id", "ad_group.name"),
            "AD": ("ad_group_ad", "ad_group_ad.ad.id", "ad_group_ad.ad.name"),
            "KEYWORD": (
                "keyword_view",
                "ad_group_criterion.criterion_id",
                "ad_group_criterion.keyword.text",
            ),
        }
        res_name, id_field, name_field = resource_map[entity_level]
        seg_select = (
            ", segments.date"
            if segment_by == "DATE"
            else (", segments.device" if segment_by == "DEVICE" else "")
        )
        gaql = (
            f"SELECT {id_field}, {name_field}, metrics.impressions, metrics.clicks, "
            "metrics.cost_micros, metrics.average_cpc, metrics.ctr, metrics.conversions, "
            "metrics.conversions_value, metrics.conversions_from_interactions_rate, "
            f"metrics.cost_per_conversion{seg_select} "
            f"FROM {res_name} "
            f"WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'"
        )
        all_rows: list[dict[str, Any]] = []
        page_token: str | None = None
        ops = 0
        while True:
            page = await self.client.search_gaql(
                customer_id=customer_id,
                login_customer_id=login_customer_id,
                access_token=access_token,
                query=gaql,
                page_token=page_token,
            )
            ops += 1
            for r in page.get("results") or []:
                m = r.get("metrics") or {}
                seg = r.get("segments") or {}
                cost_micros = int(m.get("costMicros") or 0)
                clicks = int(m.get("clicks") or 0)
                impr = int(m.get("impressions") or 0)
                convs = float(m.get("conversions") or 0.0)
                cval = float(m.get("conversionsValue") or 0.0)
                ent_obj = (
                    r.get("campaign")
                    or r.get("adGroup")
                    or r.get("adGroupAd", {}).get("ad")
                    or r.get("adGroupCriterion", {}).get("keyword")
                    or r.get("customer")
                    or {}
                )
                all_rows.append(
                    {
                        "entity_level": entity_level,
                        "external_entity_id": str(ent_obj.get("id") or customer_id),
                        "entity_name": str(
                            ent_obj.get("name")
                            or ent_obj.get("text")
                            or ent_obj.get("descriptiveName")
                            or customer_id
                        ),
                        "date_key": str(seg.get("date") or end_date),
                        "segment_key": str(seg.get("device") or seg.get("date") or "ALL"),
                        "currency_code": currency_code,
                        "impressions": impr,
                        "clicks": clicks,
                        "cost_micros": cost_micros,
                        "average_cpc_micros": int(
                            m.get("averageCpc") or (cost_micros // max(1, clicks))
                        ),
                        "ctr": float(m.get("ctr") or 0.0),
                        "conversions": convs,
                        "conversions_value": cval,
                        "conversion_rate": float(m.get("conversionsFromInteractionsRate") or 0.0),
                        "cost_per_conversion_micros": int(m["costPerConversion"])
                        if m.get("costPerConversion")
                        else None,
                        "roas": round(cval / (cost_micros / 1_000_000), 4)
                        if cost_micros > 0
                        else None,
                    }
                )
            page_token = page.get("nextPageToken")
            if not page_token or ops >= 10:
                break
        return all_rows, ops
