"""
X (Twitter) API v2 Channel Adapter implementing IntegrationProviderAdapterPort.
Supports OAuth 2.0 PKCE + tenant BYOK credentials, 2h token refresh, token revocation,
GET /2/users/me discovery, native v2 chunked media uploads (/2/media/upload/*),
single/media/reply/quote/thread publishing, mentions & conversation retrieval,
manual likes/reposts, 7-day recent search, 30-day author metrics, and CRC/HMAC webhooks.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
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
from app.modules.integrations.x.client import (
    X_OAUTH_REVOKE_URL,
    XHttpClient,
    XProviderException,
    verify_x_webhook_signature,
)
from app.modules.integrations.x.validators import X_NON_PUBLIC_METRICS_WINDOW_DAYS


def _suffix(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]


class XAdapter(IntegrationProviderAdapterPort):
    """Unified adapter for X (Twitter) API v2 accounts, publishing, mentions & analytics."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: XHttpClient | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.X_SANDBOX_SCENARIO or "healthy"
        self.client = http_client or XHttpClient(
            base_url=settings.X_API_BASE_URL,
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
        params: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id or "mock_x_client_id",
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
        if self.sandbox_mode:
            seed = f"x:{code}:{client_id}"
            suf = _suffix(seed)
            granted = list(
                scopes
                or ["tweet.read", "tweet.write", "users.read", "offline.access", "media.write"]
            )
            has_refresh = "offline.access" in granted
            return OAuthTokenBundle(
                access_token=f"sandbox_x_access_{suf}",
                refresh_token=f"sandbox_x_refresh_{suf}" if has_refresh else None,
                token_type="Bearer",
                expires_in_seconds=7200,  # Official X v2 2-hour TTL
                refresh_expires_in_seconds=86400 * 180 if has_refresh else None,
                granted_scopes=granted,
                raw_metadata={"sandbox": True, "provider_key": "x", "expires_in": 7200},
            )

        payload = await self.client.exchange_code(
            token_url=token_url,
            code=code,
            redirect_uri=redirect_uri,
            client_id=client_id,
            client_secret=client_secret,
            code_verifier=code_verifier,
        )
        raw_scope = str(payload.get("scope") or "")
        granted_scopes = (
            [s.strip() for s in raw_scope.replace(",", " ").split() if s.strip()]
            if raw_scope
            else list(scopes or [])
        )
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token"),
            token_type=str(payload.get("token_type") or "Bearer"),
            expires_in_seconds=int(payload.get("expires_in", 7200)),
            granted_scopes=granted_scopes,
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
        if self.sandbox_mode:
            if self.sandbox_scenario == "token_expired" or "expired" in refresh_token:
                raise XProviderException(
                    "Sandbox X refresh token expired; reauthorization required.",
                    code="X_UNAUTHORIZED",
                    status_code=401,
                )
            suf = _suffix(f"refresh:{refresh_token}:{client_id}")
            return OAuthTokenBundle(
                access_token=f"sandbox_x_access_ref_{suf}",
                refresh_token=f"sandbox_x_refresh_rot_{suf}",
                token_type="Bearer",
                expires_in_seconds=7200,
                refresh_expires_in_seconds=86400 * 180,
                granted_scopes=[
                    "tweet.read",
                    "tweet.write",
                    "users.read",
                    "offline.access",
                    "media.write",
                ],
                raw_metadata={"sandbox": True, "refreshed": True, "expires_in": 7200},
            )

        payload = await self.client.refresh_token(
            token_url=token_url,
            refresh_token=refresh_token,
            client_id=client_id,
            client_secret=client_secret,
        )
        raw_scope = str(payload.get("scope") or "")
        granted_scopes = (
            [s.strip() for s in raw_scope.replace(",", " ").split() if s.strip()]
            if raw_scope
            else []
        )
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token") or refresh_token,
            token_type=str(payload.get("token_type") or "Bearer"),
            expires_in_seconds=int(payload.get("expires_in", 7200)),
            granted_scopes=granted_scopes,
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
        if self.sandbox_mode:
            return True
        target = revoke_url or X_OAUTH_REVOKE_URL
        return await self.client.revoke_token(
            revoke_url=target,
            token=token,
            client_id=client_id,
            client_secret=client_secret,
        )

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        if self.sandbox_mode:
            suf = _suffix(f"x_user:{access_token}")
            uid = f"178000{int(suf, 16) % 1000000:06d}"
            handle = f"socionai_growth_{suf[:4]}"
            return DiscoveredExternalAccount(
                provider_account_id=uid,
                account_name=handle,
                display_name=f"SocionAI Official (@{handle})",
                account_type="X_BUSINESS_VERIFIED",
                provider_user_id=uid,
                profile_image_url=f"https://cdn.example.invalid/x/{suf}/avatar.png",
                granted_scopes=list(scopes),
                available_capabilities=["account.read", "posts.create", "media.upload"],
                provider_metadata={
                    "description": "SocionAI Enterprise AI Marketing Automation on X",
                    "username": handle,
                    "name": "SocionAI Official",
                    "verified": True,
                    "verified_type": "business",
                    "is_premium": True,
                    "profile_image_url": f"https://cdn.example.invalid/x/{suf}/avatar.png",
                    "public_metrics": {
                        "followers_count": 14820,
                        "following_count": 312,
                        "tweet_count": 1284,
                        "listed_count": 97,
                    },
                    "granted_scopes": list(scopes),
                },
            )

        res = await self.client.get_authenticated_user(access_token)
        data = res.get("data") or {}
        metrics = data.get("public_metrics") or {}
        verified_type = str(data.get("verified_type") or "none")
        verified = bool(data.get("verified")) or verified_type in ("blue", "business", "government")
        uid = str(data.get("id") or "")
        handle = str(data.get("username") or "")
        display = str(data.get("name") or handle or "X Account")
        return DiscoveredExternalAccount(
            provider_account_id=uid,
            account_name=handle or display,
            display_name=display,
            account_type=(
                "X_PREMIUM_PROFILE" if verified_type in ("blue", "business") else "X_USER_PROFILE"
            ),
            provider_user_id=uid or None,
            profile_image_url=data.get("profile_image_url"),
            granted_scopes=list(scopes),
            available_capabilities=["account.read", "posts.create", "media.upload"],
            provider_metadata={
                "description": data.get("description"),
                "username": handle,
                "name": display,
                "profile_image_url": data.get("profile_image_url"),
                "verified": verified,
                "verified_type": verified_type,
                "is_premium": verified_type in ("blue", "business", "government"),
                "public_metrics": metrics,
                "granted_scopes": list(scopes),
            },
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        primary = await self.get_connected_account(
            provider_key=provider_key,
            access_token=access_token,
            scopes=scopes,
        )
        return [primary]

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
                status="EXPIRED",
                token_valid=False,
                sanitized_message="X access token expired (2h lifetime); refresh required.",
                checked_at=now,
            )
        if self.sandbox_mode:
            if self.sandbox_scenario == "token_expired":
                return ConnectionHealthResult(
                    healthy=False,
                    status="REAUTHORIZATION_REQUIRED",
                    token_valid=False,
                    sanitized_message="Sandbox X token expired.",
                    checked_at=now,
                )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="Sandbox X v2 OAuth connection healthy.",
                checked_at=now,
                details={"provider_key": "x", "api_version": "v2"},
            )

        try:
            acct = await self.get_connected_account(
                provider_key=provider_key,
                access_token=access_token,
                scopes=[],
            )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="X API v2 GET /2/users/me check succeeded.",
                checked_at=now,
                details={"x_user_id": acct.provider_account_id, "username": acct.account_name},
            )
        except XProviderException as exc:
            return ConnectionHealthResult(
                healthy=False,
                status="REAUTHORIZATION_REQUIRED" if exc.status_code == 401 else "ERROR",
                token_valid=exc.status_code != 401,
                sanitized_message=exc.message,
                checked_at=now,
                details=exc.details,
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        return list(PROVIDER_SEEDS_BY_KEY["x"].capabilities)

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        lower_headers = {k.lower(): v for k, v in headers.items()}
        sig = lower_headers.get("x-twitter-webhooks-signature")
        verified = False
        if sig and signing_secret:
            verified = verify_x_webhook_signature(payload_bytes, sig, signing_secret)
        elif self.sandbox_mode and lower_headers.get("x-sandbox-verified") == "true":
            verified = True

        try:
            data = json.loads(payload_bytes.decode("utf-8")) if payload_bytes else {}
        except Exception:
            data = {}

        if not verified:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="unknown",
                route_key=None,
                sanitized_reason="Invalid X-Twitter-Webhooks-Signature HMAC-SHA256 digest.",
                payload=data if isinstance(data, dict) else {},
            )

        account_id = str(data.get("for_user_id") or "")
        event_type = "account_activity"
        event_id = str(data.get("event_id") or "")
        for key in ("tweet_create_events", "tweet_delete_events", "favorite_events"):
            if isinstance(data.get(key), list) and data[key]:
                event_type = key
                first = data[key][0]
                if not event_id and isinstance(first, dict):
                    event_id = str(first.get("id_str") or first.get("id") or "")
                break
        if not event_id:
            event_id = hashlib.sha256(payload_bytes).hexdigest()[:24]

        raw_ts = lower_headers.get("x-webhook-timestamp") or data.get("timestamp")
        event_ts: datetime | None = None
        if raw_ts is not None:
            try:
                if str(raw_ts).isdigit():
                    val = int(raw_ts)
                    if val > 10_000_000_000:
                        val = val // 1000
                    event_ts = datetime.fromtimestamp(val, tz=timezone.utc)
                else:
                    event_ts = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
            except Exception:
                event_ts = None

        return WebhookVerificationResult(
            is_valid=True,
            event_id=event_id,
            event_type=event_type,
            route_key=account_id or None,
            event_timestamp=event_ts,
            payload=data if isinstance(data, dict) else {},
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        if self.sandbox_mode and "simulate_rate_limit" in access_token:
            return SyncPageResult(
                items_processed=0,
                has_more=False,
                rate_limit_remaining=0,
                rate_limit_limit=100,
                retry_after_seconds=60,
                metadata={"simulated_429": True},
            )
        if self.sandbox_mode and any(
            k in access_token.lower()
            for k in ("simulate_revoked", "simulate_expired", "invalid_grant")
        ):
            raise XProviderException(
                "Simulated permanent OAuth token revocation.",
                code="INVALID_GRANT",
                status_code=401,
            )
        acct = await self.get_connected_account(
            provider_key=provider_key, access_token=access_token, scopes=[]
        )
        if resource_type == "mentions":
            res = await self.sync_mentions(
                access_token=access_token,
                x_user_id=acct.provider_account_id,
                since_id=cursor,
            )
            items = res.get("data") or []
            meta = res.get("meta") or {}
            return SyncPageResult(
                items_processed=len(items),
                next_cursor=meta.get("newest_id"),
                has_more=bool(meta.get("next_token")),
                metadata={"read_units": len(items) + 1, "items": items},
            )

        res = await self.sync_user_tweets(
            access_token=access_token,
            x_user_id=acct.provider_account_id,
            since_id=cursor,
        )
        items = res.get("data") or []
        meta = res.get("meta") or {}
        return SyncPageResult(
            items_processed=len(items),
            next_cursor=meta.get("newest_id"),
            has_more=bool(meta.get("next_token")),
            metadata={"read_units": len(items) + 1, "items": items},
        )

    # ── Native v2 Media Upload ────────────────────────────────────────────────

    async def upload_media_v2(
        self,
        *,
        access_token: str,
        media_category: str,
        mime_type: str,
        size_bytes: int,
        payload_bytes: bytes | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            if self.sandbox_scenario == "missing_media_write":
                raise XProviderException(
                    "OAuth token lacks required 'media.write' scope for /2/media/upload.",
                    code="X_FORBIDDEN",
                    status_code=403,
                )
            suf = _suffix(f"media:{media_category}:{mime_type}:{size_bytes}")
            media_id = f"1890{int(suf, 16) % 100000000:08d}"
            return {
                "data": {
                    "id": media_id,
                    "media_key": f"3_{media_id}",
                    "media_category": media_category,
                    "size": size_bytes,
                    "expires_after_secs": 86400,
                    "processing_info": {
                        "state": "succeeded",
                        "progress_percent": 100,
                    },
                },
                "sandbox": True,
                "v2_endpoints_used": [
                    "POST /2/media/upload/initialize",
                    "POST /2/media/upload/{id}/append",
                    "POST /2/media/upload/{id}/finalize",
                ],
            }

        raw = payload_bytes or b"mock"
        return await self.client.upload_media_bytes_v2(
            access_token=access_token,
            payload_bytes=raw,
            media_type=mime_type,
            media_category=media_category,
        )

    # ── Post Creation & Deletion ──────────────────────────────────────────────

    async def publish_tweet(
        self,
        *,
        access_token: str,
        text: str | None = None,
        media_ids: list[str] | None = None,
        in_reply_to_tweet_id: str | None = None,
        quote_tweet_id: str | None = None,
        reply_settings: str | None = None,
        segment_index: int = 0,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            if self.sandbox_scenario == "rate_limited":
                raise XProviderException(
                    "X write rate limit reached (50 requests / 15 min).",
                    code="X_RATE_LIMITED",
                    status_code=429,
                    retry_after_seconds=900,
                )
            if self.sandbox_scenario == "partial_thread_failure" and segment_index == 1:
                raise XProviderException(
                    "Simulated upstream 503 failure mid-thread for retry verification.",
                    code="X_UPSTREAM_ERROR",
                    status_code=503,
                    retry_after_seconds=30,
                )
            seed = f"tweet:{text or ''}:{in_reply_to_tweet_id or ''}:{quote_tweet_id or ''}:{segment_index}"
            suf = _suffix(seed)
            tid = f"1900{int(suf, 16) % 1000000000:09d}"
            return {
                "data": {
                    "id": tid,
                    "text": text or "",
                    "conversation_id": in_reply_to_tweet_id or tid,
                    "edit_history_tweet_ids": [tid],
                },
                "sandbox": True,
            }

        return await self.client.create_tweet(
            access_token=access_token,
            text=text,
            media_ids=media_ids,
            in_reply_to_tweet_id=in_reply_to_tweet_id,
            quote_tweet_id=quote_tweet_id,
            reply_settings=reply_settings,
        )

    async def delete_tweet(self, *, access_token: str, tweet_id: str) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"data": {"deleted": True}, "tweet_id": tweet_id, "sandbox": True}
        return await self.client.delete_tweet(access_token=access_token, tweet_id=tweet_id)

    # ── Mentions, Timelines, Conversation & Search ────────────────────────────

    async def sync_mentions(
        self,
        *,
        access_token: str,
        x_user_id: str,
        since_id: str | None = None,
        max_results: int = 20,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            if self.sandbox_scenario == "permission_denied":
                raise XProviderException(
                    "Mentions read requires Pay-Per-Use or Basic/Pro X tier access.",
                    code="X_FORBIDDEN",
                    status_code=403,
                )
            now = datetime.now(timezone.utc)
            m1_id = f"1910{_suffix(f'{x_user_id}:m1')[:6]}"
            m2_id = f"1911{_suffix(f'{x_user_id}:m2')[:6]}"
            return {
                "data": [
                    {
                        "id": m1_id,
                        "text": "@socionai_growth Loving the new multi-location campaign analytics!",
                        "conversation_id": m1_id,
                        "author_id": "22001001",
                        "created_at": (now - timedelta(hours=2)).isoformat(),
                        "public_metrics": {
                            "like_count": 14,
                            "reply_count": 2,
                            "retweet_count": 3,
                            "quote_count": 1,
                        },
                    },
                    {
                        "id": m2_id,
                        "text": "@socionai_growth Can our branch team schedule Q4 threads with media?",
                        "conversation_id": m2_id,
                        "author_id": "22001002",
                        "created_at": (now - timedelta(minutes=35)).isoformat(),
                        "public_metrics": {
                            "like_count": 7,
                            "reply_count": 1,
                            "retweet_count": 0,
                            "quote_count": 0,
                        },
                    },
                ],
                "includes": {
                    "users": [
                        {"id": "22001001", "username": "sarah_growth", "name": "Sarah Jenkins"},
                        {"id": "22001002", "username": "marcus_retail", "name": "Marcus Rivera"},
                    ]
                },
                "meta": {"result_count": 2, "newest_id": m2_id, "oldest_id": m1_id},
                "sandbox": True,
            }

        return await self.client.get_user_mentions(
            access_token=access_token,
            x_user_id=x_user_id,
            since_id=since_id,
            max_results=max_results,
        )

    async def sync_user_tweets(
        self,
        *,
        access_token: str,
        x_user_id: str,
        since_id: str | None = None,
        max_results: int = 20,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            now = datetime.now(timezone.utc)
            recent_id = f"1920{_suffix(f'{x_user_id}:t1')[:6]}"
            older_id = f"1915{_suffix(f'{x_user_id}:t2')[:6]}"
            return {
                "data": [
                    {
                        "id": recent_id,
                        "text": "Launching unified omnichannel social scheduling with SocionAI!",
                        "conversation_id": recent_id,
                        "author_id": x_user_id,
                        "created_at": (now - timedelta(days=3)).isoformat(),
                        "public_metrics": {
                            "retweet_count": 19,
                            "reply_count": 6,
                            "like_count": 84,
                            "quote_count": 5,
                            "bookmark_count": 12,
                        },
                        "non_public_metrics": {
                            "impression_count": 4820,
                            "url_link_clicks": 215,
                            "user_profile_clicks": 93,
                        },
                    },
                    {
                        "id": older_id,
                        "text": "Older post outside X 30-day non_public_metrics availability window.",
                        "conversation_id": older_id,
                        "author_id": x_user_id,
                        "created_at": (
                            now - timedelta(days=X_NON_PUBLIC_METRICS_WINDOW_DAYS + 5)
                        ).isoformat(),
                        "public_metrics": {
                            "retweet_count": 9,
                            "reply_count": 2,
                            "like_count": 41,
                            "quote_count": 1,
                            "bookmark_count": 4,
                        },
                    },
                ],
                "meta": {"result_count": 2, "newest_id": recent_id},
                "sandbox": True,
            }

        return await self.client.get_user_tweets(
            access_token=access_token,
            x_user_id=x_user_id,
            since_id=since_id,
            max_results=max_results,
            include_non_public=True,
        )

    async def search_recent(
        self,
        *,
        access_token: str,
        query: str,
        since_id: str | None = None,
        max_results: int = 20,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            now = datetime.now(timezone.utc)
            rid = f"1930{_suffix(query)[:6]}"
            return {
                "data": [
                    {
                        "id": rid,
                        "text": f"Mentioning topic '{query}' within last 7 days on X.",
                        "conversation_id": rid,
                        "author_id": "33001001",
                        "created_at": (now - timedelta(days=1)).isoformat(),
                        "public_metrics": {
                            "like_count": 5,
                            "reply_count": 1,
                            "retweet_count": 2,
                            "quote_count": 0,
                        },
                    }
                ],
                "includes": {
                    "users": [
                        {"id": "33001001", "username": "industry_watch", "name": "Industry Watch"}
                    ]
                },
                "meta": {"result_count": 1, "newest_id": rid},
                "sandbox": True,
            }

        return await self.client.search_recent_tweets(
            access_token=access_token,
            query=query,
            since_id=since_id,
            max_results=max_results,
        )

    # ── Manual Engagement Actions ─────────────────────────────────────────────

    async def like_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"data": {"liked": True}, "tweet_id": tweet_id, "sandbox": True}
        return await self.client.like_tweet(
            access_token=access_token, x_user_id=x_user_id, tweet_id=tweet_id
        )

    async def unlike_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"data": {"liked": False}, "tweet_id": tweet_id, "sandbox": True}
        return await self.client.unlike_tweet(
            access_token=access_token, x_user_id=x_user_id, tweet_id=tweet_id
        )

    async def repost_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"data": {"retweeted": True}, "tweet_id": tweet_id, "sandbox": True}
        return await self.client.repost_tweet(
            access_token=access_token, x_user_id=x_user_id, tweet_id=tweet_id
        )

    async def unrepost_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"data": {"retweeted": False}, "tweet_id": tweet_id, "sandbox": True}
        return await self.client.unrepost_tweet(
            access_token=access_token, x_user_id=x_user_id, tweet_id=tweet_id
        )
