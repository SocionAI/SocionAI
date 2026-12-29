"""
Google Business Profile (GBP) Channel Adapter implementing IntegrationProviderAdapterPort
plus verified GBP domain operations across Accounts, Locations, Reviews, Local Posts,
Media, and Google Cloud Pub/Sub Notifications.
Honors ENABLE_SANDBOX_MODE strictly so dev/test runs never hit live Google endpoints.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import status

from app.core.config import get_settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.gbp.client import (
    ALLOWED_LOCATION_UPDATE_FIELDS,
    DEPRECATED_NOTIFICATION_TYPES,
    SUPPORTED_NOTIFICATION_TYPES,
    GBPHttpClient,
    GBPProviderException,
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


def _suffix(seed_str: str) -> str:
    return hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:6]


def _default_sandbox_accounts(access_token: str) -> list[dict[str, Any]]:
    sfx = _suffix(access_token)
    return [
        {
            "name": f"accounts/100{sfx}01",
            "accountName": "SocionAI Flagship Locations",
            "type": "LOCATION_GROUP",
            "role": "PRIMARY_OWNER",
            "verificationState": "VERIFIED",
            "vettedState": "VETTED",
            "permissionLevel": "OWNER_LEVEL",
            "accountNumber": f"100{sfx}01",
        }
    ]


def _default_sandbox_locations(access_token: str, account_name: str) -> list[dict[str, Any]]:
    sfx = _suffix(access_token)
    acct_num = account_name.split("/")[-1]
    return [
        {
            "name": f"locations/gbp-{sfx}-hq",
            "v4_path": f"accounts/{acct_num}/locations/gbp-{sfx}-hq",
            "title": "SocionAI Flagship Storefront",
            "languageCode": "en",
            "storeCode": "SocionAI-NYC-01",
            "websiteUri": "https://socionaigrowth.example.com/nyc",
            "phoneNumbers": {"primaryPhone": "+1-212-555-0140", "additionalPhones": []},
            "profile": {
                "description": "Flagship enterprise digital growth center in Midtown Manhattan."
            },
            "categories": {
                "primaryCategory": {
                    "name": "categories/gcid:marketing_agency",
                    "displayName": "Marketing agency",
                },
                "additionalCategories": [
                    {
                        "name": "categories/gcid:software_company",
                        "displayName": "Software company",
                    }
                ],
            },
            "storefrontAddress": {
                "regionCode": "US",
                "administrativeArea": "NY",
                "locality": "New York",
                "postalCode": "10018",
                "addressLines": ["350 5th Ave", "Suite 4200"],
            },
            "latlng": {"latitude": 40.7484, "longitude": -73.9857},
            "regularHours": {
                "periods": [
                    {
                        "openDay": "MONDAY",
                        "openTime": {"hours": 9, "minutes": 0},
                        "closeDay": "MONDAY",
                        "closeTime": {"hours": 18, "minutes": 0},
                    },
                    {
                        "openDay": "TUESDAY",
                        "openTime": {"hours": 9, "minutes": 0},
                        "closeDay": "TUESDAY",
                        "closeTime": {"hours": 18, "minutes": 0},
                    },
                    {
                        "openDay": "WEDNESDAY",
                        "openTime": {"hours": 9, "minutes": 0},
                        "closeDay": "WEDNESDAY",
                        "closeTime": {"hours": 18, "minutes": 0},
                    },
                    {
                        "openDay": "THURSDAY",
                        "openTime": {"hours": 9, "minutes": 0},
                        "closeDay": "THURSDAY",
                        "closeTime": {"hours": 18, "minutes": 0},
                    },
                    {
                        "openDay": "FRIDAY",
                        "openTime": {"hours": 9, "minutes": 0},
                        "closeDay": "FRIDAY",
                        "closeTime": {"hours": 17, "minutes": 30},
                    },
                ]
            },
            "specialHours": {"specialHourPeriods": []},
            "metadata": {
                "placeId": "ChIJ_mock_001",
                "mapsUri": "https://maps.google.com/?cid=1001",
                "newReviewUri": "https://search.google.com/local/writereview?placeid=ChIJ_mock_001",
                "canModifyServiceList": True,
                "hasVoiceOfMerchant": True,
                "locationVerified": True,
            },
            "voiceOfMerchantState": "COMPLIANT",
            "verificationStatus": "VERIFIED",
            "isVerified": True,
        },
        {
            "name": f"locations/gbp-{sfx}-west",
            "v4_path": f"accounts/{acct_num}/locations/gbp-{sfx}-west",
            "title": "SocionAI West Hub",
            "languageCode": "en",
            "storeCode": "SocionAI-SF-02",
            "websiteUri": "https://socionaigrowth.example.com/sf",
            "phoneNumbers": {"primaryPhone": "+1-415-555-0188", "additionalPhones": []},
            "profile": {"description": "West Coast regional hub (verification pending)."},
            "categories": {
                "primaryCategory": {
                    "name": "categories/gcid:marketing_agency",
                    "displayName": "Marketing agency",
                }
            },
            "storefrontAddress": {
                "regionCode": "US",
                "administrativeArea": "CA",
                "locality": "San Francisco",
                "postalCode": "94105",
                "addressLines": ["525 Market St"],
            },
            "latlng": {"latitude": 37.7897, "longitude": -122.4014},
            "regularHours": {"periods": []},
            "specialHours": {"specialHourPeriods": []},
            "metadata": {
                "placeId": "ChIJ_mock_002",
                "mapsUri": "https://maps.google.com/?cid=1002",
                "newReviewUri": "https://search.google.com/local/writereview?placeid=ChIJ_mock_002",
                "hasVoiceOfMerchant": False,
                "locationVerified": False,
            },
            "voiceOfMerchantState": "UNVERIFIED",
            "verificationStatus": "UNVERIFIED",
            "isVerified": False,
        },
    ]


def _default_sandbox_reviews(v4_location_path: str) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    t1 = (now - timedelta(days=2)).isoformat().replace("+00:00", "Z")
    t2 = (now - timedelta(hours=6)).isoformat().replace("+00:00", "Z")
    return [
        {
            "name": f"{v4_location_path}/reviews/rev_mock_001",
            "reviewId": "rev_mock_001",
            "reviewer": {
                "displayName": "Elena Rostova",
                "isAnonymous": False,
                "profilePhotoUrl": "https://lh3.googleusercontent.com/mock-avatar-1",
            },
            "starRating": "FIVE",
            "comment": "Fast onboarding and clear campaign reporting across every branch.",
            "createTime": t1,
            "updateTime": t1,
            "reviewReply": {
                "comment": "Thank you Elena! Thrilled our NYC team supported your launch.",
                "updateTime": t1,
            },
        },
        {
            "name": f"{v4_location_path}/reviews/rev_mock_002",
            "reviewId": "rev_mock_002",
            "reviewer": {
                "displayName": "Marcus Vance",
                "isAnonymous": False,
                "profilePhotoUrl": None,
            },
            "starRating": "TWO",
            "comment": "Store hours on Google Maps differed from the lobby sign on Saturday.",
            "createTime": t2,
            "updateTime": t2,
        },
    ]


def _default_sandbox_posts(v4_location_path: str) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return [
        {
            "name": f"{v4_location_path}/localPosts/post_mock_001",
            "languageCode": "en",
            "topicType": "STANDARD",
            "summary": "Q4 Omnichannel Marketing Strategy Clinics now open for bookings.",
            "callToAction": {
                "actionType": "LEARN_MORE",
                "url": "https://socionaigrowth.example.com/clinics",
            },
            "searchUrl": "https://local.google.com/place?id=ChIJ_mock_001&use=posts",
            "state": "LIVE",
            "createTime": now,
            "updateTime": now,
        }
    ]


class GoogleBusinessProfileAdapter(IntegrationProviderAdapterPort):
    """Production-capable GBP adapter with safe deterministic sandbox simulation."""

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
        self._client = GBPHttpClient(transport=transport)
        self._has_custom_transport = transport is not None

    def _use_mock(self, token: str = "") -> bool:
        if self._has_custom_transport:
            return False
        return self._sandbox_mode or token.startswith("mock_")

    def _check_sandbox_fault(self, access_token: str) -> None:
        if "revoked" in access_token:
            raise GBPProviderException(
                "Google OAuth access token expired or was revoked.",
                code="OAUTH_REVOKED",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        if "simulate_0_qpm" in access_token:
            raise GBPProviderException(
                "Google Business Profile API project quota is currently 0 QPM "
                "(Basic API Access approval pending in Google Cloud).",
                code="QUOTA_EXCEEDED_0_QPM",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                retry_after_seconds=3600,
            )
        if "simulate_workspace_denied" in access_token:
            raise GBPProviderException(
                "Google Workspace administrator has disabled Google Business Profile access.",
                code="WORKSPACE_ADMIN_DISABLED",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    # ── IntegrationProviderAdapterPort Methods ───────────────────────────────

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
        params: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id or "mock_google_business_profile_client_id",
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": " ".join(scopes),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if nonce:
            params["nonce"] = nonce
        if extra_params:
            for k, v in extra_params.items():
                params[str(k)] = str(v)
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
        if code == "trigger_exchange_error":
            raise ValueError("Provider rejected authorization code: invalid_grant")

        seed = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.GOOGLE_BUSINESS_PROFILE.value)
        if self._use_mock():
            sfx = hashlib.sha256(f"{provider_key}:{code}".encode("utf-8")).hexdigest()[:12]
            granted = list(scopes or (seed.required_scopes if seed else []))
            return OAuthTokenBundle(
                access_token=f"mock_access_{provider_key}_{sfx}",
                refresh_token=f"mock_refresh_{provider_key}_{sfx}",
                id_token=f"mock_id_token_{provider_key}_{sfx}",
                token_type="Bearer",
                expires_in_seconds=3600,
                refresh_expires_in_seconds=5184000,
                granted_scopes=granted,
                provider_user_id=f"usr_{provider_key}_{sfx}",
                raw_metadata={"sandbox_mock": True, "provider_key": provider_key},
            )

        payload = await self._client.exchange_code(
            token_url=token_url,
            code=code,
            redirect_uri=redirect_uri,
            client_id=client_id,
            client_secret=client_secret,
            code_verifier=code_verifier,
        )
        scope_raw = str(payload.get("scope") or "")
        granted = scope_raw.split() if scope_raw else list(scopes or [])
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token"),
            id_token=payload.get("id_token"),
            token_type=str(payload.get("token_type", "Bearer")),
            expires_in_seconds=int(payload.get("expires_in", 3600)),
            granted_scopes=granted,
            raw_metadata={k: v for k, v in payload.items() if "token" not in k},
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
        if "trigger_refresh_error" in refresh_token or "revoked" in refresh_token:
            raise ValueError("Upstream refresh rejected: invalid_grant (token revoked or expired)")

        seed = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.GOOGLE_BUSINESS_PROFILE.value)
        if self._use_mock(refresh_token):
            sfx = hashlib.sha256(
                f"refresh:{provider_key}:{refresh_token}".encode("utf-8")
            ).hexdigest()[:12]
            return OAuthTokenBundle(
                access_token=f"mock_rotated_access_{provider_key}_{sfx}",
                refresh_token=f"mock_rotated_refresh_{provider_key}_{sfx}",
                token_type="Bearer",
                expires_in_seconds=3600,
                refresh_expires_in_seconds=5184000,
                granted_scopes=list(seed.required_scopes if seed else []),
                provider_user_id=f"usr_{provider_key}_rotated",
                raw_metadata={"sandbox_mock": True, "rotated": True},
            )

        payload = await self._client.refresh_access_token(
            token_url=token_url,
            refresh_token=refresh_token,
            client_id=client_id,
            client_secret=client_secret,
        )
        scope_raw = str(payload.get("scope") or "")
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token") or refresh_token,
            token_type=str(payload.get("token_type", "Bearer")),
            expires_in_seconds=int(payload.get("expires_in", 3600)),
            granted_scopes=scope_raw.split()
            if scope_raw
            else list(seed.required_scopes if seed else []),
            raw_metadata={"rotated": True},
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
        return await self._client.revoke_access_token(revoke_url=revoke_url, token=token)

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        discovered = await self.discover_accounts(
            provider_key=provider_key,
            access_token=access_token,
            scopes=scopes,
        )
        if not discovered:
            accounts = await self.fetch_gbp_accounts(access_token=access_token)
            if accounts:
                acct = accounts[0]
                return DiscoveredExternalAccount(
                    provider_account_id=str(acct.get("name", "accounts/0")),
                    provider_user_id=str(acct.get("accountNumber") or "google-usr"),
                    account_name=str(acct.get("accountName") or "Google Business Account"),
                    display_name=str(acct.get("accountName") or "Google Business Account"),
                    account_type="GBP_ACCOUNT_GROUP",
                    granted_scopes=scopes,
                    available_capabilities=["account.read"],
                    provider_metadata=acct,
                )
            raise GBPProviderException(
                "No Google Business Profile accounts or locations accessible for this Google identity.",
                code="GBP_NO_ACCOUNTS_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return discovered[0]

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        seed = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.GOOGLE_BUSINESS_PROFILE.value)
        caps = [c.capability_key for c in (seed.capabilities if seed else []) if c.is_supported]
        accounts = await self.fetch_gbp_accounts(access_token=access_token)
        discovered: list[DiscoveredExternalAccount] = []
        sfx = _suffix(access_token)

        for acct in accounts:
            acct_name = str(acct.get("name", ""))
            locs = await self.fetch_gbp_locations(access_token=access_token, account_name=acct_name)
            for loc in locs:
                meta = loc.get("metadata") or {}
                is_ver = bool(
                    loc.get("isVerified")
                    if "isVerified" in loc
                    else meta.get("locationVerified", meta.get("hasVoiceOfMerchant", False))
                )
                title = str(loc.get("title") or "Google Business Location")
                locality = ((loc.get("storefrontAddress") or {}).get("locality")) or ""
                disp = f"{title} ({locality})" if locality else title
                discovered.append(
                    DiscoveredExternalAccount(
                        provider_account_id=str(loc.get("name")),
                        provider_user_id=f"google-usr-{sfx}",
                        account_name=title,
                        display_name=disp,
                        account_type="GBP_LOCATION",
                        granted_scopes=scopes,
                        available_capabilities=caps,
                        provider_metadata={
                            "google_account_name": acct_name,
                            "google_v4_location_path": loc.get("v4_path")
                            or f"{acct_name}/{loc.get('name')}",
                            "location_verified": is_ver,
                            "place_id": meta.get("placeId"),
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
        if not access_token or "revoked" in access_token:
            return ConnectionHealthResult(
                healthy=False,
                status="REAUTHORIZATION_REQUIRED",
                token_valid=False,
                sanitized_message="Connection credentials are revoked or missing.",
                checked_at=now,
            )
        if token_expires_at is not None and token_expires_at <= now:
            return ConnectionHealthResult(
                healthy=False,
                status="EXPIRED",
                token_valid=False,
                sanitized_message="Access token has expired; refresh required.",
                checked_at=now,
            )
        if self._use_mock(access_token):
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="GBP connection health verified in sandbox mode.",
                checked_at=now,
                details={"provider_key": provider_key, "sandbox_mock": True},
            )
        try:
            acct_resp = await self._client.list_accounts(access_token, page_size=1)
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="Google Business Profile Account Management API reachable.",
                checked_at=now,
                details={"accounts_found": len(acct_resp.get("accounts") or [])},
            )
        except GBPProviderException as exc:
            return ConnectionHealthResult(
                healthy=False,
                status="REAUTHORIZATION_REQUIRED" if exc.status_code == 401 else "DEGRADED",
                token_valid=exc.status_code != 401,
                sanitized_message=exc.message,
                checked_at=now,
                details={"error_code": exc.code},
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        seed = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.GOOGLE_BUSINESS_PROFILE.value)
        return list(seed.capabilities) if seed else []

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        normalized_headers = {k.lower(): v for k, v in headers.items()}
        try:
            payload = json.loads(payload_bytes.decode("utf-8"))
        except Exception:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="invalid",
                sanitized_reason="Malformed JSON payload.",
            )

        sig_header = (
            normalized_headers.get("x-hub-signature-256")
            or normalized_headers.get("x-webhook-signature")
            or normalized_headers.get("x-signature-256")
            or ""
        )
        expected_hex = hmac.new(
            signing_secret.encode("utf-8"), payload_bytes, hashlib.sha256
        ).hexdigest()
        expected_prefixed = f"sha256={expected_hex}"
        has_valid_hmac = bool(
            sig_header
            and (
                hmac.compare_digest(sig_header, expected_prefixed)
                or hmac.compare_digest(sig_header, expected_hex)
            )
        )

        # Support Google Cloud Pub/Sub push JSON envelope (sandbox/HMAC or OIDC bearer token)
        if (
            isinstance(payload, dict)
            and "message" in payload
            and isinstance(payload["message"], dict)
        ):
            auth_header = normalized_headers.get("authorization", "")
            has_bearer = auth_header.lower().startswith("bearer ") and len(auth_header) > 12
            if not (has_valid_hmac or has_bearer):
                return WebhookVerificationResult(
                    is_valid=False,
                    event_id=str(payload["message"].get("messageId") or ""),
                    event_type="pubsub.unauthenticated",
                    sanitized_reason="Missing valid Pub/Sub OIDC bearer token or webhook HMAC signature.",
                )

            msg = payload["message"]
            raw_b64 = msg.get("data")
            decoded_data: dict[str, Any] = {}
            if isinstance(raw_b64, str) and raw_b64:
                try:
                    decoded_data = json.loads(base64.b64decode(raw_b64).decode("utf-8"))
                except Exception:
                    return WebhookVerificationResult(
                        is_valid=False,
                        event_id=str(msg.get("messageId") or ""),
                        event_type="pubsub.invalid_data",
                        sanitized_reason="Invalid base64 JSON in Pub/Sub message.data.",
                    )

            event_type = str(
                decoded_data.get("type") or payload.get("event_type") or "NEW_REVIEW"
            ).upper()
            if event_type in DEPRECATED_NOTIFICATION_TYPES:
                return WebhookVerificationResult(
                    is_valid=False,
                    event_id=str(msg.get("messageId") or ""),
                    event_type=event_type,
                    sanitized_reason="Discontinued Google Q&A notification rejected.",
                )
            if event_type not in SUPPORTED_NOTIFICATION_TYPES:
                return WebhookVerificationResult(
                    is_valid=False,
                    event_id=str(msg.get("messageId") or ""),
                    event_type=event_type,
                    sanitized_reason=f"Unsupported GBP notification type '{event_type}'.",
                )

            ts_raw = msg.get("publishTime") or normalized_headers.get("x-webhook-timestamp")
            event_ts = _parse_ts(ts_raw)
            route_key = (
                str(payload.get("subscription"))
                if payload.get("subscription")
                else (str(decoded_data.get("account")) if decoded_data.get("account") else None)
            )
            return WebhookVerificationResult(
                is_valid=True,
                event_id=str(msg.get("messageId") or payload.get("event_id") or ""),
                event_type=event_type,
                route_key=route_key,
                event_timestamp=event_ts,
                payload={
                    "pubsub_subscription": payload.get("subscription"),
                    "decoded": decoded_data,
                },
            )

        if not has_valid_hmac:
            return WebhookVerificationResult(
                is_valid=False,
                event_id=str(payload.get("event_id") or ""),
                event_type=str(payload.get("event_type") or "unknown"),
                sanitized_reason="Invalid webhook HMAC-SHA256 signature.",
            )

        ts_raw = normalized_headers.get("x-webhook-timestamp") or payload.get("timestamp")
        event_ts = _parse_ts(ts_raw)
        return WebhookVerificationResult(
            is_valid=True,
            event_id=str(payload.get("event_id") or ""),
            event_type=str(payload.get("event_type") or "webhook.notification"),
            route_key=(
                str(payload.get("subscription_id"))
                if payload.get("subscription_id")
                else (str(payload.get("account_id")) if payload.get("account_id") else None)
            ),
            event_timestamp=event_ts,
            payload=payload,
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        if "simulate_rate_limit" in access_token:
            return SyncPageResult(
                items_processed=0,
                has_more=False,
                rate_limit_remaining=0,
                rate_limit_limit=300,
                retry_after_seconds=60,
                metadata={"simulated_429": True},
            )
        if self._use_mock(access_token):
            page_num = 1 if not cursor else 2
            has_more = cursor is None
            return SyncPageResult(
                items_processed=3 if page_num == 1 else 2,
                next_cursor=f"mock_cursor_{provider_key}_{resource_type}_p2" if has_more else None,
                has_more=has_more,
                rate_limit_remaining=295,
                rate_limit_limit=300,
                metadata={
                    "provider_key": provider_key,
                    "page": page_num,
                    "resource_type": resource_type,
                },
            )

        if resource_type == "accounts":
            data = await self._client.list_accounts(access_token, page_token=cursor)
            items = data.get("accounts") or []
            nxt = data.get("nextPageToken")
            return SyncPageResult(
                items_processed=len(items),
                next_cursor=nxt,
                has_more=bool(nxt),
                rate_limit_remaining=299,
                rate_limit_limit=300,
                metadata={"accounts": items},
            )
        return SyncPageResult(
            items_processed=0,
            has_more=False,
            rate_limit_remaining=299,
            rate_limit_limit=300,
            metadata={"resource_type": resource_type},
        )

    # ── GBP Domain Channel Operations ────────────────────────────────────────

    async def fetch_gbp_accounts(self, *, access_token: str) -> list[dict[str, Any]]:
        self._check_sandbox_fault(access_token)
        if self._use_mock(access_token):
            return _default_sandbox_accounts(access_token)

        accounts: list[dict[str, Any]] = []
        page_token: str | None = None
        for _ in range(10):
            resp = await self._client.list_accounts(access_token, page_token=page_token)
            accounts.extend(resp.get("accounts") or [])
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return accounts

    async def fetch_gbp_locations(
        self, *, access_token: str, account_name: str
    ) -> list[dict[str, Any]]:
        self._check_sandbox_fault(access_token)
        if self._use_mock(access_token):
            return _default_sandbox_locations(access_token, account_name)

        locations: list[dict[str, Any]] = []
        page_token: str | None = None
        for _ in range(20):
            resp = await self._client.list_locations(
                access_token, account_name=account_name, page_token=page_token
            )
            for item in resp.get("locations") or []:
                item_copy = dict(item)
                loc_name = str(item_copy.get("name") or "")
                item_copy.setdefault("v4_path", f"{account_name}/{loc_name}")
                locations.append(item_copy)
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return locations

    async def patch_gbp_location(
        self,
        *,
        access_token: str,
        location_name: str,
        payload: dict[str, Any],
        update_mask: list[str],
        validate_only: bool = False,
        is_verified: bool = True,
    ) -> dict[str, Any]:
        self._check_sandbox_fault(access_token)
        if not is_verified:
            raise GBPProviderException(
                "Operation blocked: unverified Google Business Profile locations cannot be modified via API.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        invalid = [f for f in update_mask if f not in ALLOWED_LOCATION_UPDATE_FIELDS]
        if invalid:
            raise GBPProviderException(
                f"Invalid or read-only GBP location fields: {', '.join(invalid)}.",
                code="INVALID_UPDATE_MASK",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if self._use_mock(access_token):
            result = dict(payload)
            result["name"] = location_name
            result["validateOnly"] = validate_only
            return result
        return await self._client.patch_location(
            access_token,
            location_name=location_name,
            payload=payload,
            update_mask=update_mask,
            validate_only=validate_only,
        )

    async def fetch_gbp_reviews(
        self, *, access_token: str, v4_location_path: str
    ) -> list[dict[str, Any]]:
        self._check_sandbox_fault(access_token)
        if self._use_mock(access_token):
            return _default_sandbox_reviews(v4_location_path)

        reviews: list[dict[str, Any]] = []
        page_token: str | None = None
        for _ in range(20):
            resp = await self._client.list_reviews(
                access_token, v4_location_path=v4_location_path, page_token=page_token
            )
            reviews.extend(resp.get("reviews") or [])
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return reviews

    async def reply_to_review(
        self,
        *,
        access_token: str,
        v4_review_name: str,
        comment: str,
        is_verified: bool = True,
    ) -> dict[str, Any]:
        self._check_sandbox_fault(access_token)
        if not is_verified:
            raise GBPProviderException(
                "Operation blocked: Google-verified location required to reply to reviews.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if self._use_mock(access_token):
            return {
                "comment": comment,
                "updateTime": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }
        return await self._client.put_review_reply(
            access_token, v4_review_name=v4_review_name, comment=comment
        )

    async def delete_review_reply(
        self,
        *,
        access_token: str,
        v4_review_name: str,
        is_verified: bool = True,
    ) -> bool:
        self._check_sandbox_fault(access_token)
        if not is_verified:
            raise GBPProviderException(
                "Operation blocked: Google-verified location required to manage review replies.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if self._use_mock(access_token):
            return True
        await self._client.delete_review_reply(access_token, v4_review_name=v4_review_name)
        return True

    async def fetch_gbp_local_posts(
        self, *, access_token: str, v4_location_path: str
    ) -> list[dict[str, Any]]:
        self._check_sandbox_fault(access_token)
        if self._use_mock(access_token):
            return _default_sandbox_posts(v4_location_path)

        posts: list[dict[str, Any]] = []
        page_token: str | None = None
        for _ in range(10):
            resp = await self._client.list_local_posts(
                access_token, v4_location_path=v4_location_path, page_token=page_token
            )
            posts.extend(resp.get("localPosts") or [])
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return posts

    async def create_local_post(
        self,
        *,
        access_token: str,
        v4_location_path: str,
        payload: dict[str, Any],
        is_verified: bool = True,
    ) -> dict[str, Any]:
        self._check_sandbox_fault(access_token)
        if not is_verified:
            raise GBPProviderException(
                "Operation blocked: Google-verified location required to publish local posts.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if self._use_mock(access_token):
            now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            post_id = f"post_mock_{_suffix(now_iso + str(payload.get('summary', '')))}"
            res = dict(payload)
            res["name"] = f"{v4_location_path}/localPosts/{post_id}"
            res["searchUrl"] = f"https://local.google.com/place?post={post_id}"
            res["state"] = "LIVE"
            res["createTime"] = now_iso
            res["updateTime"] = now_iso
            return res
        return await self._client.create_local_post(
            access_token, v4_location_path=v4_location_path, payload=payload
        )

    async def patch_local_post(
        self,
        *,
        access_token: str,
        v4_local_post_name: str,
        payload: dict[str, Any],
        update_mask: list[str],
    ) -> dict[str, Any]:
        self._check_sandbox_fault(access_token)
        if self._use_mock(access_token):
            res = dict(payload)
            res["name"] = v4_local_post_name
            res["updateTime"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            res["state"] = "LIVE"
            return res
        return await self._client.patch_local_post(
            access_token,
            v4_local_post_name=v4_local_post_name,
            payload=payload,
            update_mask=update_mask,
        )

    async def delete_local_post(self, *, access_token: str, v4_local_post_name: str) -> bool:
        self._check_sandbox_fault(access_token)
        if self._use_mock(access_token):
            return True
        await self._client.delete_local_post(access_token, v4_local_post_name=v4_local_post_name)
        return True

    async def create_location_media(
        self,
        *,
        access_token: str,
        v4_location_path: str,
        payload: dict[str, Any],
        is_verified: bool = True,
    ) -> dict[str, Any]:
        self._check_sandbox_fault(access_token)
        if not is_verified:
            raise GBPProviderException(
                "Operation blocked: Google-verified location required to upload media.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if self._use_mock(access_token):
            source_url = str(payload.get("sourceUrl") or "")
            media_id = f"media_mock_{_suffix(source_url)}"
            return {
                "name": f"{v4_location_path}/media/{media_id}",
                "mediaFormat": payload.get("mediaFormat", "PHOTO"),
                "locationAssociation": payload.get(
                    "locationAssociation", {"category": "ADDITIONAL"}
                ),
                "sourceUrl": source_url,
                "googleUrl": f"https://lh3.googleusercontent.com/p/{media_id}",
                "thumbnailUrl": f"https://lh3.googleusercontent.com/p/{media_id}=s256",
            }
        return await self._client.create_media_from_url(
            access_token, v4_location_path=v4_location_path, payload=payload
        )

    async def configure_notifications(
        self,
        *,
        access_token: str,
        account_name: str,
        pubsub_topic: str,
        notification_types: list[str],
    ) -> dict[str, Any]:
        self._check_sandbox_fault(access_token)
        deprecated = [t for t in notification_types if t in DEPRECATED_NOTIFICATION_TYPES]
        if deprecated:
            raise GBPProviderException(
                "Google My Business Q&A notifications (NEW_QUESTION/NEW_ANSWER) were discontinued on November 3, 2025.",
                code="UNSUPPORTED_OPERATION",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        invalid = [t for t in notification_types if t not in SUPPORTED_NOTIFICATION_TYPES]
        if invalid:
            raise GBPProviderException(
                f"Unsupported GBP notification types: {', '.join(invalid)}.",
                code="GBP_INVALID_ARGUMENT",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if self._use_mock(access_token):
            return {
                "name": f"{account_name}/notificationSetting",
                "pubsubTopic": pubsub_topic,
                "notificationTypes": notification_types,
            }
        return await self._client.update_notification_setting(
            access_token,
            account_name=account_name,
            pubsub_topic=pubsub_topic,
            notification_types=notification_types,
        )

    async def fetch_performance_metrics(
        self,
        *,
        access_token: str,
        location_name: str,
        start_date: str,
        end_date: str,
    ) -> dict[str, Any]:
        """
        Fetches verified GBP Business Profile Performance API v1 daily metrics
        (Maps/Search impressions, calls, website clicks, direction requests, search keywords).
        """
        self._check_sandbox_fault(access_token)
        metrics = [
            "BUSINESS_IMPRESSIONS_DESKTOP_SEARCH",
            "BUSINESS_IMPRESSIONS_MOBILE_SEARCH",
            "BUSINESS_IMPRESSIONS_DESKTOP_MAPS",
            "BUSINESS_IMPRESSIONS_MOBILE_MAPS",
            "CALL_CLICKS",
            "WEBSITE_CLICKS",
            "BUSINESS_DIRECTION_REQUESTS",
        ]
        if self._use_mock(access_token):
            start_dt = datetime.fromisoformat(start_date).date()
            end_dt = datetime.fromisoformat(end_date).date()
            seed_num = int(hashlib.sha256(location_name.encode("utf-8")).hexdigest()[:4], 16) % 40
            series: list[dict[str, Any]] = []
            cur = start_dt
            while cur <= end_dt:
                day_bias = (cur.day % 7) * 5 + seed_num
                search_imp = 120 + day_bias * 4
                maps_imp = 95 + day_bias * 3
                series.append(
                    {
                        "date": cur.isoformat(),
                        "search_impressions": search_imp,
                        "maps_impressions": maps_imp,
                        "calls": 6 + (cur.day % 5) + (seed_num % 4),
                        "website_clicks": 18 + (cur.day % 9) + (seed_num % 7),
                        "direction_requests": 11 + (cur.day % 6) + (seed_num % 5),
                    }
                )
                cur += timedelta(days=1)
            return {
                "location_name": location_name,
                "daily_series": series,
                "search_keywords": [
                    {"keyword": "enterprise marketing agency", "impressions": 420 + seed_num * 5},
                    {"keyword": "digital storefront near me", "impressions": 310 + seed_num * 3},
                    {"keyword": "local seo services", "impressions": 195 + seed_num * 2},
                ],
                "data_source": "GBP_PERFORMANCE_API_V1_SANDBOX",
            }
        raw_daily = await self._client.fetch_daily_metrics(
            access_token,
            location_name=location_name,
            daily_metrics=metrics,
            start_date=start_date,
            end_date=end_date,
        )
        sd = datetime.fromisoformat(start_date).date()
        ed = datetime.fromisoformat(end_date).date()
        raw_kw = await self._client.fetch_search_keywords(
            access_token,
            location_name=location_name,
            start_year=sd.year,
            start_month=sd.month,
            end_year=ed.year,
            end_month=ed.month,
        )
        # Normalize live response into daily_series
        by_date: dict[str, dict[str, Any]] = {}
        for multi in raw_daily.get("multiDailyMetricTimeSeries", []):
            for item in multi.get("dailyMetricTimeSeries", []):
                m_name = str(item.get("dailyMetric") or "")
                for dv in item.get("timeSeries", {}).get("datedValues", []):
                    d_obj = dv.get("date", {})
                    d_str = f"{int(d_obj.get('year', sd.year)):04d}-{int(d_obj.get('month', 1)):02d}-{int(d_obj.get('day', 1)):02d}"
                    bucket = by_date.setdefault(
                        d_str,
                        {
                            "date": d_str,
                            "search_impressions": 0,
                            "maps_impressions": 0,
                            "calls": 0,
                            "website_clicks": 0,
                            "direction_requests": 0,
                        },
                    )
                    val = int(dv.get("value") or 0)
                    if m_name in (
                        "BUSINESS_IMPRESSIONS_DESKTOP_SEARCH",
                        "BUSINESS_IMPRESSIONS_MOBILE_SEARCH",
                    ):
                        bucket["search_impressions"] += val
                    elif m_name in (
                        "BUSINESS_IMPRESSIONS_DESKTOP_MAPS",
                        "BUSINESS_IMPRESSIONS_MOBILE_MAPS",
                    ):
                        bucket["maps_impressions"] += val
                    elif m_name == "CALL_CLICKS":
                        bucket["calls"] += val
                    elif m_name == "WEBSITE_CLICKS":
                        bucket["website_clicks"] += val
                    elif m_name == "BUSINESS_DIRECTION_REQUESTS":
                        bucket["direction_requests"] += val
        keywords = [
            {
                "keyword": str(kw.get("searchKeyword") or ""),
                "impressions": int(
                    (kw.get("insightsValue") or {}).get("value")
                    or (kw.get("insightsValue") or {}).get("threshold")
                    or 0
                ),
            }
            for kw in raw_kw.get("searchKeywordsCounts", [])
            if kw.get("searchKeyword")
        ]
        return {
            "location_name": location_name,
            "daily_series": [by_date[k] for k in sorted(by_date)],
            "search_keywords": keywords,
            "data_source": "GBP_PERFORMANCE_API_V1",
        }


def _parse_ts(ts_raw: Any) -> datetime | None:
    if isinstance(ts_raw, (int, float)) or (isinstance(ts_raw, str) and ts_raw.isdigit()):
        return datetime.fromtimestamp(int(ts_raw), tz=timezone.utc)
    if isinstance(ts_raw, str):
        try:
            dt = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
        except ValueError:
            return None
    return None
