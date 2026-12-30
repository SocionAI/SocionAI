"""
Unified Pinterest API v5 Channel Adapter
implementing IntegrationProviderAdapterPort with deterministic sandbox execution,
continuous rotating refresh token handling, Trial vs Standard mode awareness,
3-step /v5/media video upload support, and Business Analytics v5.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

from app.core.config import settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.pinterest.client import (
    PinterestApiError,
    PinterestHttpClient,
    PinterestRateLimitHeaders,
)
from app.modules.integrations.pinterest.validators import PINTEREST_DEFAULT_OAUTH_SCOPES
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
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:10]


class PinterestAdapter(IntegrationProviderAdapterPort):
    """Unified adapter for Pinterest API v5 (OAuth 2.0, Boards, Pins, Media, Analytics)."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: PinterestHttpClient | None = None,
    ) -> None:
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.PINTEREST_SANDBOX_SCENARIO or "healthy"
        self.access_tier = (settings.PINTEREST_ACCESS_TIER or "TRIAL").strip().upper()
        self.continuous_refresh = bool(settings.PINTEREST_CONTINUOUS_REFRESH)
        self.client = http_client or PinterestHttpClient()

    # ── OAuth 2.0 + Rotating Continuous Refresh ───────────────────────────────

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
        resolved_scopes = scopes or list(PINTEREST_DEFAULT_OAUTH_SCOPES)
        # Official Pinterest OAuth /oauth/ expects comma-separated scope values
        params: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id or "mock_pinterest_app_id",
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": ",".join(resolved_scopes),
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if extra_params:
            for k, v in extra_params.items():
                if v is not None:
                    params[str(k)] = str(v)
        base = (authorize_url or settings.PINTEREST_OAUTH_AUTHORIZE_URL).split("?")[0]
        return f"{base}?{urlencode(params)}"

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
            if "deny" in code.lower():
                raise PinterestApiError(
                    status_code=400,
                    message="Pinterest user denied authorization.",
                    code="access_denied",
                    retryable=False,
                )
            seed = f"{code}:{redirect_uri}"
            suffix = _suffix(seed)
            return OAuthTokenBundle(
                access_token=f"pin_sandbox_at_{suffix}",
                refresh_token=f"pin_sandbox_rt_{suffix}",
                token_type="bearer",
                expires_in_seconds=30 * 86400,
                refresh_expires_in_seconds=60 * 86400,
                granted_scopes=list(scopes or PINTEREST_DEFAULT_OAUTH_SCOPES),
                provider_user_id=f"pin_uid_{suffix[:8]}",
                raw_metadata={
                    "continuous_refresh": self.continuous_refresh,
                    "access_tier": self.access_tier,
                    "sandbox": True,
                },
            )

        payload = await self.client.exchange_authorization_code(
            token_url=token_url,
            code=code,
            redirect_uri=redirect_uri,
            client_id=client_id,
            client_secret=client_secret,
            code_verifier=code_verifier,
            continuous_refresh=self.continuous_refresh,
        )
        raw_scope = str(payload.get("scope") or "")
        parsed_scopes = [
            s.strip() for part in raw_scope.split(",") for s in part.split() if s.strip()
        ]
        return OAuthTokenBundle(
            access_token=str(payload.get("access_token") or ""),
            refresh_token=payload.get("refresh_token"),
            token_type=str(payload.get("token_type") or "bearer"),
            expires_in_seconds=int(payload.get("expires_in") or 2592000),
            refresh_expires_in_seconds=(
                int(payload["refresh_token_expires_in"])
                if payload.get("refresh_token_expires_in") is not None
                else None
            ),
            granted_scopes=parsed_scopes or list(scopes or PINTEREST_DEFAULT_OAUTH_SCOPES),
            raw_metadata={
                "continuous_refresh": self.continuous_refresh,
                "access_tier": self.access_tier,
                "response_type": payload.get("response_type"),
            },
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
            if "invalid" in refresh_token.lower() or "revoked" in refresh_token.lower():
                raise PinterestApiError(
                    status_code=401,
                    message="Pinterest refresh token expired or revoked.",
                    code="invalid_grant",
                    retryable=False,
                )
            rot_suffix = _suffix(f"rot:{refresh_token}")
            return OAuthTokenBundle(
                access_token=f"pin_sandbox_at_{rot_suffix}",
                refresh_token=f"pin_sandbox_rt_{rot_suffix}",
                token_type="bearer",
                expires_in_seconds=30 * 86400,
                refresh_expires_in_seconds=60 * 86400,
                raw_metadata={
                    "continuous_refresh": True,
                    "refresh_token_rotated": True,
                    "sandbox": True,
                },
            )

        payload = await self.client.refresh_access_token(
            token_url=token_url,
            refresh_token=refresh_token,
            client_id=client_id,
            client_secret=client_secret,
            continuous_refresh=self.continuous_refresh,
        )
        new_refresh = payload.get("refresh_token") or refresh_token
        raw_scope = str(payload.get("scope") or "")
        parsed_scopes = [
            s.strip() for part in raw_scope.split(",") for s in part.split() if s.strip()
        ]
        return OAuthTokenBundle(
            access_token=str(payload.get("access_token") or ""),
            refresh_token=str(new_refresh),
            token_type=str(payload.get("token_type") or "bearer"),
            expires_in_seconds=int(payload.get("expires_in") or 2592000),
            refresh_expires_in_seconds=(
                int(payload["refresh_token_expires_in"])
                if payload.get("refresh_token_expires_in") is not None
                else None
            ),
            granted_scopes=parsed_scopes,
            raw_metadata={
                "continuous_refresh": self.continuous_refresh,
                "refresh_token_rotated": bool(payload.get("refresh_token")),
            },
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
        target_url = revoke_url or "https://api.pinterest.com/v5/oauth/token/revoke"
        return await self.client.revoke_token(
            revoke_url=target_url,
            token=token,
            client_id=client_id,
            client_secret=client_secret,
        )

    # ── Account Discovery & Health ────────────────────────────────────────────

    def _sandbox_account(self, access_token: str, scopes: list[str]) -> DiscoveredExternalAccount:
        suffix = _suffix(access_token)[:8]
        acct_type = "PINNER" if self.sandbox_scenario == "pinner_only" else "BUSINESS"
        username = f"socionai_studio_{suffix[:4]}"
        return DiscoveredExternalAccount(
            provider_account_id=f"pin_acct_{suffix}",
            account_name=username,
            display_name="SocionAI Design Studio"
            if acct_type == "BUSINESS"
            else "SocionAI Creator",
            account_type=acct_type,
            provider_user_id=f"pin_acct_{suffix}",
            profile_image_url=f"https://i.pinimg.com/280x280_RS/sandbox/{suffix}.jpg",
            granted_scopes=scopes,
            available_capabilities=[
                cap.capability_key for cap in self.get_capabilities("pinterest") if cap.is_supported
            ],
            provider_metadata={
                "id": f"pin_acct_{suffix}",
                "username": username,
                "business_name": "SocionAI Growth Studio" if acct_type == "BUSINESS" else None,
                "account_type": acct_type,
                "profile_url": f"https://www.pinterest.com/{username}/",
                "website_url": "https://socionaigrowth.example.com",
                "about": "Official visual brand showcase powered by SocionAI.",
                "follower_count": 4820,
                "following_count": 115,
                "board_count": 6,
                "pin_count": 42,
                "monthly_views": 124500 if acct_type == "BUSINESS" else 0,
                "access_tier": self.access_tier,
                "sandbox": True,
            },
        )

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        if self.sandbox_mode:
            return self._sandbox_account(access_token, scopes)

        raw = await self.client.get_user_account(access_token=access_token)
        raw.pop("_rate_limit", None)
        uid = str(raw.get("id") or raw.get("username") or "unknown")
        username = str(raw.get("username") or uid)
        acct_type = str(raw.get("account_type") or "PINNER").upper()
        display = str(raw.get("business_name") or username)
        return DiscoveredExternalAccount(
            provider_account_id=uid,
            account_name=username,
            display_name=display,
            account_type=acct_type,
            provider_user_id=uid,
            profile_image_url=raw.get("profile_image"),
            granted_scopes=scopes,
            available_capabilities=[
                cap.capability_key for cap in self.get_capabilities("pinterest") if cap.is_supported
            ],
            provider_metadata={
                **raw,
                "profile_url": f"https://www.pinterest.com/{username}/",
                "access_tier": self.access_tier,
            },
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        if self.sandbox_mode and self.sandbox_scenario == "no_accounts":
            return []
        account = await self.get_connected_account(
            provider_key=provider_key,
            access_token=access_token,
            scopes=scopes,
        )
        return [account]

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
                sanitized_message="Pinterest access token has expired and requires refresh.",
                checked_at=now,
            )
        if self.sandbox_mode:
            if "revoked" in access_token.lower() or self.sandbox_scenario == "revoked":
                return ConnectionHealthResult(
                    healthy=False,
                    status="REVOKED",
                    token_valid=False,
                    sanitized_message="Pinterest access token revoked or invalid (401).",
                    checked_at=now,
                )
            return ConnectionHealthResult(
                healthy=True,
                status="CONNECTED",
                token_valid=True,
                sanitized_message="Pinterest API v5 connection healthy (sandbox mode).",
                checked_at=now,
                details={
                    "access_tier": self.access_tier,
                    "continuous_refresh": self.continuous_refresh,
                },
            )
        try:
            acct = await self.client.get_user_account(access_token=access_token)
            return ConnectionHealthResult(
                healthy=True,
                status="CONNECTED",
                token_valid=True,
                sanitized_message="Verified Pinterest API v5 user_account credentials.",
                checked_at=now,
                details={
                    "username": acct.get("username"),
                    "account_type": acct.get("account_type"),
                },
            )
        except PinterestApiError as exc:
            return ConnectionHealthResult(
                healthy=False,
                status="REVOKED" if exc.status_code == 401 else "ERROR",
                token_valid=exc.status_code != 401,
                sanitized_message=exc.message[:300],
                checked_at=now,
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        spec = PROVIDER_SEEDS_BY_KEY.get("pinterest")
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
        return WebhookVerificationResult(
            is_valid=False,
            event_id="",
            event_type="unsupported",
            sanitized_reason=(
                "Pinterest API v5 organic Pin/Board webhooks are unsupported (Lead Ads webhooks only). "
                "SocionAI synchronizes Pinterest boards, pins, and metrics via 600s scheduled polling."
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
        if self.sandbox_mode:
            if resource_type == "boards":
                res = await self.list_boards(
                    access_token=access_token, bookmark=cursor, page_size=25
                )
                items = res.get("items") or []
                return SyncPageResult(
                    items_processed=len(items),
                    next_cursor=res.get("bookmark"),
                    has_more=bool(res.get("bookmark")),
                    rate_limit_remaining=990,
                    rate_limit_limit=1000,
                    metadata={"items": items, "resource_type": "boards"},
                )
            res = await self.list_pins(access_token=access_token, bookmark=cursor, page_size=25)
            items = res.get("items") or []
            return SyncPageResult(
                items_processed=len(items),
                next_cursor=res.get("bookmark"),
                has_more=bool(res.get("bookmark")),
                rate_limit_remaining=985,
                rate_limit_limit=1000,
                metadata={"items": items, "resource_type": "pins"},
            )

        if resource_type == "boards":
            res = await self.list_boards(access_token=access_token, bookmark=cursor, page_size=25)
        else:
            res = await self.list_pins(access_token=access_token, bookmark=cursor, page_size=25)
        rl: PinterestRateLimitHeaders | None = res.get("_rate_limit")
        items = res.get("items") or []
        return SyncPageResult(
            items_processed=len(items),
            next_cursor=res.get("bookmark"),
            has_more=bool(res.get("bookmark")),
            rate_limit_remaining=rl.remaining if rl else None,
            rate_limit_limit=rl.limit if rl else None,
            metadata={"items": items, "resource_type": resource_type},
        )

    # ── Boards API Operations ─────────────────────────────────────────────────

    async def list_boards(
        self,
        *,
        access_token: str,
        bookmark: str | None = None,
        page_size: int = 25,
        privacy: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            suffix = _suffix(access_token)[:6]
            all_boards = [
                {
                    "id": f"pin_brd_{suffix}_1",
                    "name": "Brand Lookbook & Design Systems",
                    "description": "Official SocionAI seasonal campaign inspiration.",
                    "privacy": "PUBLIC",
                    "pin_count": 14,
                    "follower_count": 420,
                    "owner": {"username": f"socionai_studio_{suffix[:4]}"},
                    "media": {"image_cover_url": f"https://i.pinimg.com/400x300/{suffix}_1.jpg"},
                },
                {
                    "id": f"pin_brd_{suffix}_2",
                    "name": "Product Launch Highlights",
                    "description": "High-converting product showcase pins.",
                    "privacy": "PROTECTED",
                    "pin_count": 8,
                    "follower_count": 180,
                    "owner": {"username": f"socionai_studio_{suffix[:4]}"},
                    "media": {"image_cover_url": f"https://i.pinimg.com/400x300/{suffix}_2.jpg"},
                },
            ]
            if privacy:
                all_boards = [b for b in all_boards if b["privacy"] == privacy]
            return {"items": all_boards, "bookmark": None}
        return await self.client.list_boards(
            access_token=access_token,
            bookmark=bookmark,
            page_size=page_size,
            privacy=privacy,
        )

    async def get_board(self, *, access_token: str, board_id: str) -> dict[str, Any]:
        if self.sandbox_mode:
            return {
                "id": board_id,
                "name": f"Pinterest Board {board_id[-6:]}",
                "description": "Synchronized SocionAI Pinterest board.",
                "privacy": "PUBLIC",
                "pin_count": 10,
                "follower_count": 210,
            }
        return await self.client.get_board(access_token=access_token, board_id=board_id)

    async def create_board(
        self,
        *,
        access_token: str,
        name: str,
        description: str | None = None,
        privacy: str = "PUBLIC",
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            bid = f"pin_brd_{uuid.uuid4().hex[:10]}"
            return {
                "id": bid,
                "name": name,
                "description": description or "",
                "privacy": privacy,
                "pin_count": 0,
                "follower_count": 0,
            }
        return await self.client.create_board(
            access_token=access_token,
            name=name,
            description=description,
            privacy=privacy,
        )

    async def update_board(
        self,
        *,
        access_token: str,
        board_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {
                "id": board_id,
                "name": payload.get("name", f"Board {board_id[-6:]}"),
                "description": payload.get("description", ""),
                "privacy": payload.get("privacy", "PUBLIC"),
            }
        return await self.client.update_board(
            access_token=access_token, board_id=board_id, payload=payload
        )

    async def list_board_pins(
        self,
        *,
        access_token: str,
        board_id: str,
        bookmark: str | None = None,
        page_size: int = 25,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            suffix = _suffix(board_id)[:6]
            return {
                "items": [
                    {
                        "id": f"pin_item_{suffix}_1",
                        "board_id": board_id,
                        "title": "Spring Visual Guide",
                        "description": "Curated creative blueprint.",
                        "link": "https://socionaigrowth.example.com/guide",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                ],
                "bookmark": None,
            }
        return await self.client.list_board_pins(
            access_token=access_token,
            board_id=board_id,
            bookmark=bookmark,
            page_size=page_size,
        )

    # ── 3-Step /v5/media Video Upload & Polling ───────────────────────────────

    async def register_and_upload_video(
        self,
        *,
        access_token: str,
        file_bytes: bytes,
        filename: str,
        mime_type: str,
    ) -> dict[str, Any]:
        """
        Executes Pinterest API v5 3-step media upload:
        1. POST /v5/media -> media_id, upload_url, upload_parameters
        2. Unauthenticated HTTPS multipart POST to AWS S3 upload_url
        3. Return registration status (and poll status asynchronously)
        """
        if self.sandbox_mode:
            media_id = f"pin_media_{uuid.uuid4().hex[:12]}"
            return {
                "media_id": media_id,
                "media_type": "video",
                "status": "succeeded",
                "sandbox": True,
            }

        reg = await self.client.register_media_upload(access_token=access_token, media_type="video")
        media_id = str(reg.get("media_id") or "")
        upload_url = str(reg.get("upload_url") or "")
        upload_params = dict(reg.get("upload_parameters") or {})
        await self.client.upload_media_to_s3_presigned(
            upload_url=upload_url,
            upload_parameters=upload_params,
            file_bytes=file_bytes,
            filename=filename,
            mime_type=mime_type,
        )
        status_res = await self.client.get_media_upload_status(
            access_token=access_token, media_id=media_id
        )
        return {
            "media_id": media_id,
            "media_type": "video",
            "status": str(status_res.get("status") or "processing"),
        }

    async def poll_media_status(
        self,
        *,
        access_token: str,
        media_id: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"media_id": media_id, "media_type": "video", "status": "succeeded"}
        return await self.client.get_media_upload_status(
            access_token=access_token, media_id=media_id
        )

    # ── Pins CRUD ─────────────────────────────────────────────────────────────

    async def list_pins(
        self,
        *,
        access_token: str,
        bookmark: str | None = None,
        page_size: int = 25,
        pin_filter: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            suffix = _suffix(access_token)[:6]
            return {
                "items": [
                    {
                        "id": f"pin_remote_{suffix}_1",
                        "board_id": f"pin_brd_{suffix}_1",
                        "title": "Q4 Brand Campaign Hero",
                        "description": "High-impact vertical creative asset synced via API v5.",
                        "link": "https://socionaigrowth.example.com/campaign",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "pin_metrics": {
                            "lifetime_metrics": {
                                "impression": 4200,
                                "save": 185,
                                "pin_click": 310,
                                "outbound_click": 92,
                                "total_comments": 12,
                            }
                        },
                    }
                ],
                "bookmark": None,
            }
        return await self.client.list_pins(
            access_token=access_token,
            bookmark=bookmark,
            page_size=page_size,
            pin_filter=pin_filter,
            pin_metrics=True,
        )

    async def get_pin(self, *, access_token: str, pin_id: str) -> dict[str, Any]:
        if self.sandbox_mode:
            return {
                "id": pin_id,
                "title": f"Synced Pin {pin_id[-6:]}",
                "description": "Pinterest API v5 synced Pin.",
                "pin_metrics": {
                    "lifetime_metrics": {
                        "impression": 4200,
                        "save": 185,
                        "pin_click": 310,
                        "outbound_click": 92,
                        "total_comments": 12,
                    }
                },
            }
        return await self.client.get_pin(access_token=access_token, pin_id=pin_id, pin_metrics=True)

    async def create_pin(
        self,
        *,
        access_token: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            if self.sandbox_scenario == "rate_limited":
                raise PinterestApiError(
                    status_code=429,
                    message="Pinterest write rate limit exceeded (sandbox simulation).",
                    code="429",
                    retryable=True,
                    retry_after_seconds=60,
                    rate_limit_remaining=0,
                    rate_limit_limit=100,
                )
            pid = f"pin_remote_{uuid.uuid4().hex[:10]}"
            return {
                "id": pid,
                "board_id": payload.get("board_id"),
                "title": payload.get("title"),
                "description": payload.get("description"),
                "link": payload.get("link"),
                "alt_text": payload.get("alt_text"),
                "created_at": datetime.now(timezone.utc).isoformat(),
                "pin_url": f"https://www.pinterest.com/pin/{pid}/",
                "is_trial_restricted": self.access_tier != "STANDARD",
                "sandbox": True,
            }
        res = await self.client.create_pin(access_token=access_token, payload=payload)
        pid = str(res.get("id") or "")
        if pid and "pin_url" not in res:
            res["pin_url"] = f"https://www.pinterest.com/pin/{pid}/"
        return res

    async def update_pin(
        self,
        *,
        access_token: str,
        pin_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {
                "id": pin_id,
                **payload,
                "pin_url": f"https://www.pinterest.com/pin/{pin_id}/",
                "sandbox": True,
            }
        return await self.client.update_pin(
            access_token=access_token, pin_id=pin_id, payload=payload
        )

    async def delete_pin(self, *, access_token: str, pin_id: str) -> bool:
        if self.sandbox_mode:
            return True
        return await self.client.delete_pin(access_token=access_token, pin_id=pin_id)

    # ── Business Account & Pin Analytics ──────────────────────────────────────

    def _sandbox_analytics_payload(
        self,
        *,
        start_date: date,
        end_date: date,
        pin_id: str | None = None,
    ) -> dict[str, Any]:
        days = max(1, (end_date - start_date).days + 1)
        daily_metrics: list[dict[str, Any]] = []
        totals = {
            "IMPRESSION": 0,
            "PIN_CLICK": 0,
            "OUTBOUND_CLICK": 0,
            "SAVE": 0,
            "ENGAGEMENT": 0,
            "VIDEO_MRC_VIEW": 0,
            "VIDEO_AVG_WATCH_TIME": 12.4,
            "VIDEO_V50_WATCH_TIME": 0,
            "QUARTILE_95_PERCENT_VIEW": 0,
        }
        seed_base = int(_suffix(pin_id or "account")[:4], 16) % 50 + 10
        for offset in range(days):
            day = start_date + timedelta(days=offset)
            impr = 180 + seed_base * 3 + (offset * 17)
            clicks = max(5, impr // 12)
            outbound = max(2, clicks // 3)
            saves = max(3, impr // 20)
            engagement = clicks + saves
            video_views = impr // 4 if pin_id else impr // 3
            v50 = video_views // 2
            q95 = video_views // 4
            totals["IMPRESSION"] += impr
            totals["PIN_CLICK"] += clicks
            totals["OUTBOUND_CLICK"] += outbound
            totals["SAVE"] += saves
            totals["ENGAGEMENT"] += engagement
            totals["VIDEO_MRC_VIEW"] += video_views
            totals["VIDEO_V50_WATCH_TIME"] += v50
            totals["QUARTILE_95_PERCENT_VIEW"] += q95
            daily_metrics.append(
                {
                    "date": day.isoformat(),
                    "data_status": "READY",
                    "metrics": {
                        "IMPRESSION": impr,
                        "PIN_CLICK": clicks,
                        "OUTBOUND_CLICK": outbound,
                        "SAVE": saves,
                        "ENGAGEMENT": engagement,
                        "ENGAGEMENT_RATE": round(engagement / max(1, impr), 4),
                        "SAVE_RATE": round(saves / max(1, impr), 4),
                        "PIN_CLICK_RATE": round(clicks / max(1, impr), 4),
                        "OUTBOUND_CLICK_RATE": round(outbound / max(1, impr), 4),
                        "VIDEO_MRC_VIEW": video_views,
                        "VIDEO_AVG_WATCH_TIME": 12.4,
                        "VIDEO_V50_WATCH_TIME": v50,
                        "QUARTILE_95_PERCENT_VIEW": q95,
                    },
                }
            )

        summary = {
            **totals,
            "ENGAGEMENT_RATE": round(totals["ENGAGEMENT"] / max(1, totals["IMPRESSION"]), 4),
            "SAVE_RATE": round(totals["SAVE"] / max(1, totals["IMPRESSION"]), 4),
            "PIN_CLICK_RATE": round(totals["PIN_CLICK"] / max(1, totals["IMPRESSION"]), 4),
            "OUTBOUND_CLICK_RATE": round(
                totals["OUTBOUND_CLICK"] / max(1, totals["IMPRESSION"]), 4
            ),
        }
        return {"all": {"daily_metrics": daily_metrics, "summary_metrics": summary}}

    async def get_user_account_analytics(
        self,
        *,
        access_token: str,
        start_date: date,
        end_date: date,
        metric_types: list[str],
        app_types: str = "ALL",
        ad_account_id: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return self._sandbox_analytics_payload(start_date=start_date, end_date=end_date)
        return await self.client.get_user_account_analytics(
            access_token=access_token,
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            metric_types=metric_types,
            app_types=app_types,
            ad_account_id=ad_account_id,
        )

    async def get_pin_analytics(
        self,
        *,
        access_token: str,
        pin_id: str,
        start_date: date,
        end_date: date,
        metric_types: list[str],
        app_types: str = "ALL",
        ad_account_id: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return self._sandbox_analytics_payload(
                start_date=start_date, end_date=end_date, pin_id=pin_id
            )
        return await self.client.get_pin_analytics(
            access_token=access_token,
            pin_id=pin_id,
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            metric_types=metric_types,
            app_types=app_types,
            ad_account_id=ad_account_id,
        )
