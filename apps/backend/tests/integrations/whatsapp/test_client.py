"""Unit tests for WhatsAppGraphClient HTTP error normalization, PIN masking, and API calls."""

from __future__ import annotations

import httpx
import pytest

from app.core.exceptions import BasePlatformException
from app.modules.integrations.whatsapp.client import (
    WhatsAppGraphClient,
    WhatsAppProviderException,
    translate_whatsapp_error_response,
)


def test_translate_whatsapp_error_codes_and_pin_masking() -> None:
    resp_131047 = httpx.Response(
        400,
        json={"error": {"code": 131047, "message": "Re-engagement message", "fbtrace_id": "t1"}},
    )
    err = translate_whatsapp_error_response(resp_131047)
    assert err.code == "WHATSAPP_24H_WINDOW_CLOSED"
    assert err.status_code == 422
    assert err.wa_error_code == 131047

    resp_131049 = httpx.Response(
        400,
        json={
            "error": {
                "code": 131049,
                "message": "This message was not delivered to maintain healthy ecosystem",
            }
        },
    )
    err2 = translate_whatsapp_error_response(resp_131049)
    assert err2.code == "WHATSAPP_FREQUENCY_CAPPED_131049"
    assert err2.status_code == 429
    assert err2.retry_after_seconds == 86400

    resp_pin = httpx.Response(
        400,
        json={"error": {"code": 100, "message": 'Rejected {"pin": "987654"} for number'}},
    )
    err_pin = translate_whatsapp_error_response(resp_pin, sensitive_pin="987654")
    assert "987654" not in err_pin.message
    assert "******" in err_pin.message


@pytest.mark.asyncio
async def test_whatsapp_graph_client_mock_transport() -> None:
    captured: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append((request.method, str(request.url)))
        path = request.url.path
        if path.endswith("/subscribed_apps") or path.endswith("/register"):
            return httpx.Response(200, json={"success": True})
        if path.endswith("/messages"):
            return httpx.Response(
                200,
                json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.test123"}]},
            )
        if path.endswith("/media"):
            return httpx.Response(200, json={"id": "wa_media_999"})
        if path.endswith("/media_sec"):
            return httpx.Response(200, json={"url": "http://127.0.0.1/internal-secret"})
        if "pricing_analytics" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "pricing_analytics": {
                        "data_points": [
                            {
                                "start": 1764201600,
                                "end": 1764288000,
                                "pricing_category": "MARKETING",
                                "country": "US",
                                "volume": 10,
                                "cost": 0.25,
                            }
                        ]
                    }
                },
            )
        return httpx.Response(200, json={"data": []})

    client = WhatsAppGraphClient(api_version="v25.0", transport=httpx.MockTransport(handler))
    assert (await client.subscribe_app_to_waba(waba_id="w1", access_token="tok"))["success"] is True
    assert (
        await client.register_phone_number(phone_number_id="p1", access_token="tok", pin="123456")
    )["success"] is True
    sent = await client.send_message(
        phone_number_id="p1",
        access_token="tok",
        payload={"to": "15550101234", "type": "text", "text": {"body": "hello"}},
    )
    assert sent["messages"][0]["id"] == "wamid.test123"
    up = await client.upload_media(
        phone_number_id="p1",
        access_token="tok",
        filename="receipt.pdf",
        mime_type="application/pdf",
        content_bytes=b"%PDF-1.4",
    )
    assert up["id"] == "wa_media_999"
    pa = await client.get_pricing_analytics(
        waba_id="w1", access_token="tok", start_ts=1764201600, end_ts=1764288000
    )
    assert pa["pricing_analytics"]["data_points"][0]["volume"] == 10

    # SSRF defense must reject private/loopback Meta media download URLs
    with pytest.raises(BasePlatformException):
        await client.get_media_metadata(media_id="media_sec", access_token="tok")

    assert any("/v25.0/" in u for _, u in captured)


@pytest.mark.asyncio
async def test_whatsapp_client_130429_rate_limit_exception() -> None:
    def rl_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            headers={"Retry-After": "45"},
            json={"error": {"code": 130429, "message": "Throughput limit hit"}},
        )

    client = WhatsAppGraphClient(api_version="v25.0", transport=httpx.MockTransport(rl_handler))
    with pytest.raises(WhatsAppProviderException) as exc:
        await client.send_message(phone_number_id="p1", access_token="tok", payload={"to": "123"})
    assert exc.value.code == "WHATSAPP_RATE_LIMITED"
    assert exc.value.retry_after_seconds == 45
