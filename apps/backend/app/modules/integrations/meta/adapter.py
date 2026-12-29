"""
Meta (Facebook & Instagram) Channel Adapter implementing IntegrationProviderAdapterPort
plus Meta-specific domain operations across Token Lifecycle, Page & IG Discovery,
FB Page Publishing, 3-Step IG Container Publishing, Manual Comment Moderation,
Insights Synchronization, and Webhooks.

Honors ENABLE_SANDBOX_MODE strictly so dev/test runs never hit live Meta endpoints.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY, normalize_provider_key
from app.modules.integrations.meta.client import (
    META_IG_OAUTH_AUTHORIZE_URL,
    MetaGraphHttpClient,
    MetaProviderException,
    verify_x_hub_signature_256,
)
from app.modules.integrations.meta.validators import (
    map_ig_container_status,
    validate_instagram_account_eligibility,
)
from app.modules.integrations.ports.base import (
    CapabilitySpec,
    ConnectionHealthResult,
    DiscoveredExternalAccount,
    IntegrationProviderAdapterPort,
    OAuthTokenBundle,
    SyncPageResult,
    WebhookVerificationResult,
)


def _suffix(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]


class MetaChannelAdapter(IntegrationProviderAdapterPort):
    """Unified adapter covering both Facebook Pages ('facebook'/'meta_facebook') and Instagram ('instagram'/'meta_instagram')."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: MetaGraphHttpClient | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.META_SANDBOX_SCENARIO or "healthy"
        self.client = http_client or MetaGraphHttpClient(
            api_version=settings.META_GRAPH_API_VERSION,
            transport=transport,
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
        extra = dict(extra_params or {})
        auth_flow = str(extra.pop("auth_flow", "")).upper()
        if not auth_flow:
            auth_flow = (
                "INSTAGRAM_LOGIN"
                if any(s.startswith("instagram_business_") for s in scopes)
                else "FACEBOOK_LOGIN"
            )
        base_url = META_IG_OAUTH_AUTHORIZE_URL if auth_flow == "INSTAGRAM_LOGIN" else authorize_url
        params: dict[str, str] = {
            "client_id": client_id or f"mock_{provider_key}_app_id",
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
            "scope": ",".join(scopes),
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if nonce:
            params["nonce"] = nonce
        for k, v in extra.items():
            params[str(k)] = str(v)
        return f"{base_url}?{urlencode(params)}"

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
            raise MetaProviderException(
                "Meta rejected OAuth authorization code: invalid_grant",
                code="META_INVALID_GRANT",
                status_code=400,
            )

        canonical = normalize_provider_key(provider_key)
        seed = PROVIDER_SEEDS_BY_KEY.get(canonical)
        granted = list(scopes or (seed.required_scopes if seed else ["pages_show_list"]))
        is_ig_direct = any(s.startswith("instagram_business_") for s in granted)

        if self.sandbox_mode:
            sfx = _suffix(f"{canonical}:{code}")
            # Long-lived ~60-day token (5,184,000 seconds) per Meta server-side exchange
            return OAuthTokenBundle(
                access_token=f"mock_meta_ll_access_{canonical}_{sfx}",
                refresh_token=f"mock_meta_ll_refresh_{canonical}_{sfx}",
                id_token=None,
                token_type="Bearer",
                expires_in_seconds=5184000,
                refresh_expires_in_seconds=5184000,
                granted_scopes=granted,
                provider_user_id=f"meta_usr_{sfx}",
                raw_metadata={
                    "sandbox_mock": True,
                    "auth_flow": "INSTAGRAM_LOGIN" if is_ig_direct else "FACEBOOK_LOGIN",
                    "long_lived_exchanged": True,
                },
            )

        if is_ig_direct:
            short_data = await self.client.exchange_code_instagram_login(
                code=code,
                redirect_uri=redirect_uri,
                client_id=client_id,
                client_secret=client_secret,
            )
            short_token = str(short_data["access_token"])
            long_data = await self.client.exchange_long_lived_instagram_token(
                short_lived_token=short_token,
                client_secret=client_secret,
            )
            access_token = str(long_data.get("access_token") or short_token)
            expires_in = int(long_data.get("expires_in") or 5184000)
            provider_uid = str(short_data.get("user_id") or "")
            auth_flow = "INSTAGRAM_LOGIN"
        else:
            short_data = await self.client.exchange_code_facebook(
                code=code,
                redirect_uri=redirect_uri,
                client_id=client_id,
                client_secret=client_secret,
                code_verifier=code_verifier,
            )
            short_token = str(short_data["access_token"])
            long_data = await self.client.exchange_long_lived_facebook_token(
                short_lived_token=short_token,
                client_id=client_id,
                client_secret=client_secret,
            )
            access_token = str(long_data.get("access_token") or short_token)
            expires_in = int(long_data.get("expires_in") or 5184000)
            me_data = await self.client.get_me(access_token=access_token)
            provider_uid = str(me_data.get("id") or "")
            auth_flow = "FACEBOOK_LOGIN"

        return OAuthTokenBundle(
            access_token=access_token,
            refresh_token=access_token,
            id_token=None,
            token_type=str(long_data.get("token_type") or "Bearer"),
            expires_in_seconds=expires_in,
            refresh_expires_in_seconds=expires_in,
            granted_scopes=granted,
            provider_user_id=provider_uid or None,
            raw_metadata={"auth_flow": auth_flow, "long_lived_exchanged": True},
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
        canonical = normalize_provider_key(provider_key)
        seed = PROVIDER_SEEDS_BY_KEY.get(canonical)
        if refresh_token.startswith("trigger_refresh_error"):
            raise MetaProviderException(
                "Meta rejected token refresh: grant revoked.",
                code="META_TOKEN_EXPIRED",
                status_code=401,
            )
        if self.sandbox_mode:
            sfx = _suffix(refresh_token)
            return OAuthTokenBundle(
                access_token=f"mock_meta_ll_refreshed_{canonical}_{sfx}",
                refresh_token=f"mock_meta_ll_refresh_{canonical}_{sfx}",
                token_type="Bearer",
                expires_in_seconds=5184000,
                refresh_expires_in_seconds=5184000,
                granted_scopes=list(seed.required_scopes if seed else ["pages_show_list"]),
                raw_metadata={"sandbox_mock": True, "refreshed": True},
            )

        if canonical == "instagram" and refresh_token.startswith("IG"):
            data = await self.client.refresh_long_lived_instagram_token(access_token=refresh_token)
        else:
            data = await self.client.exchange_long_lived_facebook_token(
                short_lived_token=refresh_token,
                client_id=client_id,
                client_secret=client_secret,
            )
        new_token = str(data["access_token"])
        expires_in = int(data.get("expires_in") or 5184000)
        return OAuthTokenBundle(
            access_token=new_token,
            refresh_token=new_token,
            token_type=str(data.get("token_type") or "Bearer"),
            expires_in_seconds=expires_in,
            refresh_expires_in_seconds=expires_in,
            granted_scopes=list(seed.required_scopes if seed else []),
            raw_metadata={"refreshed": True},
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
        return await self.client.revoke_permissions(access_token=token)

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        canonical = normalize_provider_key(provider_key)
        sfx = _suffix(access_token)
        if self.sandbox_mode:
            return DiscoveredExternalAccount(
                provider_account_id=f"meta_usr_{sfx}",
                account_name=f"SocionAI Meta Operator ({canonical})",
                display_name="SocionAI Meta Business Admin",
                account_type="META_USER",
                provider_user_id=f"meta_usr_{sfx}",
                granted_scopes=list(scopes),
                available_capabilities=["account.read", "locations.read", "posts.create"],
                provider_metadata={"sandbox_mock": True, "provider": canonical},
            )

        is_ig_direct = any(s.startswith("instagram_business_") for s in scopes)
        me = await self.client.get_me(access_token=access_token, instagram_login=is_ig_direct)
        uid = str(me.get("user_id") or me.get("id") or sfx)
        return DiscoveredExternalAccount(
            provider_account_id=uid,
            account_name=str(me.get("username") or me.get("name") or uid),
            display_name=str(me.get("name") or me.get("username") or uid),
            account_type=str(me.get("account_type") or "META_USER"),
            provider_user_id=uid,
            profile_image_url=me.get("profile_picture_url")
            or (me.get("picture", {}) or {}).get("data", {}).get("url"),
            granted_scopes=list(scopes),
            available_capabilities=["account.read", "locations.read"],
            provider_metadata={"id": uid},
        )

    def _sandbox_pages_payload(self, access_token: str) -> list[dict[str, Any]]:
        sfx = _suffix(access_token)
        if self.sandbox_scenario == "ig_personal_rejected":
            return [
                {
                    "id": f"fb_page_{sfx}_01",
                    "name": "SocionAI Personal IG Linked Page",
                    "access_token": f"mock_page_token_{sfx}_01",
                    "category": "Local Business",
                    "tasks": ["CREATE_CONTENT", "MANAGE", "MODERATE"],
                    "followers_count": 420,
                    "instagram_business_account": {
                        "id": f"ig_personal_{sfx}",
                        "username": "socionai.personal.invalid",
                        "name": "Personal Account",
                        "account_type": "PERSONAL",
                    },
                }
            ]
        return [
            {
                "id": f"fb_page_{sfx}_01",
                "name": "SocionAI Growth Studio Flagship",
                "access_token": f"mock_page_token_{sfx}_01",
                "category": "Marketing Agency",
                "about": "Enterprise AI growth studio and omnichannel marketing operations.",
                "website": "https://socionaigrowth.example.com",
                "tasks": ["ANALYZE", "ADVERTISE", "MODERATE", "CREATE_CONTENT", "MANAGE"],
                "followers_count": 18420,
                "picture": {"data": {"url": "https://cdn.example.com/socionai-fb-avatar.png"}},
                "instagram_business_account": {
                    "id": f"ig_biz_{sfx}_01",
                    "username": "socionai.growth.hq",
                    "name": "SocionAI Growth HQ",
                    "account_type": "BUSINESS",
                    "profile_picture_url": "https://cdn.example.com/socionai-ig-avatar.png",
                    "biography": "Enterprise AI Marketing Automation.",
                    "followers_count": 24150,
                    "follows_count": 310,
                    "media_count": 148,
                },
            },
            {
                "id": f"fb_page_{sfx}_02",
                "name": "SocionAI Austin Retail Branch",
                "access_token": f"mock_page_token_{sfx}_02",
                "category": "Retail Company",
                "about": "Regional retail showcase page in Austin, TX.",
                "website": "https://socionaigrowth.example.com/austin",
                "tasks": ["ANALYZE", "MODERATE", "CREATE_CONTENT"],
                "followers_count": 3910,
                "picture": {"data": {"url": "https://cdn.example.com/socionai-atx-avatar.png"}},
            },
        ]

    async def discover_meta_assets(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """
        Returns (facebook_pages, instagram_accounts).
        Validates Instagram Professional eligibility and rejects PERSONAL IG accounts.
        """
        is_ig_direct = any(s.startswith("instagram_business_") for s in scopes)
        pages_out: list[dict[str, Any]] = []
        ig_out: list[dict[str, Any]] = []

        if self.sandbox_mode:
            if is_ig_direct:
                sfx = _suffix(access_token)
                ig_row = {
                    "ig_user_id": f"ig_creator_{sfx}_direct",
                    "username": "socionai.creator.studio",
                    "name": "SocionAI Creator Direct",
                    "account_type": (
                        "PERSONAL"
                        if self.sandbox_scenario == "ig_personal_rejected"
                        else "MEDIA_CREATOR"
                    ),
                    "auth_flow_type": "INSTAGRAM_LOGIN",
                    "linked_facebook_page_id": None,
                    "followers_count": 9800,
                    "follows_count": 190,
                    "media_count": 64,
                    "daily_publish_quota_total": 50,
                    "daily_publish_quota_used": (
                        50 if self.sandbox_scenario == "ig_quota_exceeded" else 2
                    ),
                }
                validate_instagram_account_eligibility(ig_row["account_type"])
                ig_out.append(ig_row)
                return pages_out, ig_out

            raw_pages = self._sandbox_pages_payload(access_token)
        else:
            if is_ig_direct:
                me = await self.client.get_me(access_token=access_token, instagram_login=True)
                acct_type = str(me.get("account_type") or "BUSINESS")
                validate_instagram_account_eligibility(acct_type)
                ig_uid = str(me.get("user_id") or me.get("id"))
                quota = await self.client.get_ig_content_publishing_limit(
                    ig_user_id=ig_uid, access_token=access_token
                )
                cfg = quota.get("config", {}) if isinstance(quota, dict) else {}
                ig_out.append(
                    {
                        "ig_user_id": ig_uid,
                        "username": str(me.get("username") or ig_uid),
                        "name": me.get("name"),
                        "account_type": acct_type,
                        "auth_flow_type": "INSTAGRAM_LOGIN",
                        "linked_facebook_page_id": None,
                        "profile_image_url": me.get("profile_picture_url"),
                        "biography": me.get("biography"),
                        "followers_count": int(me.get("followers_count") or 0),
                        "follows_count": int(me.get("follows_count") or 0),
                        "media_count": int(me.get("media_count") or 0),
                        "daily_publish_quota_total": int(cfg.get("quota_total") or 50),
                        "daily_publish_quota_used": int(quota.get("quota_usage") or 0),
                    }
                )
                return pages_out, ig_out

            raw_pages = await self.client.list_managed_pages(access_token=access_token)

        for p in raw_pages:
            pid = str(p["id"])
            ig_info = p.get("instagram_business_account")
            if isinstance(ig_info, dict) and ig_info.get("id"):
                ig_acct_type = str(ig_info.get("account_type") or "BUSINESS").upper()
                validate_instagram_account_eligibility(ig_acct_type)
                if self.sandbox_mode:
                    quota_total = 50
                    quota_used = 50 if self.sandbox_scenario == "ig_quota_exceeded" else 3
                else:
                    q_resp = await self.client.get_ig_content_publishing_limit(
                        ig_user_id=str(ig_info["id"]), access_token=access_token
                    )
                    q_cfg = q_resp.get("config", {}) if isinstance(q_resp, dict) else {}
                    quota_total = int(q_cfg.get("quota_total") or 50)
                    quota_used = int(q_resp.get("quota_usage") or 0)
                ig_out.append(
                    {
                        "ig_user_id": str(ig_info["id"]),
                        "username": str(ig_info.get("username") or ig_info["id"]),
                        "name": ig_info.get("name"),
                        "account_type": ig_acct_type,
                        "auth_flow_type": "FACEBOOK_LOGIN",
                        "linked_facebook_page_id": pid,
                        "profile_image_url": ig_info.get("profile_picture_url"),
                        "biography": ig_info.get("biography"),
                        "followers_count": int(ig_info.get("followers_count") or 0),
                        "follows_count": int(ig_info.get("follows_count") or 0),
                        "media_count": int(ig_info.get("media_count") or 0),
                        "daily_publish_quota_total": quota_total,
                        "daily_publish_quota_used": quota_used,
                    }
                )

            pages_out.append(
                {
                    "page_id": pid,
                    "page_name": str(p.get("name") or pid),
                    "category": p.get("category"),
                    "about": p.get("about"),
                    "website": p.get("website"),
                    "tasks": list(p.get("tasks") or []),
                    "page_access_token": p.get("access_token"),
                    "has_linked_instagram": bool(isinstance(ig_info, dict) and ig_info.get("id")),
                    "linked_ig_user_id": (
                        str(ig_info["id"])
                        if isinstance(ig_info, dict) and ig_info.get("id")
                        else None
                    ),
                    "profile_image_url": ((p.get("picture") or {}).get("data") or {}).get("url"),
                    "followers_count": p.get("followers_count"),
                }
            )

        return pages_out, ig_out

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        """Discovers ExternalAccounts with ALL plaintext Page Access Tokens strictly stripped."""
        canonical = normalize_provider_key(provider_key)
        pages, ig_accounts = await self.discover_meta_assets(
            provider_key=canonical, access_token=access_token, scopes=scopes
        )
        discovered: list[DiscoveredExternalAccount] = []
        target_pages = pages[:1] if (self.sandbox_mode and canonical == "facebook") else pages
        if canonical == "facebook" or not ig_accounts:
            for page in target_pages:
                discovered.append(
                    DiscoveredExternalAccount(
                        provider_account_id=page["page_id"],
                        account_name=page["page_name"],
                        display_name=page["page_name"],
                        account_type="FACEBOOK_PAGE",
                        profile_image_url=page.get("profile_image_url"),
                        granted_scopes=list(scopes),
                        available_capabilities=[
                            "locations.read",
                            "posts.create",
                            "engagement.comments.read",
                            "engagement.comments.moderate",
                            "analytics.read",
                            "webhooks.subscribe",
                        ],
                        provider_metadata={
                            "category": page.get("category"),
                            "tasks": page.get("tasks", []),
                            "has_linked_instagram": page.get("has_linked_instagram", False),
                            "linked_ig_user_id": page.get("linked_ig_user_id"),
                        },
                    )
                )
        if canonical != "facebook" or not self.sandbox_mode:
            target_igs = ig_accounts[:1] if self.sandbox_mode else ig_accounts
            for ig in target_igs:
                discovered.append(
                    DiscoveredExternalAccount(
                        provider_account_id=ig["ig_user_id"],
                        account_name=ig["username"],
                        display_name=ig.get("name") or ig["username"],
                        account_type=f"INSTAGRAM_{ig['account_type']}",
                        profile_image_url=ig.get("profile_image_url"),
                        granted_scopes=list(scopes),
                        available_capabilities=[
                            "account.read",
                            "posts.create",
                            "engagement.comments.read",
                            "engagement.comments.moderate",
                            "analytics.read",
                        ],
                        provider_metadata={
                            "username": ig["username"],
                            "account_type": ig["account_type"],
                            "auth_flow_type": ig["auth_flow_type"],
                            "linked_facebook_page_id": ig.get("linked_facebook_page_id"),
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
                status="REAUTHORIZATION_REQUIRED",
                token_valid=False,
                sanitized_message="Meta long-lived token expired; user reauthorization required.",
                checked_at=now,
            )
        if self.sandbox_mode:
            if self.sandbox_scenario == "token_expired":
                return ConnectionHealthResult(
                    healthy=False,
                    status="REAUTHORIZATION_REQUIRED",
                    token_valid=False,
                    sanitized_message="Sandbox simulated expired Meta OAuth token (code 190).",
                    checked_at=now,
                )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="Meta sandbox connection verified.",
                checked_at=now,
            )
        me = await self.client.get_me(access_token=access_token)
        return ConnectionHealthResult(
            healthy=True,
            status="HEALTHY",
            token_valid=True,
            sanitized_message=f"Meta user {me.get('id')} reachable.",
            checked_at=now,
        )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        canonical = normalize_provider_key(provider_key)
        seed = PROVIDER_SEEDS_BY_KEY.get(canonical)
        return list(seed.capabilities) if seed else []

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        lower = {k.lower(): v for k, v in headers.items()}
        sig_256 = lower.get("x-hub-signature-256")
        sig_legacy = lower.get("x-webhook-signature")

        if sig_256:
            valid = verify_x_hub_signature_256(
                payload_bytes, signature_header=sig_256, app_secret=signing_secret
            )
        elif sig_legacy:
            expected_hex = hmac.new(
                signing_secret.encode("utf-8"), payload_bytes, hashlib.sha256
            ).hexdigest()
            provided = (
                sig_legacy.split("=", 1)[1].strip() if "=" in sig_legacy else sig_legacy.strip()
            )
            valid = hmac.compare_digest(expected_hex, provided)
        else:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Missing X-Hub-Signature-256 webhook signature header.",
            )

        if not valid:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Invalid Meta X-Hub-Signature-256 signature.",
            )

        try:
            payload = json.loads(payload_bytes.decode("utf-8"))
        except Exception:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Malformed JSON webhook payload.",
            )

        # Parse standard Meta Webhook object/entry envelope OR generic JSON test payload
        entries = payload.get("entry") if isinstance(payload.get("entry"), list) else []
        first_entry = entries[0] if entries and isinstance(entries[0], dict) else {}
        route_key = (
            lower.get("x-webhook-subscription-id")
            or first_entry.get("id")
            or payload.get("subscription_id")
            or payload.get("account_id")
        )
        raw_time = (
            first_entry.get("time") or payload.get("timestamp") or lower.get("x-webhook-timestamp")
        )
        event_ts: datetime | None = None
        if raw_time is not None:
            if isinstance(raw_time, (int, float)) or str(raw_time).isdigit():
                event_ts = datetime.fromtimestamp(float(raw_time), tz=timezone.utc)
            else:
                try:
                    event_ts = datetime.fromisoformat(str(raw_time).replace("Z", "+00:00"))
                    if event_ts.tzinfo is None:
                        event_ts = event_ts.replace(tzinfo=timezone.utc)
                except ValueError:
                    event_ts = None

        changes = first_entry.get("changes") if isinstance(first_entry.get("changes"), list) else []
        first_change = changes[0] if changes and isinstance(changes[0], dict) else {}
        field_name = first_change.get("field") or payload.get("event_type") or "feed"
        obj_name = str(payload.get("object") or provider_key)
        event_type = f"{obj_name}.{field_name}"

        event_id = str(
            payload.get("event_id")
            or lower.get("x-webhook-event-id")
            or hashlib.sha256(payload_bytes).hexdigest()[:32]
        )

        return WebhookVerificationResult(
            is_valid=True,
            event_id=event_id,
            event_type=event_type,
            route_key=str(route_key) if route_key is not None else None,
            event_timestamp=event_ts,
            payload=payload if isinstance(payload, dict) else {"raw": payload},
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        if self.sandbox_mode:
            return SyncPageResult(
                items_processed=3 if cursor is None else 1,
                next_cursor=None if cursor == "page_2" else "page_2",
                has_more=cursor != "page_2",
                rate_limit_remaining=195,
                rate_limit_limit=200,
                reset_at=datetime.now(timezone.utc) + timedelta(minutes=60),
                metadata={"resource_type": resource_type, "provider_key": provider_key},
            )
        pages = await self.client.list_managed_pages(access_token=access_token)
        return SyncPageResult(
            items_processed=len(pages),
            next_cursor=None,
            has_more=False,
            metadata={"resource_type": resource_type, "pages_count": len(pages)},
        )

    # ── Domain Execution Helpers ──────────────────────────────────────────────

    async def publish_facebook_post(
        self,
        *,
        page_id: str,
        page_token: str,
        media_type: str,
        caption: str,
        link_url: str | None,
        media_items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{page_id}:{media_type}:{caption}")
            return {
                "id": f"{page_id}_{sfx}",
                "permalink_url": f"https://www.facebook.com/{page_id}/posts/{sfx}",
                "sandbox_mock": True,
            }

        if media_type in ("TEXT", "LINK"):
            return await self.client.create_fb_feed_post(
                page_id=page_id,
                page_token=page_token,
                message=caption,
                link=link_url if media_type == "LINK" else None,
            )
        if media_type == "PHOTO":
            return await self.client.create_fb_photo_post(
                page_id=page_id,
                page_token=page_token,
                photo_url=str(media_items[0]["url"]),
                caption=caption,
            )
        if media_type == "MULTI_PHOTO":
            return await self.client.create_fb_multi_photo_post(
                page_id=page_id,
                page_token=page_token,
                photo_urls=[str(m["url"]) for m in media_items],
                caption=caption,
            )
        if media_type in ("VIDEO", "REELS"):
            return await self.client.create_fb_video_or_reel_post(
                page_id=page_id,
                page_token=page_token,
                video_url=str(media_items[0]["url"]),
                caption=caption,
                is_reel=(media_type == "REELS"),
            )
        return await self.client.create_fb_story(
            page_id=page_id,
            page_token=page_token,
            media_url=str(media_items[0]["url"]),
            media_kind=str(media_items[0].get("media_kind", "IMAGE")),
        )

    async def publish_instagram_post(
        self,
        *,
        ig_user_id: str,
        access_token: str,
        media_type: str,
        caption: str,
        media_items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Executes Meta's 3-step Instagram Container Creation -> Status Poll -> Media Publish workflow."""
        if self.sandbox_mode:
            if self.sandbox_scenario == "ig_quota_exceeded":
                raise MetaProviderException(
                    "Instagram Graph API 24-hour content publishing quota exhausted.",
                    code="IG_PUBLISHING_QUOTA_EXCEEDED",
                    status_code=429,
                    retry_after_seconds=3600,
                    graph_code=9,
                    graph_subcode=2207042,
                )
            sfx = _suffix(f"{ig_user_id}:{media_type}:{caption}")
            child_ids = [
                f"ig_child_{sfx}_{idx}"
                for idx in range(len(media_items) if media_type == "CAROUSEL" else 0)
            ]
            container_id = f"ig_cnt_{sfx}"
            return {
                "ig_container_id": container_id,
                "ig_child_container_ids": child_ids,
                "ig_container_status": "FINISHED",
                "id": f"ig_media_{sfx}",
                "permalink": f"https://www.instagram.com/p/{sfx}/",
                "sandbox_mock": True,
            }

        # Live/Transport Step 0: verify content publishing limit
        limit_info = await self.client.get_ig_content_publishing_limit(
            ig_user_id=ig_user_id, access_token=access_token
        )
        cfg = limit_info.get("config", {}) if isinstance(limit_info, dict) else {}
        quota_total = int(cfg.get("quota_total") or 50)
        quota_usage = int(limit_info.get("quota_usage") or 0)
        if quota_usage >= quota_total:
            raise MetaProviderException(
                "Instagram Graph API 24-hour content publishing quota exhausted.",
                code="IG_PUBLISHING_QUOTA_EXCEEDED",
                status_code=429,
                retry_after_seconds=3600,
                graph_code=9,
                graph_subcode=2207042,
            )

        child_ids: list[str] = []
        if media_type == "CAROUSEL":
            for item in media_items:
                child_payload: dict[str, Any] = {"is_carousel_item": True}
                if str(item.get("media_kind", "IMAGE")).upper() == "VIDEO":
                    child_payload["media_type"] = "VIDEO"
                    child_payload["video_url"] = item["url"]
                else:
                    child_payload["image_url"] = item["url"]
                child_res = await self.client.create_ig_media_container(
                    ig_user_id=ig_user_id, access_token=access_token, payload=child_payload
                )
                child_id = str(child_res["id"])
                child_ids.append(child_id)
                child_status = await self.client.get_ig_container_status(
                    container_id=child_id, access_token=access_token
                )
                norm_child_status = map_ig_container_status(child_status.get("status_code"))
                if norm_child_status in ("ERROR", "EXPIRED"):
                    raise MetaProviderException(
                        f"Instagram carousel child container failed with status {norm_child_status}.",
                        code="IG_CONTAINER_FAILED",
                        status_code=400,
                    )

            parent_res = await self.client.create_ig_media_container(
                ig_user_id=ig_user_id,
                access_token=access_token,
                payload={
                    "media_type": "CAROUSEL",
                    "caption": caption,
                    "children": ",".join(child_ids),
                },
            )
            container_id = str(parent_res["id"])
        else:
            first = media_items[0]
            payload: dict[str, Any] = {}
            if media_type == "PHOTO":
                payload = {"image_url": first["url"], "caption": caption}
            elif media_type == "STORIES":
                payload = {"media_type": "STORIES"}
                if str(first.get("media_kind", "IMAGE")).upper() == "VIDEO":
                    payload["video_url"] = first["url"]
                else:
                    payload["image_url"] = first["url"]
            else:
                payload = {
                    "media_type": "REELS" if media_type == "REELS" else "VIDEO",
                    "video_url": first["url"],
                    "caption": caption,
                }
            cnt_res = await self.client.create_ig_media_container(
                ig_user_id=ig_user_id, access_token=access_token, payload=payload
            )
            container_id = str(cnt_res["id"])

        # Step 2: Poll container status until FINISHED (reject ERROR/EXPIRED; report IN_PROGRESS for retry)
        status_res = await self.client.get_ig_container_status(
            container_id=container_id, access_token=access_token
        )
        c_status = map_ig_container_status(status_res.get("status_code"))
        if c_status == "IN_PROGRESS":
            return {
                "ig_container_id": container_id,
                "ig_child_container_ids": child_ids,
                "ig_container_status": "IN_PROGRESS",
                "id": None,
                "pending_publish": True,
            }
        if c_status in ("ERROR", "EXPIRED"):
            raise MetaProviderException(
                f"Instagram container '{container_id}' transitioned to '{c_status}'.",
                code=f"IG_CONTAINER_{c_status}",
                status_code=400,
            )

        # Step 3: Final media_publish
        pub_res = await self.client.publish_ig_container(
            ig_user_id=ig_user_id, creation_id=container_id, access_token=access_token
        )
        return {
            "ig_container_id": container_id,
            "ig_child_container_ids": child_ids,
            "ig_container_status": "PUBLISHED",
            "id": str(pub_res.get("id") or container_id),
            "permalink": pub_res.get("permalink"),
        }

    async def fetch_comments(
        self,
        *,
        object_id: str,
        access_token: str,
        is_instagram: bool,
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            sfx = _suffix(object_id)
            return [
                {
                    "id": f"{'ig' if is_instagram else 'fb'}_cmt_{sfx}_1",
                    "post_id": object_id,
                    "author_id": "viewer_901",
                    "author_name": "Elena Rostova",
                    "author_username": "elena.rostova",
                    "message": "Love the new Austin storefront hours and weekend launch!",
                    "is_hidden": False,
                    "created_time": datetime.now(timezone.utc) - timedelta(hours=2),
                },
                {
                    "id": f"{'ig' if is_instagram else 'fb'}_cmt_{sfx}_2",
                    "post_id": object_id,
                    "author_id": "spam_902",
                    "author_name": "Promo Bot",
                    "author_username": "promo.bot.test",
                    "message": "Suspicious discount link comment awaiting manual moderation.",
                    "is_hidden": False,
                    "created_time": datetime.now(timezone.utc) - timedelta(minutes=30),
                },
            ]
        raw = await self.client.list_comments(
            object_id=object_id, access_token=access_token, is_instagram=is_instagram
        )
        normalized: list[dict[str, Any]] = []
        for item in raw:
            from_obj = item.get("from") or {}
            raw_ts = item.get("timestamp") or item.get("created_time")
            ts = (
                datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
                if raw_ts
                else datetime.now(timezone.utc)
            )
            normalized.append(
                {
                    "id": str(item["id"]),
                    "post_id": object_id,
                    "author_id": from_obj.get("id"),
                    "author_name": from_obj.get("name"),
                    "author_username": item.get("username") or from_obj.get("username"),
                    "message": str(item.get("text") or item.get("message") or ""),
                    "is_hidden": bool(item.get("hidden") or item.get("is_hidden") or False),
                    "created_time": ts,
                    "raw": item,
                }
            )
        return normalized

    async def reply_comment(
        self,
        *,
        comment_id: str,
        message: str,
        access_token: str,
        is_instagram: bool,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{comment_id}:{message}")
            return {"id": f"reply_{sfx}", "sandbox_mock": True}
        return await self.client.reply_to_comment(
            comment_id=comment_id,
            message=message,
            access_token=access_token,
            is_instagram=is_instagram,
        )

    async def set_comment_hidden(
        self,
        *,
        comment_id: str,
        hidden: bool,
        access_token: str,
        is_instagram: bool,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"success": True, "is_hidden": hidden, "sandbox_mock": True}
        return await self.client.set_comment_hidden(
            comment_id=comment_id,
            hidden=hidden,
            access_token=access_token,
            is_instagram=is_instagram,
        )

    async def delete_comment(self, *, comment_id: str, access_token: str) -> bool:
        if self.sandbox_mode:
            return True
        return await self.client.delete_comment(comment_id=comment_id, access_token=access_token)

    async def fetch_insights(
        self,
        *,
        subject_id: str,
        access_token: str,
        is_instagram: bool,
        period: str = "day",
    ) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        date_key = now.strftime("%Y-%m-%d")
        if self.sandbox_mode:
            if is_instagram:
                return [
                    {
                        "metric_name": "views",
                        "metric_period": period,
                        "metric_value": 14820.0,
                        "snapshot_date_key": date_key,
                        "note": "Unified Meta 'views' metric (replaces deprecated impressions/plays).",
                    },
                    {
                        "metric_name": "reach",
                        "metric_period": period,
                        "metric_value": 9410.0,
                        "snapshot_date_key": date_key,
                        "note": "Instagram Professional Reach.",
                    },
                    {
                        "metric_name": "accounts_engaged",
                        "metric_period": period,
                        "metric_value": 1120.0,
                        "snapshot_date_key": date_key,
                        "note": "Instagram Accounts Engaged.",
                    },
                    {
                        "metric_name": "total_interactions",
                        "metric_period": period,
                        "metric_value": 1645.0,
                        "snapshot_date_key": date_key,
                        "note": "Instagram Total Interactions.",
                    },
                ]
            return [
                {
                    "metric_name": "page_views_total",
                    "metric_period": period,
                    "metric_value": 2430.0,
                    "snapshot_date_key": date_key,
                    "note": "Facebook Page Views Total (Graph API v27.0).",
                },
                {
                    "metric_name": "page_follows",
                    "metric_period": period,
                    "metric_value": 18420.0,
                    "snapshot_date_key": date_key,
                    "note": "Facebook Page Follows (replaces deprecated page_fans).",
                },
                {
                    "metric_name": "page_post_engagements",
                    "metric_period": period,
                    "metric_value": 890.0,
                    "snapshot_date_key": date_key,
                    "note": "Facebook Page Post Engagements.",
                },
                {
                    "metric_name": "page_media_view",
                    "metric_period": period,
                    "metric_value": 11250.0,
                    "snapshot_date_key": date_key,
                    "note": "Facebook Page Media Views (replaces deprecated page_impressions).",
                },
            ]

        raw = (
            await self.client.get_instagram_insights(
                ig_user_id=subject_id, access_token=access_token, period=period
            )
            if is_instagram
            else await self.client.get_facebook_page_insights(
                page_id=subject_id, page_token=access_token, period=period
            )
        )
        snapshots: list[dict[str, Any]] = []
        for entry in raw:
            name = str(entry.get("name") or "")
            vals = entry.get("values") or []
            latest = vals[-1] if isinstance(vals, list) and vals else {}
            raw_val = latest.get("value", 0)
            num_val = float(raw_val) if isinstance(raw_val, (int, float)) else 0.0
            snapshots.append(
                {
                    "metric_name": name,
                    "metric_period": str(entry.get("period") or period),
                    "metric_value": num_val,
                    "snapshot_date_key": str(latest.get("end_time") or date_key)[:10],
                    "note": "Verified Meta Graph Insights metric.",
                }
            )
        return snapshots

    async def subscribe_page_webhooks(
        self,
        *,
        page_id: str,
        page_token: str,
        subscribed_fields: list[str] | None = None,
    ) -> dict[str, Any]:
        fields = subscribed_fields or ["feed", "mention"]
        if self.sandbox_mode:
            return {"success": True, "subscribed_fields": fields, "sandbox_mock": True}
        res = await self.client.subscribe_page_webhooks(
            page_id=page_id, page_token=page_token, subscribed_fields=fields
        )
        return {"success": bool(res.get("success", True)), "subscribed_fields": fields}

    async def fetch_dm_conversations(
        self,
        *,
        object_id: str,
        access_token: str,
        is_instagram: bool,
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            sfx = _suffix(object_id)
            prefix = "igdm" if is_instagram else "fbdm"
            return [
                {
                    "id": f"{prefix}_conv_{sfx}_1",
                    "participants": [
                        {"id": f"{prefix}_cust_{sfx}", "name": "Maya Lin", "username": "maya.lin"}
                    ],
                    "messages": [
                        {
                            "id": f"{prefix}_msg_{sfx}_1",
                            "message": (
                                "Hi! Do you offer same-day appointments at your Austin branch?"
                            ),
                            "from": {
                                "id": f"{prefix}_cust_{sfx}",
                                "name": "Maya Lin",
                                "username": "maya.lin",
                            },
                            "created_time": (
                                datetime.now(timezone.utc) - timedelta(hours=1)
                            ).isoformat(),
                            "attachments": [],
                        }
                    ],
                }
            ]
        raw = await self.client.list_conversations(
            object_id=object_id,
            platform_param="instagram" if is_instagram else "messenger",
            access_token=access_token,
        )
        normalized: list[dict[str, Any]] = []
        for conv in raw:
            participants = (conv.get("participants") or {}).get("data", [])
            msgs = (conv.get("messages") or {}).get("data", [])
            normalized.append(
                {
                    "id": str(conv.get("id") or ""),
                    "participants": participants,
                    "messages": msgs,
                }
            )
        return normalized

    async def send_dm_message(
        self,
        *,
        sender_object_id: str,
        recipient_id: str,
        message_text: str,
        access_token: str,
        attachment_url: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{sender_object_id}:{recipient_id}:{message_text}")
            return {
                "recipient_id": recipient_id,
                "message_id": f"m_{sfx}",
                "sandbox_mock": True,
            }
        return await self.client.send_direct_message(
            sender_object_id=sender_object_id,
            recipient_id=recipient_id,
            message_text=message_text,
            access_token=access_token,
            attachment_url=attachment_url,
        )
