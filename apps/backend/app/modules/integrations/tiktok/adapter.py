"""TikTok Open API v2 Integration Adapter with deterministic sandbox mode."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

from app.core.config import settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.ports.base import (
    CapabilitySpec,
    ConnectionHealthResult,
    DiscoveredExternalAccount,
    IntegrationProviderAdapterPort,
    OAuthTokenBundle,
    SyncPageResult,
    WebhookVerificationResult,
)
from app.modules.integrations.tiktok.client import TikTokApiError, TikTokHttpClient


def _suffix(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]


class TikTokAdapter(IntegrationProviderAdapterPort):
    """Unified TikTok Login Kit & Content Posting API v2 adapter."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: TikTokHttpClient | None = None,
    ) -> None:
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.TIKTOK_SANDBOX_SCENARIO or "healthy"
        self.client = http_client or TikTokHttpClient()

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
            "client_key": client_id or "mock_tiktok_client_key",
            "response_type": "code",
            "scope": ",".join(scopes),
            "redirect_uri": redirect_uri,
            "state": state,
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if extra_params:
            for k, v in extra_params.items():
                if v is not None:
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
        if self.sandbox_mode:
            suf = _suffix(code or "tiktok_sandbox")
            return OAuthTokenBundle(
                access_token=f"mock_tt_access_{suf}",
                refresh_token=f"mock_tt_refresh_{suf}",
                expires_in_seconds=86400,
                token_type="Bearer",
                granted_scopes=list(
                    scopes
                    or [
                        "user.info.basic",
                        "user.info.profile",
                        "user.info.stats",
                        "video.publish",
                        "video.upload",
                    ]
                ),
            )

        data = await self.client.exchange_code(
            token_url=token_url or "https://open.tiktokapis.com/v2/oauth/token/",
            client_key=client_id,
            client_secret=client_secret,
            code=code,
            redirect_uri=redirect_uri,
            code_verifier=code_verifier,
        )
        raw_scopes = str(data.get("scope") or "")
        return OAuthTokenBundle(
            access_token=str(data.get("access_token") or ""),
            refresh_token=data.get("refresh_token"),
            expires_in_seconds=int(data.get("expires_in") or 86400),
            token_type=str(data.get("token_type") or "Bearer"),
            granted_scopes=[s.strip() for s in raw_scopes.split(",") if s.strip()],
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
            suf = _suffix(refresh_token or "tiktok_refresh")
            return OAuthTokenBundle(
                access_token=f"mock_tt_access_refreshed_{suf}",
                refresh_token=f"mock_tt_refresh_{suf}",
                expires_in_seconds=86400,
                token_type="Bearer",
                granted_scopes=["user.info.basic", "video.publish", "video.upload"],
            )
        data = await self.client.refresh_token(
            token_url=token_url or "https://open.tiktokapis.com/v2/oauth/token/",
            client_key=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
        )
        raw_scopes = str(data.get("scope") or "")
        return OAuthTokenBundle(
            access_token=str(data.get("access_token") or ""),
            refresh_token=data.get("refresh_token") or refresh_token,
            expires_in_seconds=int(data.get("expires_in") or 86400),
            token_type=str(data.get("token_type") or "Bearer"),
            granted_scopes=[s.strip() for s in raw_scopes.split(",") if s.strip()],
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
        await self.client.revoke_token(
            revoke_url=revoke_url or "https://open.tiktokapis.com/v2/oauth/revoke/",
            client_key=client_id,
            client_secret=client_secret,
            token=token,
        )
        return True

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        if self.sandbox_mode:
            suf = _suffix(access_token)
            return DiscoveredExternalAccount(
                provider_account_id=f"tt_open_{suf}",
                account_name=f"@socionai_creator_{suf}",
                display_name=f"SocionAI Creator ({suf})",
                account_type="TIKTOK_CREATOR",
                provider_user_id=f"tt_open_{suf}",
                granted_scopes=scopes,
                available_capabilities=[
                    cap.capability_key
                    for cap in self.get_capabilities("tiktok")
                    if cap.is_supported
                ],
                provider_metadata={
                    "username": f"socionai_creator_{suf}",
                    "follower_count": 12400,
                    "following_count": 180,
                    "likes_count": 98500,
                    "video_count": 42,
                    "is_verified": False,
                    "profile_deep_link": f"https://www.tiktok.com/@socionai_creator_{suf}",
                },
            )

        data = await self.client.get_user_info(access_token=access_token)
        user = (data.get("data") or {}).get("user") or {}
        open_id = str(user.get("open_id") or "")
        username = str(user.get("username") or open_id)
        return DiscoveredExternalAccount(
            provider_account_id=open_id,
            account_name=f"@{username}",
            display_name=str(user.get("display_name") or username),
            account_type="TIKTOK_CREATOR",
            provider_user_id=open_id,
            profile_image_url=user.get("avatar_url"),
            granted_scopes=scopes,
            available_capabilities=[
                cap.capability_key for cap in self.get_capabilities("tiktok") if cap.is_supported
            ],
            provider_metadata=user,
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        acct = await self.get_connected_account(
            provider_key=provider_key, access_token=access_token, scopes=scopes
        )
        return [acct]

    async def validate_connection(
        self,
        *,
        provider_key: str,
        access_token: str,
        token_expires_at: datetime | None,
    ) -> ConnectionHealthResult:
        now = datetime.now(timezone.utc)
        if self.sandbox_mode:
            return ConnectionHealthResult(
                healthy=True,
                status="ACTIVE",
                token_valid=True,
                sanitized_message="TikTok sandbox connection healthy.",
                checked_at=now,
            )
        try:
            await self.client.get_user_info(access_token=access_token)
            return ConnectionHealthResult(
                healthy=True,
                status="ACTIVE",
                token_valid=True,
                sanitized_message="TikTok API v2 connection verified.",
                checked_at=now,
            )
        except TikTokApiError as exc:
            return ConnectionHealthResult(
                healthy=False,
                status="EXPIRED" if exc.status_code == 401 else "ERROR",
                token_valid=exc.status_code != 401,
                sanitized_message=str(exc),
                checked_at=now,
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        spec = PROVIDER_SEEDS_BY_KEY.get("tiktok")
        if spec is None:
            return []
        return list(spec.capabilities)

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        sig = headers.get("TikTok-Signature") or headers.get("tiktok-signature") or ""
        try:
            data = json.loads(payload_bytes.decode("utf-8"))
        except UnicodeDecodeError, json.JSONDecodeError:
            data = {}
        if self.sandbox_mode and not signing_secret:
            return WebhookVerificationResult(
                is_valid=True,
                event_id=str(data.get("event_id") or "tt_evt_sandbox"),
                event_type=str(data.get("event") or "post.publish.complete"),
                payload=data,
            )
        expected = hmac.new(
            signing_secret.encode("utf-8"), payload_bytes, hashlib.sha256
        ).hexdigest()
        valid = bool(sig and hmac.compare_digest(sig, expected))
        return WebhookVerificationResult(
            is_valid=valid,
            event_id=str(data.get("event_id") or ""),
            event_type=str(data.get("event") or "unknown"),
            sanitized_reason=None if valid else "Invalid TikTok webhook signature",
            payload=data if valid else {},
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        return SyncPageResult(items_processed=0, has_more=False)

    async def publish_video_by_url(
        self,
        *,
        access_token: str,
        title: str,
        video_url: str,
        privacy_level: str = "PUBLIC_TO_EVERYONE",
        disable_duet: bool = False,
        disable_comment: bool = False,
        disable_stitch: bool = False,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            suf = _suffix(f"{title}:{video_url}")
            return {
                "publish_id": f"tt_pub_{suf}",
                "tiktok_video_id": f"tt_vid_{suf}",
                "share_url": f"https://www.tiktok.com/@socionai_creator/video/{suf}",
                "lifecycle_status": "PUBLISHED",
            }
        resp = await self.client.init_video_publish_by_url(
            access_token=access_token,
            title=title,
            video_url=video_url,
            privacy_level=privacy_level,
            disable_duet=disable_duet,
            disable_comment=disable_comment,
            disable_stitch=disable_stitch,
        )
        publish_id = str((resp.get("data") or {}).get("publish_id") or "")
        return {
            "publish_id": publish_id,
            "tiktok_video_id": None,
            "share_url": None,
            "lifecycle_status": "PROCESSING",
        }
