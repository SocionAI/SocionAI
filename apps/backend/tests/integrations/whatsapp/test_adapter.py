"""Unit tests for WhatsAppBusinessAdapter sandbox scenarios & webhook signature verification."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone

import pytest

from app.modules.integrations.models import ProviderKey
from app.modules.integrations.whatsapp.adapter import WhatsAppBusinessAdapter
from app.modules.integrations.whatsapp.client import WhatsAppProviderException


@pytest.mark.asyncio
async def test_whatsapp_adapter_sandbox_happy_and_error_scenarios() -> None:
    adapter = WhatsAppBusinessAdapter(sandbox_mode=True, sandbox_scenario="healthy")
    url = adapter.get_authorization_url(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        authorize_url="https://www.facebook.com/v25.0/dialog/oauth",
        client_id="cid_wa",
        redirect_uri="http://localhost:3001/integrations/callback",
        state="state_123456",
        scopes=["whatsapp_business_management", "whatsapp_business_messaging"],
        extra_params={"config_id": "cfg_99"},
    )
    assert "config_id=cfg_99" in url
    assert "override_default_response_type=true" in url

    bundle = await adapter.exchange_authorization_code(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        token_url="https://graph.facebook.com/v25.0/oauth/access_token",
        code="code_abc",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid_wa",
        client_secret="sec_wa",
    )
    assert bundle.access_token.startswith("mock_wa_token_")

    discovered = await adapter.discover_accounts(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        access_token=bundle.access_token,
        scopes=bundle.granted_scopes,
    )
    assert len(discovered) == 1
    assert discovered[0].account_type == "WHATSAPP_PHONE_NUMBER"

    sync_page = await adapter.fetch_sync_page(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        access_token=bundle.access_token,
        resource_type="wabas",
    )
    assert sync_page.items_processed == 1

    health = await adapter.validate_connection(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        access_token=bundle.access_token,
        token_expires_at=None,
    )
    assert health.healthy is True

    # 131049 & 130429 & no_waba deterministic sandbox scenarios
    cap_adapter = WhatsAppBusinessAdapter(sandbox_mode=True, sandbox_scenario="freq_capped_131049")
    with pytest.raises(WhatsAppProviderException) as exc_cap:
        await cap_adapter.send_message(
            phone_number_id="p1", access_token="t", payload={"to": "15550101234"}
        )
    assert exc_cap.value.wa_error_code == 131049

    empty_adapter = WhatsAppBusinessAdapter(sandbox_mode=True, sandbox_scenario="no_waba")
    assert (await empty_adapter.discover_waba_assets(access_token="t", granted_scopes=[]))[
        "wabas"
    ] == []


def test_whatsapp_adapter_verify_webhook_hmac() -> None:
    adapter = WhatsAppBusinessAdapter(sandbox_mode=True)
    secret = "mock_webhook_signing_secret"
    now_ts = int(datetime.now(timezone.utc).timestamp())
    body = json.dumps(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "waba_12345",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "metadata": {"phone_number_id": "phone_999"},
                                "messages": [{"id": "wamid.in1", "timestamp": str(now_ts)}],
                            },
                        }
                    ],
                }
            ],
        }
    ).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    ok = adapter.verify_webhook(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        payload_bytes=body,
        headers={"x-hub-signature-256": f"sha256={sig}"},
        signing_secret=secret,
    )
    assert ok.is_valid is True
    assert ok.route_key == "waba_12345"
    assert ok.event_id == "wamid.in1"
    assert ok.event_type == "whatsapp_business_account.messages"

    bad = adapter.verify_webhook(
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        payload_bytes=body,
        headers={"x-hub-signature-256": "sha256=deadbeef"},
        signing_secret=secret,
    )
    assert bad.is_valid is False
