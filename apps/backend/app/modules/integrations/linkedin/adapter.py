"""
LinkedIn Professional & Organization Channel Adapter implementing IntegrationProviderAdapterPort.
Supports OpenID Connect member discovery, Community Management /rest/organizationAcls discovery,
conditional partner refresh tokens, /rest/posts multi-format publishing & 3-step media uploaders,
comments moderation, analytics sync, and HMAC challenge/X-LI-Signature webhook verification.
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
from app.modules.integrations.linkedin.client import (
    LinkedInHttpClient,
    LinkedInProviderException,
    verify_linkedin_webhook_signature,
)
from app.modules.integrations.linkedin.validators import (
    ELIGIBLE_ORG_PUBLISH_ROLES,
    build_rest_posts_payload,
    validate_member_analytics_eligibility,
    validate_organization_publish_eligibility,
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


class LinkedInAdapter(IntegrationProviderAdapterPort):
    """Unified adapter for LinkedIn Member Identities & Company Organization Pages."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: LinkedInHttpClient | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.LINKEDIN_SANDBOX_SCENARIO or "healthy"
        self.client = http_client or LinkedInHttpClient(
            api_version=settings.LINKEDIN_API_VERSION,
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
        extra.pop("auth_profile", None)
        params: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id or "mock_linkedin_client_id",
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": " ".join(scopes),
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if nonce:
            params["nonce"] = nonce
        for k, v in extra.items():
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
            raise LinkedInProviderException(
                "LinkedIn rejected authorization code: invalid_grant",
                code="LINKEDIN_INVALID_GRANT",
                status_code=400,
            )

        seed = PROVIDER_SEEDS_BY_KEY.get("linkedin")
        granted = list(scopes or (seed.required_scopes if seed else ["w_organization_social"]))
        has_partner_refresh = any(
            s in granted
            for s in ("rw_organization_admin", "r_organization_social", "w_organization_social")
        )

        if self.sandbox_mode:
            sfx = _suffix(f"linkedin:{code}")
            # LinkedIn issues 60-day access tokens (5,184,000s) and 365-day refresh tokens (31,536,000s)
            # only for approved Community Management / MDP partners.
            refresh_tok = (
                f"mock_li_refresh_{sfx}"
                if (has_partner_refresh and self.sandbox_scenario != "self_serve_only")
                else None
            )
            return OAuthTokenBundle(
                access_token=f"mock_li_access_{sfx}",
                refresh_token=refresh_tok,
                id_token=f"mock_li_id_token_{sfx}" if "openid" in granted else None,
                token_type="Bearer",
                expires_in_seconds=5184000,
                refresh_expires_in_seconds=31536000 if refresh_tok else None,
                granted_scopes=granted,
                provider_user_id=f"urn:li:person:{sfx}",
                raw_metadata={
                    "sandbox_mock": True,
                    "partner_refresh_granted": refresh_tok is not None,
                    "api_version": self.client.api_version,
                },
            )

        token_data = await self.client.exchange_code(
            code=code,
            redirect_uri=redirect_uri,
            client_id=client_id,
            client_secret=client_secret,
        )
        access_token = str(token_data["access_token"])
        expires_in = int(token_data.get("expires_in") or 5184000)
        refresh_token = token_data.get("refresh_token")
        refresh_expires_in = token_data.get("refresh_token_expires_in")
        returned_scopes = (
            str(token_data.get("scope") or "").split() if token_data.get("scope") else granted
        )

        provider_user_id: str | None = None
        if "openid" in returned_scopes or "profile" in returned_scopes:
            try:
                userinfo = await self.client.get_userinfo(access_token)
                if userinfo.get("sub"):
                    provider_user_id = f"urn:li:person:{userinfo['sub']}"
            except Exception:
                provider_user_id = None

        return OAuthTokenBundle(
            access_token=access_token,
            refresh_token=str(refresh_token) if refresh_token else None,
            id_token=token_data.get("id_token"),
            token_type=str(token_data.get("token_type") or "Bearer"),
            expires_in_seconds=expires_in,
            refresh_expires_in_seconds=(
                int(refresh_expires_in) if refresh_expires_in is not None else None
            ),
            granted_scopes=returned_scopes,
            provider_user_id=provider_user_id,
            raw_metadata={"api_version": self.client.api_version},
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
        if not refresh_token or refresh_token.startswith("trigger_refresh_error"):
            raise LinkedInProviderException(
                "LinkedIn refresh token unavailable, expired, or revoked. Member reauthorization required.",
                code="LINKEDIN_TOKEN_EXPIRED",
                status_code=401,
            )

        seed = PROVIDER_SEEDS_BY_KEY.get("linkedin")
        if self.sandbox_mode:
            sfx = _suffix(refresh_token)
            return OAuthTokenBundle(
                access_token=f"mock_li_refreshed_{sfx}",
                refresh_token=refresh_token,
                token_type="Bearer",
                expires_in_seconds=5184000,
                refresh_expires_in_seconds=31536000,
                granted_scopes=list(seed.required_scopes if seed else []),
                raw_metadata={"sandbox_mock": True, "refreshed": True},
            )

        data = await self.client.refresh_token(
            refresh_token=refresh_token,
            client_id=client_id,
            client_secret=client_secret,
        )
        returned_scopes = (
            str(data.get("scope") or "").split()
            if data.get("scope")
            else list(seed.required_scopes if seed else [])
        )
        return OAuthTokenBundle(
            access_token=str(data["access_token"]),
            refresh_token=str(data.get("refresh_token") or refresh_token),
            token_type=str(data.get("token_type") or "Bearer"),
            expires_in_seconds=int(data.get("expires_in") or 5184000),
            refresh_expires_in_seconds=(
                int(data["refresh_token_expires_in"])
                if data.get("refresh_token_expires_in") is not None
                else 31536000
            ),
            granted_scopes=returned_scopes,
            raw_metadata={"refreshed": True, "api_version": self.client.api_version},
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
            token=token,
            client_id=client_id,
            client_secret=client_secret,
        )
        return True

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        sfx = _suffix(access_token)
        if self.sandbox_mode:
            person_urn = f"urn:li:person:{sfx}"
            return DiscoveredExternalAccount(
                provider_account_id=person_urn,
                account_name="Priya Sharma (SocionAI CMO)",
                display_name="Priya Sharma · SocionAI Growth Leadership",
                account_type="LINKEDIN_MEMBER",
                provider_user_id=person_urn,
                profile_image_url="https://cdn.example.com/socionai-li-member.png",
                granted_scopes=list(scopes),
                available_capabilities=["profile.openid_read", "posts.create"],
                provider_metadata={
                    "sandbox_mock": True,
                    "sub": sfx,
                    "email": "growth@socionai.example.com",
                },
            )

        userinfo = await self.client.get_userinfo(access_token)
        sub = str(userinfo.get("sub") or sfx)
        person_urn = f"urn:li:person:{sub}"
        name = str(userinfo.get("name") or sub)
        return DiscoveredExternalAccount(
            provider_account_id=person_urn,
            account_name=name,
            display_name=name,
            account_type="LINKEDIN_MEMBER",
            provider_user_id=person_urn,
            profile_image_url=userinfo.get("picture"),
            granted_scopes=list(scopes),
            available_capabilities=["profile.openid_read"],
            provider_metadata=userinfo,
        )

    async def discover_linkedin_assets(
        self,
        *,
        access_token: str,
        scopes: list[str],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Discovers authenticated OIDC Member identity and Administered Company Pages."""
        scope_set = set(scopes or [])
        members_out: list[dict[str, Any]] = []
        orgs_out: list[dict[str, Any]] = []
        sfx = _suffix(access_token)

        if self.sandbox_mode:
            sub = sfx
            members_out.append(
                {
                    "person_urn": f"urn:li:person:{sub}",
                    "member_sub": sub,
                    "full_name": "Priya Sharma",
                    "headline": "VP of Marketing & Digital Growth @ SocionAI Solutions",
                    "vanity_name": "priya-sharma-socionai",
                    "email": "priya.sharma@socionai.example.com",
                    "profile_image_url": "https://cdn.example.com/socionai-li-member.png",
                    "granted_scopes": list(scopes),
                    "can_publish_member_posts": "w_member_social" in scope_set
                    or "w_organization_social" in scope_set,
                    "can_read_member_analytics": "r_member_postAnalytics" in scope_set,
                }
            )
            if self.sandbox_scenario != "self_serve_only" and (
                {"rw_organization_admin", "r_organization_social", "w_organization_social"}
                & scope_set
                or not scope_set
            ):
                roles_1 = (
                    ["ANALYST"]
                    if self.sandbox_scenario == "missing_org_admin_role"
                    else ["ADMINISTRATOR", "CONTENT_ADMIN"]
                )
                orgs_out.append(
                    {
                        "organization_urn": f"urn:li:organization:{sfx}01",
                        "linkedin_org_id": f"{sfx}01",
                        "localized_name": "SocionAI Solutions Enterprise",
                        "vanity_name": "socionai-solutions",
                        "website_url": "https://www.socionai.example.com",
                        "logo_url": "https://cdn.example.com/socionai-li-org.png",
                        "acl_roles": roles_1,
                        "acl_state": "APPROVED",
                        "can_publish_org_posts": bool(
                            set(roles_1).intersection(ELIGIBLE_ORG_PUBLISH_ROLES)
                        ),
                        "can_moderate_org_comments": bool(
                            set(roles_1).intersection({"ADMINISTRATOR", "CONTENT_ADMIN"})
                        ),
                        "can_read_org_analytics": True,
                        "followers_count": 32840,
                        "api_tier": "STANDARD",
                    }
                )
                if self.sandbox_scenario != "missing_org_admin_role":
                    orgs_out.append(
                        {
                            "organization_urn": f"urn:li:organization:{sfx}02",
                            "linkedin_org_id": f"{sfx}02",
                            "localized_name": "SocionAI Cloud & AI Lab",
                            "vanity_name": "socionai-cloud-ai",
                            "website_url": "https://ai.socionai.example.com",
                            "logo_url": "https://cdn.example.com/socionai-ai-org.png",
                            "acl_roles": ["ADMINISTRATOR"],
                            "acl_state": "APPROVED",
                            "can_publish_org_posts": True,
                            "can_moderate_org_comments": True,
                            "can_read_org_analytics": True,
                            "followers_count": 11490,
                            "api_tier": "DEVELOPMENT",
                        }
                    )
            return members_out, orgs_out

        # Live Discovery
        if {"openid", "profile", "email", "w_member_social"} & scope_set:
            try:
                userinfo = await self.client.get_userinfo(access_token)
                sub = str(userinfo.get("sub") or sfx)
                members_out.append(
                    {
                        "person_urn": f"urn:li:person:{sub}",
                        "member_sub": sub,
                        "full_name": str(userinfo.get("name") or sub),
                        "headline": userinfo.get("headline"),
                        "vanity_name": userinfo.get("vanityName"),
                        "email": userinfo.get("email"),
                        "profile_image_url": userinfo.get("picture"),
                        "granted_scopes": list(scopes),
                        "can_publish_member_posts": "w_member_social" in scope_set,
                        "can_read_member_analytics": "r_member_postAnalytics" in scope_set,
                    }
                )
            except LinkedInProviderException:
                pass

        if {"rw_organization_admin", "r_organization_social", "w_organization_social"} & scope_set:
            acls_resp = await self.client.get_organization_acls(access_token)
            elements = (
                acls_resp.get("elements") if isinstance(acls_resp.get("elements"), list) else []
            )
            grouped: dict[str, list[str]] = {}
            for el in elements:
                org_urn = str(el.get("organization") or "")
                role = str(el.get("role") or "")
                state_val = str(el.get("state") or "APPROVED").upper()
                if org_urn and state_val == "APPROVED":
                    grouped.setdefault(org_urn, []).append(role)

            for org_urn, roles in grouped.items():
                org_id = org_urn.rsplit(":", 1)[-1]
                org_detail = await self.client.get_organization(access_token, org_id)
                follower_data = await self.client.get_organization_follower_size(
                    access_token, org_urn
                )
                role_set = {r.upper() for r in roles}
                can_pub = bool(role_set.intersection(ELIGIBLE_ORG_PUBLISH_ROLES))
                orgs_out.append(
                    {
                        "organization_urn": org_urn,
                        "linkedin_org_id": org_id,
                        "localized_name": str(
                            org_detail.get("localizedName") or org_detail.get("name") or org_id
                        ),
                        "vanity_name": org_detail.get("vanityName"),
                        "website_url": org_detail.get("localizedWebsite"),
                        "logo_url": None,
                        "acl_roles": sorted(role_set),
                        "acl_state": "APPROVED",
                        "can_publish_org_posts": can_pub,
                        "can_moderate_org_comments": bool(
                            role_set.intersection({"ADMINISTRATOR", "CONTENT_ADMIN"})
                        ),
                        "can_read_org_analytics": True,
                        "followers_count": follower_data.get("firstDegreeSize"),
                        "api_tier": "STANDARD",
                    }
                )
        return members_out, orgs_out

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        members, orgs = await self.discover_linkedin_assets(
            access_token=access_token, scopes=scopes
        )
        discovered: list[DiscoveredExternalAccount] = []
        for m in members:
            caps = ["profile.openid_read"]
            if m.get("can_publish_member_posts"):
                caps.append("posts.create")
            if m.get("can_read_member_analytics"):
                caps.append("analytics.member_posts")
            discovered.append(
                DiscoveredExternalAccount(
                    provider_account_id=m["person_urn"],
                    account_name=m["full_name"],
                    display_name=m["full_name"],
                    account_type="LINKEDIN_MEMBER",
                    provider_user_id=m["person_urn"],
                    profile_image_url=m.get("profile_image_url"),
                    granted_scopes=list(scopes),
                    available_capabilities=caps,
                    provider_metadata=m,
                )
            )
        for o in orgs:
            caps = ["locations.read"]
            if o.get("can_publish_org_posts"):
                caps.append("posts.create")
            if o.get("can_moderate_org_comments"):
                caps.extend(["engagement.comments.read", "engagement.comments.moderate"])
            if o.get("can_read_org_analytics"):
                caps.append("analytics.read")
            discovered.append(
                DiscoveredExternalAccount(
                    provider_account_id=o["organization_urn"],
                    account_name=o["localized_name"],
                    display_name=o["localized_name"],
                    account_type="LINKEDIN_ORGANIZATION",
                    profile_image_url=o.get("logo_url"),
                    granted_scopes=list(scopes),
                    available_capabilities=caps,
                    provider_metadata=o,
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
                sanitized_message="LinkedIn 60-day access token expired; reauthorization required.",
                checked_at=now,
            )
        if self.sandbox_mode:
            if self.sandbox_scenario == "token_expired":
                return ConnectionHealthResult(
                    healthy=False,
                    status="REAUTHORIZATION_REQUIRED",
                    token_valid=False,
                    sanitized_message="Sandbox simulated expired LinkedIn OAuth token.",
                    checked_at=now,
                )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="LinkedIn sandbox connection verified.",
                checked_at=now,
            )
        userinfo = await self.client.get_userinfo(access_token)
        return ConnectionHealthResult(
            healthy=True,
            status="HEALTHY",
            token_valid=True,
            sanitized_message=f"LinkedIn member sub={userinfo.get('sub')} verified.",
            checked_at=now,
        )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        seed = PROVIDER_SEEDS_BY_KEY.get("linkedin")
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
        sig = lower.get("x-li-signature")
        if not sig:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Missing X-LI-Signature webhook signature header.",
            )
        if not verify_linkedin_webhook_signature(payload_bytes, sig, signing_secret):
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Invalid LinkedIn X-LI-Signature HMAC-SHA256 digest.",
            )
        try:
            payload = json.loads(payload_bytes.decode("utf-8"))
        except Exception:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Malformed JSON payload in LinkedIn webhook.",
            )

        notifications = (
            payload.get("notifications") if isinstance(payload.get("notifications"), list) else []
        )
        first_item = (
            notifications[0] if notifications and isinstance(notifications[0], dict) else {}
        )
        route_key = (
            first_item.get("organizationalEntity")
            or payload.get("organizationUrn")
            or lower.get("x-webhook-subscription-id")
        )
        event_id = str(
            payload.get("eventId")
            or first_item.get("notificationId")
            or hashlib.sha256(payload_bytes).hexdigest()[:32]
        )
        event_type = str(
            first_item.get("action")
            or payload.get("type")
            or "ORGANIZATION_SOCIAL_ACTION_NOTIFICATION"
        )
        raw_ts = payload.get("lastModifiedAt") or first_item.get("lastModifiedAt")
        event_ts: datetime | None = None
        if isinstance(raw_ts, (int, float)):
            sec = float(raw_ts) / 1000.0 if float(raw_ts) > 1e11 else float(raw_ts)
            event_ts = datetime.fromtimestamp(sec, tz=timezone.utc)

        return WebhookVerificationResult(
            is_valid=True,
            event_id=event_id,
            event_type=event_type,
            route_key=str(route_key) if route_key else None,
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
            if self.sandbox_scenario == "rate_limited":
                raise LinkedInProviderException(
                    "LinkedIn 24h midnight-UTC quota exceeded (HTTP 429).",
                    code="LINKEDIN_RATE_LIMIT_EXCEEDED",
                    status_code=429,
                    retry_after_seconds=900,
                )
            return SyncPageResult(
                items_processed=2 if cursor is None else 1,
                next_cursor=None if cursor == "li_page_2" else "li_page_2",
                has_more=cursor != "li_page_2",
                rate_limit_remaining=840,
                rate_limit_limit=1000,
                reset_at=datetime.now(timezone.utc) + timedelta(hours=4),
                metadata={"resource_type": resource_type, "api_version": self.client.api_version},
            )
        acls = await self.client.get_organization_acls(access_token)
        elements = acls.get("elements") if isinstance(acls.get("elements"), list) else []
        return SyncPageResult(
            items_processed=len(elements),
            next_cursor=None,
            has_more=False,
            metadata={"resource_type": resource_type, "orgs_count": len(elements)},
        )

    # ── LinkedIn Publishing, Media, Comments & Analytics Operations ───────────

    async def upload_media_assets(
        self,
        *,
        access_token: str,
        owner_urn: str,
        content_format: str,
        media_items: list[dict[str, Any]],
    ) -> list[str]:
        """Executes LinkedIn initializeUpload -> PUT -> finalizeUpload (for Video) per asset."""
        if not media_items:
            return []
        if self.sandbox_mode:
            urns: list[str] = []
            for idx, item in enumerate(media_items):
                kind = str(item.get("media_kind") or "IMAGE").upper()
                sfx = _suffix(f"{owner_urn}:{idx}:{item.get('url') or content_format}")
                prefix = {
                    "IMAGE": "urn:li:image",
                    "VIDEO": "urn:li:video",
                    "DOCUMENT": "urn:li:document",
                }.get(kind, "urn:li:image")
                urns.append(f"{prefix}:{sfx}")
            return urns

        urns_out: list[str] = []
        for item in media_items:
            kind = str(item.get("media_kind") or "IMAGE").upper()
            raw_bytes = item.get("binary_bytes")
            payload_bytes = (
                raw_bytes if isinstance(raw_bytes, (bytes, bytearray)) else b"socionai-binary-asset"
            )
            if kind == "IMAGE":
                init = await self.client.initialize_image_upload(access_token, owner_urn)
                val = init.get("value") or init
                upload_url = str(val["uploadUrl"])
                asset_urn = str(val["image"])
                await self.client.upload_binary(
                    upload_url,
                    bytes(payload_bytes),
                    content_type=str(item.get("mime_type") or "image/jpeg"),
                )
                urns_out.append(asset_urn)
            elif kind == "DOCUMENT":
                init = await self.client.initialize_document_upload(access_token, owner_urn)
                val = init.get("value") or init
                upload_url = str(val["uploadUrl"])
                asset_urn = str(val["document"])
                await self.client.upload_binary(
                    upload_url,
                    bytes(payload_bytes),
                    content_type=str(item.get("mime_type") or "application/pdf"),
                )
                urns_out.append(asset_urn)
            elif kind == "VIDEO":
                file_len = int(item.get("file_size_bytes") or len(payload_bytes))
                init = await self.client.initialize_video_upload(
                    access_token,
                    owner_urn=owner_urn,
                    file_size_bytes=file_len,
                )
                val = init.get("value") or init
                video_urn = str(val["video"])
                upload_token = str(val.get("uploadToken") or "")
                instructions = list(val.get("uploadInstructions") or [])
                part_ids: list[str] = []
                for idx_p, instr in enumerate(instructions):
                    await self.client.upload_binary(
                        str(instr["uploadUrl"]),
                        bytes(payload_bytes),
                        content_type="application/octet-stream",
                    )
                    part_ids.append(f"part-{idx_p}")
                await self.client.finalize_video_upload(
                    access_token,
                    video_urn=video_urn,
                    upload_token=upload_token,
                    uploaded_part_ids=part_ids,
                )
                urns_out.append(video_urn)
        return urns_out

    async def publish_post(
        self,
        *,
        access_token: str,
        target_type: str,
        author_urn: str,
        content_format: str,
        commentary: str,
        visibility: str,
        article_url: str | None = None,
        article_title: str | None = None,
        article_description: str | None = None,
        media_items: list[dict[str, Any]] | None = None,
        poll_options: dict[str, Any] | None = None,
        acl_roles: list[str] | None = None,
        acl_state: str = "APPROVED",
        can_publish_org: bool = True,
    ) -> dict[str, Any]:
        if target_type == "ORGANIZATION":
            validate_organization_publish_eligibility(
                acl_roles=acl_roles or [],
                acl_state=acl_state,
                can_publish_flag=can_publish_org,
            )

        if self.sandbox_mode:
            if self.sandbox_scenario == "rate_limited":
                raise LinkedInProviderException(
                    "LinkedIn 24h daily rate limit reached.",
                    code="LINKEDIN_RATE_LIMIT_EXCEEDED",
                    status_code=429,
                    retry_after_seconds=1800,
                )
            urns = await self.upload_media_assets(
                access_token=access_token,
                owner_urn=author_urn,
                content_format=content_format,
                media_items=list(media_items or []),
            )
            sfx = _suffix(f"{author_urn}:{content_format}:{commentary}")
            post_urn = f"urn:li:share:{sfx}99"
            return {
                "post_urn": post_urn,
                "permalink": f"https://www.linkedin.com/feed/update/{post_urn}/",
                "uploaded_asset_urns": urns,
                "api_version": self.client.api_version,
                "rest_payload": build_rest_posts_payload(
                    author_urn=author_urn,
                    commentary=commentary,
                    visibility=visibility,
                    content_format=content_format,
                    article_url=article_url,
                    article_title=article_title,
                    article_description=article_description,
                    uploaded_asset_urns=urns,
                    poll_options=poll_options,
                ),
            }

        urns = await self.upload_media_assets(
            access_token=access_token,
            owner_urn=author_urn,
            content_format=content_format,
            media_items=list(media_items or []),
        )
        rest_payload = build_rest_posts_payload(
            author_urn=author_urn,
            commentary=commentary,
            visibility=visibility,
            content_format=content_format,
            article_url=article_url,
            article_title=article_title,
            article_description=article_description,
            uploaded_asset_urns=urns,
            poll_options=poll_options,
        )
        post_urn, raw = await self.client.create_post(access_token, rest_payload)
        return {
            "post_urn": post_urn,
            "permalink": f"https://www.linkedin.com/feed/update/{post_urn}/" if post_urn else None,
            "uploaded_asset_urns": urns,
            "raw": raw,
        }

    async def delete_post(self, *, access_token: str, post_urn: str) -> bool:
        if self.sandbox_mode:
            return True
        await self.client.delete_post(access_token, post_urn)
        return True

    async def fetch_comments_and_reactions(
        self,
        *,
        access_token: str,
        target_post_urn: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(target_post_urn)
            return {
                "reactions_summary": {"LIKE": 18, "PRAISE": 6, "INTEREST": 4},
                "comments": [
                    {
                        "external_comment_urn": f"urn:li:comment:(share:{sfx},1001)",
                        "target_post_urn": target_post_urn,
                        "actor_urn": "urn:li:person:ext-lead-01",
                        "author_name": "Elena Rostova",
                        "message_text": "Impressive enterprise SaaS rollout metrics!",
                        "likes_count": 4,
                        "comment_created_at": datetime.now(timezone.utc) - timedelta(hours=2),
                    },
                    {
                        "external_comment_urn": f"urn:li:comment:(share:{sfx},1002)",
                        "target_post_urn": target_post_urn,
                        "actor_urn": "urn:li:person:ext-lead-02",
                        "author_name": "Marcus Vance",
                        "message_text": "Does SocionAI support multi-region approval workflows?",
                        "likes_count": 2,
                        "comment_created_at": datetime.now(timezone.utc) - timedelta(minutes=45),
                    },
                ],
            }

        comments_resp = await self.client.list_comments(access_token, target_post_urn)
        social_meta = await self.client.get_social_metadata(access_token, target_post_urn)
        parsed: list[dict[str, Any]] = []
        for item in comments_resp.get("elements") or []:
            parsed.append(
                {
                    "external_comment_urn": str(item.get("$URN") or item.get("commentUrn") or ""),
                    "target_post_urn": target_post_urn,
                    "parent_comment_urn": item.get("parentComment"),
                    "actor_urn": item.get("actor"),
                    "author_name": str(
                        item.get("actorName") or item.get("actor") or "LinkedIn Member"
                    ),
                    "message_text": str((item.get("message") or {}).get("text") or ""),
                    "likes_count": int(((item.get("likesSummary") or {}).get("totalLikes")) or 0),
                    "comment_created_at": datetime.now(timezone.utc),
                    "raw_payload": item,
                }
            )
        return {
            "reactions_summary": social_meta.get("reactionSummaries") or {},
            "comments": parsed,
        }

    async def reply_to_comment(
        self,
        *,
        access_token: str,
        target_urn: str,
        actor_urn: str,
        reply_text: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{target_urn}:{reply_text}")
            return {"commentUrn": f"urn:li:comment:(share:{sfx},reply99)"}
        return await self.client.create_comment(
            access_token,
            target_urn=target_urn,
            actor_urn=actor_urn,
            text=reply_text,
        )

    async def delete_comment(
        self,
        *,
        access_token: str,
        target_post_urn: str,
        comment_id: str,
        actor_urn: str,
    ) -> bool:
        if self.sandbox_mode:
            return True
        await self.client.delete_comment(
            access_token,
            target_urn=target_post_urn,
            comment_id=comment_id,
            actor_urn=actor_urn,
        )
        return True

    async def fetch_organization_analytics(
        self,
        *,
        access_token: str,
        organization_urn: str,
    ) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(days=30)
        if self.sandbox_mode:
            return [
                {
                    "metric_scope": "SHARE_STATS",
                    "period_type": "ROLLING_12M",
                    "period_start": period_start,
                    "period_end": now,
                    "impressions": 48200,
                    "unique_impressions": 31450,
                    "clicks": 2190,
                    "likes": 940,
                    "comments_count": 118,
                    "shares": 84,
                    "engagement_rate": 0.069,
                    "followers_total": 32840,
                    "followers_gained": 412,
                    "page_views": 3890,
                    "unique_visitors": 2610,
                    "demographics": {
                        "top_industry": "Information Technology",
                        "seniority_director_plus_pct": 42,
                    },
                },
                {
                    "metric_scope": "FOLLOWER_STATS",
                    "period_type": "LIFETIME",
                    "period_start": period_start,
                    "period_end": now,
                    "impressions": 0,
                    "unique_impressions": 0,
                    "clicks": 0,
                    "likes": 0,
                    "comments_count": 0,
                    "shares": 0,
                    "engagement_rate": 0.0,
                    "followers_total": 32840,
                    "followers_gained": 412,
                    "page_views": 0,
                    "unique_visitors": 0,
                    "demographics": {
                        "by_function": {"Engineering": 12400, "Marketing": 8900, "Executive": 4100},
                        "by_country": {"US": 19500, "IN": 7400, "UK": 3200},
                    },
                },
                {
                    "metric_scope": "PAGE_STATS",
                    "period_type": "DAY",
                    "period_start": period_start,
                    "period_end": now,
                    "impressions": 0,
                    "unique_impressions": 0,
                    "clicks": 0,
                    "likes": 0,
                    "comments_count": 0,
                    "shares": 0,
                    "engagement_rate": 0.0,
                    "followers_total": 32840,
                    "followers_gained": 18,
                    "page_views": 3890,
                    "unique_visitors": 2610,
                    "demographics": {"desktop_views": 2540, "mobile_views": 1350},
                },
            ]

        share_data = await self.client.get_share_statistics(access_token, organization_urn)
        follower_data = await self.client.get_follower_statistics(access_token, organization_urn)
        page_data = await self.client.get_page_statistics(access_token, organization_urn)

        s_el = (share_data.get("elements") or [{}])[0]
        total_share = s_el.get("totalShareStatistics") or {}
        f_el = (follower_data.get("elements") or [{}])[0]
        p_el = (page_data.get("elements") or [{}])[0]
        p_views = ((p_el.get("totalPageStatistics") or {}).get("views") or {}).get(
            "allPageViews"
        ) or {}

        return [
            {
                "metric_scope": "SHARE_STATS",
                "period_type": "ROLLING_12M",
                "period_start": period_start,
                "period_end": now,
                "impressions": int(total_share.get("impressionCount") or 0),
                "unique_impressions": int(total_share.get("uniqueImpressionsCount") or 0),
                "clicks": int(total_share.get("clickCount") or 0),
                "likes": int(total_share.get("likeCount") or 0),
                "comments_count": int(total_share.get("commentCount") or 0),
                "shares": int(total_share.get("shareCount") or 0),
                "engagement_rate": float(total_share.get("engagement") or 0.0),
                "followers_total": 0,
                "followers_gained": 0,
                "page_views": int(p_views.get("pageViews") or 0),
                "unique_visitors": int(p_views.get("uniquePageViews") or 0),
                "demographics": {},
                "raw_metrics": {"share": s_el, "follower": f_el, "page": p_el},
            }
        ]

    async def fetch_member_post_analytics(
        self,
        *,
        access_token: str,
        person_urn: str,
        granted_scopes: list[str],
    ) -> dict[str, Any]:
        validate_member_analytics_eligibility(granted_scopes)
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(days=30)
        if self.sandbox_mode:
            return {
                "metric_scope": "MEMBER_POST_STATS",
                "period_type": "DAY",
                "period_start": period_start,
                "period_end": now,
                "impressions": 6420,
                "unique_impressions": 4910,
                "clicks": 310,
                "likes": 215,
                "comments_count": 28,
                "shares": 19,
                "engagement_rate": 0.089,
                "demographics": {"target_urn": person_urn},
            }
        resp = await self.client.get_member_post_analytics(access_token)
        el = (resp.get("elements") or [{}])[0]
        return {
            "metric_scope": "MEMBER_POST_STATS",
            "period_type": "DAY",
            "period_start": period_start,
            "period_end": now,
            "impressions": int(el.get("count") or 0),
            "unique_impressions": 0,
            "clicks": 0,
            "likes": 0,
            "comments_count": 0,
            "shares": 0,
            "engagement_rate": 0.0,
            "demographics": el,
        }
