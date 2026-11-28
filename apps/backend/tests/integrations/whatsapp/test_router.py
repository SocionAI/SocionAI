"""
Integration tests for WhatsApp Business Platform FastAPI router endpoints.
Uses fastapi_dependency_overrides to verify HTTP envelopes, RBAC enforcement,
Idempotency-Key forwarding, webhook challenge/ingest, and HTTP 422 unsupported action guards.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.integrations.whatsapp.client import WhatsAppProviderException
from app.modules.integrations.whatsapp.models import (
    WhatsAppDeliveryStatus,
    WhatsAppMessage,
    WhatsAppMessageDirection,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


class TestWhatsAppRouterEndpoints:
    def test_status_returns_200_envelope(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        payload = {
            "provider_key": "whatsapp_business",
            "api_version": "v25.0",
            "sandbox_mode": True,
            "connected_wabas_count": 1,
            "registered_phones_count": 1,
            "mappings_count": 1,
            "approved_templates_count": 2,
            "open_conversations_count": 3,
            "active_windows_count": 1,
            "unread_notifications_count": 0,
            "wallet_available_usd": Decimal("25.0000"),
            "latest_connection_status": "CONNECTED",
        }
        with (
            fastapi_dependency_overrides(app, user=user, org=org),
            patch(
                "app.modules.integrations.whatsapp.service.get_whatsapp_status",
                new_callable=AsyncMock,
                return_value=payload,
            ),
        ):
            resp = client.get("/api/v1/integrations/whatsapp/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["provider_key"] == "whatsapp_business"
        assert body["data"]["api_version"] == "v25.0"

    def test_send_message_viewer_rbac_forbidden_and_window_422(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        phone_id = uuid.uuid4()

        # VIEWER lacks whatsapp:messages_send
        with fastapi_dependency_overrides(app, user=user, org=org, role="VIEWER"):
            resp_forbid = client.post(
                "/api/v1/integrations/whatsapp/messages/send",
                json={
                    "whatsapp_phone_db_id": str(phone_id),
                    "to_phone_e164": "+15550104422",
                    "message_type": "text",
                    "text_body": "Hi",
                },
            )
        assert resp_forbid.status_code == 403

        # 24h CSW closed maps to HTTP 422 WHATSAPP_24H_WINDOW_CLOSED
        with (
            fastapi_dependency_overrides(app, user=user, org=org, role="OWNER"),
            patch(
                "app.modules.integrations.whatsapp.service.send_message",
                new_callable=AsyncMock,
                side_effect=WhatsAppProviderException(
                    "Window closed",
                    code="WHATSAPP_24H_WINDOW_CLOSED",
                    status_code=422,
                    wa_error_code=131047,
                ),
            ),
        ):
            resp_422 = client.post(
                "/api/v1/integrations/whatsapp/messages/send",
                headers={"Idempotency-Key": "msg-idem-1"},
                json={
                    "whatsapp_phone_db_id": str(phone_id),
                    "to_phone_e164": "+15550104422",
                    "message_type": "text",
                    "text_body": "Outside 24h",
                },
            )
        assert resp_422.status_code == 422
        assert resp_422.json()["error"]["code"] == "WHATSAPP_24H_WINDOW_CLOSED"

        # Successful template dispatch returns 201 envelope
        msg_obj = WhatsAppMessage(
            id=uuid.uuid4(),
            organization_id=org.id,
            conversation_db_id=uuid.uuid4(),
            whatsapp_phone_db_id=phone_id,
            contact_db_id=uuid.uuid4(),
            direction=WhatsAppMessageDirection.OUTBOUND.value,
            message_type="template",
            wa_message_id="wamid.ok",
            delivery_status=WhatsAppDeliveryStatus.SENT.value,
            pricing_category="UTILITY",
            estimated_cost_usd=Decimal("0.008000"),
            billed_cost_usd=Decimal("0.008000"),
            is_billable=True,
            text_body="Order update",
            payload_json={},
            created_at=datetime.now(timezone.utc),
        )
        with (
            fastapi_dependency_overrides(app, user=user, org=org, role="OWNER"),
            patch(
                "app.modules.integrations.whatsapp.service.send_message",
                new_callable=AsyncMock,
                return_value=msg_obj,
            ) as mock_send,
        ):
            resp_ok = client.post(
                "/api/v1/integrations/whatsapp/messages/send",
                headers={"Idempotency-Key": "msg-idem-2"},
                json={
                    "whatsapp_phone_db_id": str(phone_id),
                    "to_phone_e164": "+15550104422",
                    "message_type": "template",
                    "template_id": str(uuid.uuid4()),
                },
            )
        assert resp_ok.status_code == 201
        assert resp_ok.json()["data"]["wa_message_id"] == "wamid.ok"
        assert mock_send.call_args.kwargs["idempotency_key"] == "msg-idem-2"

    def test_webhook_challenge_and_signed_ingest_and_unsupported_action(
        self, client: TestClient
    ) -> None:
        mock_db = create_mock_db_session()
        user = create_mock_user()
        org = create_mock_organization()
        with (
            fastapi_dependency_overrides(app, user=user, org=org, mock_db=mock_db),
            patch(
                "app.modules.integrations.services.verify_webhook_challenge",
                new_callable=AsyncMock,
                return_value="wa_challenge_ok",
            ),
        ):
            resp_ch = client.get(
                "/api/v1/integrations/whatsapp/webhooks",
                params={
                    "hub.mode": "subscribe",
                    "hub.verify_token": "mock_whatsapp_verify_token",
                    "hub.challenge": "wa_challenge_ok",
                },
            )
        assert resp_ch.status_code == 200
        assert resp_ch.text == "wa_challenge_ok"

        body_bytes = json.dumps({"object": "whatsapp_business_account", "entry": []}).encode(
            "utf-8"
        )
        sig = hmac.new(b"secret", body_bytes, hashlib.sha256).hexdigest()
        with (
            fastapi_dependency_overrides(app, user=user, org=org, mock_db=mock_db),
            patch(
                "app.modules.integrations.services.ingest_provider_webhook",
                new_callable=AsyncMock,
                return_value={
                    "status": "accepted",
                    "provider_key": "whatsapp_business",
                    "event_id": "evt_1",
                    "processing_status": "QUEUED",
                    "webhook_event_record_id": uuid.uuid4(),
                },
            ),
        ):
            resp_wh = client.post(
                "/api/v1/integrations/whatsapp/webhooks",
                headers={"X-Hub-Signature-256": f"sha256={sig}"},
                content=body_bytes,
            )
        assert resp_wh.status_code == 200
        assert resp_wh.json()["data"]["status"] == "accepted"

        user = create_mock_user()
        org = create_mock_organization()
        with fastapi_dependency_overrides(app, user=user, org=org):
            resp_unsup = client.post(
                "/api/v1/integrations/whatsapp/unsupported-actions",
                json={"operation_key": "messaging.personal_group_broadcast"},
            )
        assert resp_unsup.status_code == 422
        assert resp_unsup.json()["error"]["code"] == "UNSUPPORTED_PROVIDER_OPERATION"
