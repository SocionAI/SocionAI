"""
Deterministic Sandbox Mock Integration Adapter covering all 10 Initial Providers.
Executes 100% locally without external HTTP network requests, secrets, or API charges.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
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


class SandboxMockIntegrationAdapter(IntegrationProviderAdapterPort):
    """Deterministic zero-cost local/test adapter for OAuth, discovery, webhooks, and sync."""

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
            "client_id": client_id or f"mock_{provider_key}_client_id",
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": " ".join(scopes),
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
        seed = PROVIDER_SEEDS_BY_KEY.get(provider_key)
        granted = list(scopes or (seed.required_scopes if seed else ["read"]))
        supports_refresh = seed.supports_refresh_token if seed else True
        suffix = hashlib.sha256(f"{provider_key}:{code}".encode("utf-8")).hexdigest()[:12]
        expires_in = 3600 if provider_key != ProviderKey.WHATSAPP_BUSINESS.value else 5184000
        return OAuthTokenBundle(
            access_token=f"mock_access_{provider_key}_{suffix}",
            refresh_token=(f"mock_refresh_{provider_key}_{suffix}" if supports_refresh else None),
            id_token=f"mock_id_token_{provider_key}_{suffix}"
            if (seed and seed.uses_nonce)
            else None,
            token_type="Bearer",
            expires_in_seconds=expires_in,
            refresh_expires_in_seconds=5184000 if supports_refresh else None,
            granted_scopes=granted,
            provider_user_id=f"usr_{provider_key}_{suffix}",
            raw_metadata={"sandbox_mock": True, "provider_key": provider_key},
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
        seed = PROVIDER_SEEDS_BY_KEY.get(provider_key)
        suffix = hashlib.sha256(
            f"refresh:{provider_key}:{refresh_token}".encode("utf-8")
        ).hexdigest()[:12]
        return OAuthTokenBundle(
            access_token=f"mock_rotated_access_{provider_key}_{suffix}",
            refresh_token=f"mock_rotated_refresh_{provider_key}_{suffix}",
            token_type="Bearer",
            expires_in_seconds=3600,
            refresh_expires_in_seconds=5184000,
            granted_scopes=list(seed.required_scopes if seed else []),
            provider_user_id=f"usr_{provider_key}_rotated",
            raw_metadata={"sandbox_mock": True, "rotated": True},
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
        return True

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
        return discovered[0]

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        seed = PROVIDER_SEEDS_BY_KEY.get(provider_key)
        caps = [c.capability_key for c in (seed.capabilities if seed else []) if c.is_supported]
        suffix = hashlib.sha256(access_token.encode("utf-8")).hexdigest()[:6]

        templates: dict[str, list[DiscoveredExternalAccount]] = {
            ProviderKey.GOOGLE_BUSINESS_PROFILE.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"locations/gbp-{suffix}-hq",
                    provider_user_id=f"google-usr-{suffix}",
                    account_name="SocionAI Flagship Storefront",
                    display_name="SocionAI Flagship Storefront (New York)",
                    account_type="GBP_LOCATION",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"location_verified": True, "place_id": "ChIJ_mock_001"},
                ),
                DiscoveredExternalAccount(
                    provider_account_id=f"locations/gbp-{suffix}-west",
                    provider_user_id=f"google-usr-{suffix}",
                    account_name="SocionAI West Hub",
                    display_name="SocionAI West Hub (San Francisco)",
                    account_type="GBP_LOCATION",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"location_verified": False, "place_id": "ChIJ_mock_002"},
                ),
            ],
            ProviderKey.FACEBOOK.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"fb_page_{suffix}_1",
                    provider_user_id=f"fb_usr_{suffix}",
                    account_name="SocionAI Official Page",
                    display_name="SocionAI Official",
                    account_type="FACEBOOK_PAGE",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"category": "Software", "followers_count": 18400},
                )
            ],
            ProviderKey.INSTAGRAM.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"ig_bus_{suffix}_1",
                    provider_user_id=f"fb_usr_{suffix}",
                    account_name="socionai_official",
                    display_name="SocionAI Official (@socionai_official)",
                    account_type="INSTAGRAM_BUSINESS",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"linked_fb_page": f"fb_page_{suffix}_1", "daily_cap": 50},
                )
            ],
            ProviderKey.LINKEDIN.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"urn:li:organization:{suffix}01",
                    provider_user_id=f"urn:li:person:{suffix}",
                    account_name="SocionAI Solutions",
                    display_name="SocionAI Solutions Company Page",
                    account_type="LINKEDIN_ORGANIZATION",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"vanity_name": "socionai-solutions"},
                )
            ],
            ProviderKey.X.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"x_usr_{suffix}",
                    provider_user_id=f"x_usr_{suffix}",
                    account_name="socionai_tech",
                    display_name="@socionai_tech",
                    account_type="X_USER_PROFILE",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"verified_type": "none", "tier_mode": "BYOK"},
                )
            ],
            ProviderKey.YOUTUBE.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"UC_mock_{suffix}_ch",
                    provider_user_id=f"google-usr-{suffix}",
                    account_name="SocionAI Media Channel",
                    display_name="SocionAI TV (YouTube)",
                    account_type="YOUTUBE_CHANNEL",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"custom_url": "@socionaitv"},
                )
            ],
            ProviderKey.PINTEREST.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"pin_board_{suffix}",
                    provider_user_id=f"pin_usr_{suffix}",
                    account_name="SocionAI Inspiration Board",
                    display_name="SocionAI Brand Inspiration",
                    account_type="PINTEREST_BOARD",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"privacy": "PUBLIC"},
                )
            ],
            ProviderKey.WHATSAPP_BUSINESS.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"waba_phone_{suffix}",
                    provider_user_id=f"waba_{suffix}",
                    account_name="+1-555-0199",
                    display_name="SocionAI Support WhatsApp (+1-555-0199)",
                    account_type="WHATSAPP_PHONE_NUMBER",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"waba_id": f"waba_{suffix}", "messaging_tier": "TIER_1K"},
                )
            ],
            ProviderKey.GOOGLE_ADS.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"customers/{suffix}1234",
                    provider_user_id=f"google-usr-{suffix}",
                    account_name="SocionAI Performance Ads",
                    display_name="SocionAI Performance Ads (USD)",
                    account_type="GOOGLE_ADS_CUSTOMER",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"currency_code": "USD", "manager": False},
                )
            ],
            ProviderKey.GOOGLE_ANALYTICS.value: [
                DiscoveredExternalAccount(
                    provider_account_id=f"properties/{suffix}9001",
                    provider_user_id=f"google-usr-{suffix}",
                    account_name="SocionAI Marketing Website GA4",
                    display_name="SocionAI Web Analytics (GA4)",
                    account_type="GA4_PROPERTY",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                    provider_metadata={"time_zone": "America/New_York", "latency_hours": "24-48"},
                )
            ],
        }
        return templates.get(
            provider_key,
            [
                DiscoveredExternalAccount(
                    provider_account_id=f"{provider_key}_{suffix}",
                    provider_user_id=f"usr_{suffix}",
                    account_name=f"{provider_key} Account",
                    display_name=f"{provider_key} Account",
                    account_type="GENERIC_ACCOUNT",
                    granted_scopes=scopes,
                    available_capabilities=caps,
                )
            ],
        )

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
        return ConnectionHealthResult(
            healthy=True,
            status="HEALTHY",
            token_valid=True,
            sanitized_message=f"Mock connection health verified for {provider_key}.",
            checked_at=now,
            details={"provider_key": provider_key, "sandbox_mock": True},
        )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        seed = PROVIDER_SEEDS_BY_KEY.get(provider_key)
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
        if not (
            hmac.compare_digest(sig_header, expected_prefixed)
            or hmac.compare_digest(sig_header, expected_hex)
        ):
            return WebhookVerificationResult(
                is_valid=False,
                event_id=str(payload.get("event_id") or ""),
                event_type=str(payload.get("event_type") or "unknown"),
                sanitized_reason="Invalid webhook HMAC-SHA256 signature.",
            )

        ts_raw = normalized_headers.get("x-webhook-timestamp") or payload.get("timestamp")
        event_ts: datetime | None = None
        if isinstance(ts_raw, (int, float)) or (isinstance(ts_raw, str) and ts_raw.isdigit()):
            event_ts = datetime.fromtimestamp(int(ts_raw), tz=timezone.utc)
        elif isinstance(ts_raw, str):
            try:
                event_ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                if event_ts.tzinfo is None:
                    event_ts = event_ts.replace(tzinfo=timezone.utc)
            except ValueError:
                event_ts = None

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
                rate_limit_limit=100,
                retry_after_seconds=60,
                metadata={"simulated_429": True},
            )
        page_num = 1 if not cursor else 2
        has_more = cursor is None
        return SyncPageResult(
            items_processed=3 if page_num == 1 else 2,
            next_cursor=f"mock_cursor_{provider_key}_{resource_type}_p2" if has_more else None,
            has_more=has_more,
            rate_limit_remaining=95,
            rate_limit_limit=100,
            metadata={"provider_key": provider_key, "page": page_num},
        )
