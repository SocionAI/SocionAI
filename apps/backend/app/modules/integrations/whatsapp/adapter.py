"""
Meta WhatsApp Business Platform (Cloud API v25.0) Adapter implementing IntegrationProviderAdapterPort.
Supports Embedded Signup, System User / OAuth tokens, WABA & phone discovery, webhook subscription,
two-step PIN registration, templates CRUD, Cloud API media upload, interactive & template messaging,
and July 2025+ pricing_analytics with deterministic offline sandbox simulation.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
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
from app.modules.integrations.whatsapp.client import (
    WhatsAppGraphClient,
    WhatsAppProviderException,
    verify_x_hub_signature_256,
)
from app.modules.integrations.whatsapp.validators import WHATSAPP_DEFAULT_SCOPES


def _suffix(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]


class WhatsAppBusinessAdapter(IntegrationProviderAdapterPort):
    """Cloud API v25.0 adapter keeping WhatsApp assets completely separate from Facebook/Instagram."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: WhatsAppGraphClient | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.WHATSAPP_SANDBOX_SCENARIO or "healthy"
        self.client = http_client or WhatsAppGraphClient(
            api_version=settings.WHATSAPP_GRAPH_API_VERSION,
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
        settings = get_settings()
        extra = dict(extra_params or {})
        params: dict[str, str] = {
            "client_id": client_id or settings.WHATSAPP_APP_ID or "mock_whatsapp_app_id",
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
            "scope": ",".join(scopes or WHATSAPP_DEFAULT_SCOPES),
        }
        config_id = str(
            extra.get("config_id") or settings.WHATSAPP_EMBEDDED_SIGNUP_CONFIG_ID or ""
        ).strip()
        if config_id:
            params["config_id"] = config_id
            params["override_default_response_type"] = "true"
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
        granted = list(scopes or WHATSAPP_DEFAULT_SCOPES)
        if self.sandbox_mode:
            if self.sandbox_scenario == "token_revoked":
                raise WhatsAppProviderException(
                    "Simulated OAuth token exchange failure.",
                    code="WHATSAPP_TOKEN_EXPIRED",
                    status_code=401,
                    wa_error_code=190,
                )
            sfx = _suffix(f"{provider_key}:{code}")
            return OAuthTokenBundle(
                access_token=f"mock_wa_token_{sfx}",
                refresh_token=None,
                token_type="Bearer",
                expires_in_seconds=5184000,
                granted_scopes=[
                    "whatsapp_business_management",
                    "whatsapp_business_messaging",
                    "business_management",
                ],
                raw_metadata={"sandbox_mock": True, "flow": "EMBEDDED_SIGNUP"},
            )

        payload = await self.client.exchange_code_for_token(
            token_url=token_url,
            code=code,
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
        )
        return OAuthTokenBundle(
            access_token=str(payload["access_token"]),
            refresh_token=None,
            token_type=str(payload.get("token_type") or "Bearer"),
            expires_in_seconds=int(payload.get("expires_in") or 5184000),
            granted_scopes=granted,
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
        # System User & long-lived WhatsApp tokens do not use standard refresh tokens
        return OAuthTokenBundle(
            access_token=refresh_token,
            refresh_token=None,
            token_type="Bearer",
            expires_in_seconds=5184000,
            granted_scopes=list(WHATSAPP_DEFAULT_SCOPES),
            raw_metadata={"non_expiring_system_user_or_oauth": True},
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
        res = await self.client.revoke_permissions(access_token=token)
        return bool(res.get("success", True))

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
        if discovered:
            return discovered[0]
        sfx = _suffix(access_token)
        return DiscoveredExternalAccount(
            provider_account_id=f"waba_{sfx}",
            provider_user_id=f"meta_biz_{sfx}",
            account_name="WhatsApp Business Portfolio",
            display_name="WhatsApp Business Portfolio",
            account_type="WHATSAPP_BUSINESS_ACCOUNT",
            granted_scopes=scopes,
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        assets = await self.discover_waba_assets(
            access_token=access_token,
            granted_scopes=scopes,
        )
        discovered: list[DiscoveredExternalAccount] = []
        caps = [c.capability_key for c in self.get_capabilities(provider_key) if c.is_supported]
        for waba in assets["wabas"]:
            for phone in waba.get("phone_numbers", []):
                discovered.append(
                    DiscoveredExternalAccount(
                        provider_account_id=str(phone["phone_number_id"]),
                        provider_user_id=str(waba["waba_id"]),
                        account_name=str(phone["display_phone_number"]),
                        display_name=f"{phone['verified_name']} ({phone['display_phone_number']})",
                        account_type="WHATSAPP_PHONE_NUMBER",
                        granted_scopes=scopes,
                        available_capabilities=caps,
                        provider_metadata={
                            "waba_id": waba["waba_id"],
                            "waba_name": waba["name"],
                            "messaging_limit_tier": waba["messaging_limit_tier"],
                            "quality_rating": phone["quality_rating"],
                            "platform_type": phone["platform_type"],
                        },
                    )
                )
        return discovered

    async def discover_waba_assets(
        self,
        *,
        access_token: str,
        granted_scopes: list[str],
        hint_waba_id: str | None = None,
        hint_phone_number_id: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            if self.sandbox_scenario == "no_waba":
                return {"wabas": []}
            if self.sandbox_scenario == "token_revoked":
                raise WhatsAppProviderException(
                    "WhatsApp access token revoked.",
                    code="WHATSAPP_TOKEN_EXPIRED",
                    status_code=401,
                    wa_error_code=190,
                )
            sfx = _suffix(hint_waba_id or access_token)
            waba_id = hint_waba_id or f"waba_{sfx}"
            phone_id = hint_phone_number_id or f"waba_phone_{sfx}"
            quality = "YELLOW" if self.sandbox_scenario == "low_quality" else "GREEN"
            return {
                "wabas": [
                    {
                        "waba_id": waba_id,
                        "name": "SocionAI Official WhatsApp Support",
                        "business_id_meta": f"meta_biz_{sfx}",
                        "currency": "USD",
                        "timezone_id": "America/New_York",
                        "account_review_status": "APPROVED",
                        "business_verification_status": "VERIFIED",
                        "messaging_limit_tier": "TIER_2K",
                        "daily_portfolio_limit": 2000,
                        "phone_numbers": [
                            {
                                "phone_number_id": phone_id,
                                "display_phone_number": "+15550199001",
                                "verified_name": "SocionAI Customer Support",
                                "name_status": "APPROVED",
                                "quality_rating": quality,
                                "code_verification_status": "VERIFIED",
                                "platform_type": "CLOUD_API",
                                "throughput_level": "STANDARD",
                                "throughput_mps": 80,
                                "business_profile": {
                                    "about": "SocionAI Enterprise Support & Orders",
                                    "vertical": "RETAIL",
                                    "email": "support@socionai.example.com",
                                    "websites": ["https://socionai.example.com"],
                                },
                            }
                        ],
                    }
                ]
            }

        waba_rows: list[dict[str, Any]] = []
        if hint_waba_id:
            waba_obj = await self.client.get_waba_details(
                waba_id=hint_waba_id, access_token=access_token
            )
            waba_rows = [waba_obj]
        else:
            businesses = await self.client.list_businesses(access_token=access_token)
            for biz in businesses:
                owned = await self.client.list_owned_wabas(
                    business_id=str(biz["id"]), access_token=access_token
                )
                for item in owned:
                    item.setdefault("business_id_meta", str(biz["id"]))
                    waba_rows.append(item)

        tier_limits = {
            "TIER_250": 250,
            "TIER_1K": 1000,
            "TIER_2K": 2000,
            "TIER_10K": 10000,
            "TIER_100K": 100000,
            "TIER_UNLIMITED": 1000000,
        }
        wabas_out: list[dict[str, Any]] = []
        for row in waba_rows:
            wid = str(row["id"])
            phones_raw = await self.client.list_waba_phone_numbers(
                waba_id=wid, access_token=access_token
            )
            tier = str(row.get("whatsapp_business_manager_messaging_limit") or "TIER_250")
            phones_out: list[dict[str, Any]] = []
            for p in phones_raw:
                pid = str(p["id"])
                tp = p.get("throughput") if isinstance(p.get("throughput"), dict) else {}
                tp_lvl = str(tp.get("level") or "STANDARD").upper()
                ptype = str(p.get("platform_type") or "CLOUD_API").upper()
                mps = 20 if ptype == "COEXISTENCE" else (1000 if tp_lvl == "HIGH" else 80)
                profile = await self.client.get_business_profile(
                    phone_number_id=pid, access_token=access_token
                )
                phones_out.append(
                    {
                        "phone_number_id": pid,
                        "display_phone_number": str(p.get("display_phone_number") or ""),
                        "verified_name": str(p.get("verified_name") or ""),
                        "name_status": str(p.get("name_status") or "APPROVED"),
                        "quality_rating": str(p.get("quality_rating") or "GREEN"),
                        "code_verification_status": str(
                            p.get("code_verification_status") or "VERIFIED"
                        ),
                        "platform_type": ptype,
                        "throughput_level": tp_lvl,
                        "throughput_mps": mps,
                        "business_profile": profile,
                    }
                )
            wabas_out.append(
                {
                    "waba_id": wid,
                    "name": str(row.get("name") or f"WABA {wid}"),
                    "business_id_meta": row.get("business_id_meta"),
                    "currency": str(row.get("currency") or "USD"),
                    "timezone_id": row.get("timezone_id"),
                    "account_review_status": str(row.get("account_review_status") or "APPROVED"),
                    "business_verification_status": str(
                        row.get("business_verification_status") or "VERIFIED"
                    ),
                    "messaging_limit_tier": tier,
                    "daily_portfolio_limit": tier_limits.get(tier, 250),
                    "phone_numbers": phones_out,
                }
            )
        return {"wabas": wabas_out}

    async def subscribe_waba_webhooks(self, *, waba_id: str, access_token: str) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"success": True, "waba_id": waba_id, "sandbox_mock": True}
        return await self.client.subscribe_app_to_waba(waba_id=waba_id, access_token=access_token)

    async def register_phone_number(
        self, *, phone_number_id: str, access_token: str, pin: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"success": True, "phone_number_id": phone_number_id, "sandbox_mock": True}
        return await self.client.register_phone_number(
            phone_number_id=phone_number_id, access_token=access_token, pin=pin
        )

    async def update_business_profile(
        self, *, phone_number_id: str, access_token: str, profile: dict[str, Any]
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"success": True, "profile": profile, "sandbox_mock": True}
        return await self.client.update_business_profile(
            phone_number_id=phone_number_id, access_token=access_token, profile=profile
        )

    async def list_templates(self, *, waba_id: str, access_token: str) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            sfx = _suffix(waba_id)
            return [
                {
                    "id": f"wa_tpl_util_{sfx}",
                    "name": "order_status_update",
                    "language": "en_US",
                    "category": "UTILITY",
                    "status": "APPROVED",
                    "quality_score": {"score": "GREEN"},
                    "components": [
                        {
                            "type": "BODY",
                            "text": "Hi {{1}}, your order {{2}} status is now {{3}}.",
                        }
                    ],
                },
                {
                    "id": f"wa_tpl_mkt_{sfx}",
                    "name": "seasonal_vip_offer",
                    "language": "en_US",
                    "category": "MARKETING",
                    "status": "APPROVED",
                    "quality_score": {"score": "GREEN"},
                    "components": [
                        {
                            "type": "BODY",
                            "text": "Hello {{1}}, unlock your exclusive seasonal offer code {{2}}.",
                        },
                        {
                            "type": "FOOTER",
                            "text": "Reply STOP to opt out.",
                        },
                    ],
                },
            ]
        return await self.client.list_message_templates(waba_id=waba_id, access_token=access_token)

    async def create_template(
        self, *, waba_id: str, access_token: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{waba_id}:{payload.get('name')}:{payload.get('language')}")
            return {
                "id": f"wa_tpl_{sfx}",
                "status": "APPROVED",
                "category": payload.get("category", "UTILITY"),
                "sandbox_mock": True,
            }
        return await self.client.create_message_template(
            waba_id=waba_id, access_token=access_token, payload=payload
        )

    async def delete_template(
        self,
        *,
        waba_id: str,
        access_token: str,
        name: str,
        hsm_id: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"success": True, "deleted_name": name, "sandbox_mock": True}
        return await self.client.delete_message_template(
            waba_id=waba_id, access_token=access_token, name=name, hsm_id=hsm_id
        )

    async def upload_media(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        filename: str,
        mime_type: str,
        content_bytes: bytes,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{phone_number_id}:{filename}:{len(content_bytes)}")
            return {"id": f"wa_media_{sfx}", "sandbox_mock": True}
        return await self.client.upload_media(
            phone_number_id=phone_number_id,
            access_token=access_token,
            filename=filename,
            mime_type=mime_type,
            content_bytes=content_bytes,
        )

    async def send_message(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        payload: dict[str, Any],
        idempotency_hint: str = "",
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            if self.sandbox_scenario == "rate_limited":
                raise WhatsAppProviderException(
                    "Simulated 80 MPS throughput cap exceeded.",
                    code="WHATSAPP_RATE_LIMITED",
                    status_code=429,
                    retry_after_seconds=60,
                    wa_error_code=130429,
                )
            if self.sandbox_scenario == "window_closed_131047":
                raise WhatsAppProviderException(
                    "Simulated outside 24h CSW failure.",
                    code="WHATSAPP_24H_WINDOW_CLOSED",
                    status_code=422,
                    wa_error_code=131047,
                )
            if self.sandbox_scenario == "freq_capped_131049":
                raise WhatsAppProviderException(
                    "Simulated Meta ecosystem marketing frequency cap.",
                    code="WHATSAPP_FREQUENCY_CAPPED_131049",
                    status_code=429,
                    retry_after_seconds=86400,
                    wa_error_code=131049,
                )
            sfx = _suffix(f"{phone_number_id}:{payload.get('to')}:{idempotency_hint}")
            return {
                "messaging_product": "whatsapp",
                "contacts": [
                    {"input": payload.get("to"), "wa_id": str(payload.get("to")).lstrip("+")}
                ],
                "messages": [{"id": f"wamid.HBgM{sfx}", "message_status": "accepted"}],
                "sandbox_mock": True,
            }
        return await self.client.send_message(
            phone_number_id=phone_number_id, access_token=access_token, payload=payload
        )

    async def mark_read(
        self, *, phone_number_id: str, access_token: str, wa_message_id: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"success": True, "sandbox_mock": True}
        return await self.client.mark_message_read(
            phone_number_id=phone_number_id,
            access_token=access_token,
            wa_message_id=wa_message_id,
        )

    async def fetch_pricing_analytics(
        self,
        *,
        waba_id: str,
        access_token: str,
        start_ts: int,
        end_ts: int,
        granularity: str = "DAY",
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            start_dt = datetime.fromtimestamp(start_ts, tz=timezone.utc)
            date_key = start_dt.strftime("%Y-%m-%d")
            return [
                {
                    "date_key": date_key,
                    "start": start_ts,
                    "end": end_ts,
                    "pricing_category": "MARKETING",
                    "country_code": "US",
                    "volume": 120,
                    "cost": 3.00,
                },
                {
                    "date_key": date_key,
                    "start": start_ts,
                    "end": end_ts,
                    "pricing_category": "UTILITY",
                    "country_code": "US",
                    "volume": 340,
                    "cost": 2.72,
                },
                {
                    "date_key": date_key,
                    "start": start_ts,
                    "end": end_ts,
                    "pricing_category": "SERVICE",
                    "country_code": "US",
                    "volume": 95,
                    "cost": 0.0,
                },
            ]
        raw = await self.client.get_pricing_analytics(
            waba_id=waba_id,
            access_token=access_token,
            start_ts=start_ts,
            end_ts=end_ts,
            granularity=granularity,
        )
        pa = raw.get("pricing_analytics") if isinstance(raw, dict) else {}
        points = list(pa.get("data_points") or []) if isinstance(pa, dict) else []
        out: list[dict[str, Any]] = []
        for dp in points:
            ts = int(dp.get("start") or start_ts)
            out.append(
                {
                    "date_key": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
                    "start": ts,
                    "end": int(dp.get("end") or end_ts),
                    "pricing_category": str(dp.get("pricing_category") or "UTILITY").upper(),
                    "country_code": str(dp.get("country") or "US").upper(),
                    "volume": int(dp.get("volume") or 0),
                    "cost": float(dp.get("cost") or 0.0),
                }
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
                status="EXPIRED",
                token_valid=False,
                sanitized_message="WhatsApp access token has expired.",
                checked_at=now,
            )
        try:
            assets = await self.discover_waba_assets(
                access_token=access_token,
                granted_scopes=WHATSAPP_DEFAULT_SCOPES,
            )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="WhatsApp Business Cloud API connection verified.",
                checked_at=now,
                details={"wabas_count": len(assets.get("wabas", []))},
            )
        except WhatsAppProviderException as exc:
            return ConnectionHealthResult(
                healthy=False,
                status="REAUTHORIZATION_REQUIRED" if exc.status_code == 401 else "UNHEALTHY",
                token_valid=exc.status_code != 401,
                sanitized_message=exc.message,
                checked_at=now,
                details={"error_code": exc.code},
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        seed = PROVIDER_SEEDS_BY_KEY.get(ProviderKey.WHATSAPP_BUSINESS.value)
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
                sanitized_reason="Missing X-Hub-Signature-256 header on WhatsApp webhook.",
            )

        if not valid:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason="Invalid X-Hub-Signature-256 signature.",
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

        entries = payload.get("entry") if isinstance(payload.get("entry"), list) else []
        first_entry = entries[0] if entries and isinstance(entries[0], dict) else {}
        changes = first_entry.get("changes") if isinstance(first_entry.get("changes"), list) else []
        first_change = changes[0] if changes and isinstance(changes[0], dict) else {}
        val = first_change.get("value") if isinstance(first_change.get("value"), dict) else {}
        val_meta = val.get("metadata") if isinstance(val.get("metadata"), dict) else {}

        route_key = (
            lower.get("x-webhook-subscription-id")
            or first_entry.get("id")
            or val_meta.get("phone_number_id")
            or payload.get("subscription_id")
            or payload.get("account_id")
        )

        msgs = val.get("messages") if isinstance(val.get("messages"), list) else []
        statuses = val.get("statuses") if isinstance(val.get("statuses"), list) else []
        first_msg = msgs[0] if msgs and isinstance(msgs[0], dict) else {}
        first_stat = statuses[0] if statuses and isinstance(statuses[0], dict) else {}
        raw_time = (
            first_entry.get("time")
            or first_msg.get("timestamp")
            or first_stat.get("timestamp")
            or payload.get("timestamp")
            or lower.get("x-webhook-timestamp")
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

        field_name = first_change.get("field") or payload.get("event_type") or "messages"
        event_type = f"whatsapp_business_account.{field_name}"
        event_id = str(
            payload.get("event_id")
            or lower.get("x-webhook-event-id")
            or first_msg.get("id")
            or first_stat.get("id")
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
        resource_type: str = "wabas",
        cursor: str | None = None,
    ) -> SyncPageResult:
        assets = await self.discover_waba_assets(
            access_token=access_token,
            granted_scopes=WHATSAPP_DEFAULT_SCOPES,
            hint_waba_id=cursor,
        )
        items: list[dict[str, Any]] = []
        for waba in assets.get("wabas", []):
            templates = await self.list_templates(
                waba_id=waba["waba_id"], access_token=access_token
            )
            items.append({"waba": waba, "templates_count": len(templates)})
        return SyncPageResult(
            items_processed=len(items),
            next_cursor=None,
            has_more=False,
            metadata={"resource_type": resource_type, "items": items},
        )
