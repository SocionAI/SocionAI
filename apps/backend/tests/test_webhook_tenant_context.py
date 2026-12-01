"""Only cryptographically verified, fresh, database-routed webhooks retain tenant context."""

import hashlib
import hmac
import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.database import bind_organization_context
from app.core.exceptions import BasePlatformException
from app.modules.integrations import services
from app.modules.integrations.adapters.mock import SandboxMockIntegrationAdapter
from app.modules.integrations.models import WebhookEvent, WebhookRoutingIndex
from tests.integration_helpers import create_mock_provider
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


@dataclass
class WebhookHarness:
    db: AsyncMock
    routing: WebhookRoutingIndex
    payload: dict[str, object]
    bind: AsyncMock
    duplicate: AsyncMock
    signing_secret: str

    def signed_request(self) -> tuple[bytes, dict[str, str]]:
        body = json.dumps(self.payload).encode("utf-8")
        signature = hmac.new(self.signing_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        return body, {"x-hub-signature-256": f"sha256={signature}"}


@pytest.fixture
def webhook(monkeypatch: pytest.MonkeyPatch) -> Iterator[WebhookHarness]:
    provider = create_mock_provider("facebook")
    routing = WebhookRoutingIndex(
        id=uuid.uuid4(),
        provider_key="facebook",
        route_key="verified-page-route",
        organization_id=uuid.uuid4(),
        connection_id=uuid.uuid4(),
    )
    db = create_mock_db_session()
    db.info = {}
    db.execute.side_effect = [
        create_mock_result(scalar=routing),
        create_mock_result(),  # Transaction-local credential lookup scope
        create_mock_result(scalar=None),  # No per-connection signing secret
        create_mock_result(),  # Persistent session context after verification
        create_mock_result(scalar=None),  # No existing event
    ]
    signing_secret = "mock_webhook_signing_secret"
    monkeypatch.setenv("FACEBOOK_WEBHOOK_SECRET", signing_secret)
    payload: dict[str, object] = {
        "event_id": "verified-event",
        "event_type": "page.comment",
        "subscription_id": routing.route_key,
        "timestamp": int(datetime.now(timezone.utc).timestamp()),
        "organization_id": str(uuid.uuid4()),  # A signed payload still cannot choose the tenant.
    }
    with (
        patch.object(services, "resolve_provider", new=AsyncMock(return_value=provider)),
        patch.object(
            services,
            "get_settings",
            return_value=SimpleNamespace(
                ENABLE_SANDBOX_MODE=True, WEBHOOK_REPLAY_WINDOW_SECONDS=300
            ),
        ),
        patch.object(
            services, "get_integration_adapter", return_value=SandboxMockIntegrationAdapter()
        ),
        patch.object(
            services, "bind_organization_context", new=AsyncMock(wraps=bind_organization_context)
        ) as bind,
        patch.object(
            services, "_is_redis_webhook_duplicate", new=AsyncMock(return_value=False)
        ) as duplicate,
    ):
        yield WebhookHarness(db, routing, payload, bind, duplicate, signing_secret)


@pytest.mark.parametrize(
    ("rejection", "error_code"),
    [
        ("signature", "INVALID_WEBHOOK_SIGNATURE"),
        ("expired", "WEBHOOK_TIMESTAMP_EXPIRED"),
        ("routing", "RESOURCE_NOT_FOUND"),
    ],
)
async def test_rejected_webhooks_never_retain_tenant_context(
    webhook: WebhookHarness, rejection: str, error_code: str
) -> None:
    if rejection == "expired":
        webhook.payload["timestamp"] = int(datetime.now(timezone.utc).timestamp()) - 600
    elif rejection == "routing":
        webhook.db.execute.side_effect = [create_mock_result(scalar=None)]
    body, headers = webhook.signed_request()
    if rejection == "signature":
        headers["x-hub-signature-256"] = "sha256=invalid"

    with pytest.raises(BasePlatformException) as error:
        await services.ingest_provider_webhook(
            webhook.db,
            provider_id_or_key="facebook",
            payload_bytes=body,
            headers=headers,
            dispatch_async=False,
        )

    assert error.value.code == error_code
    webhook.bind.assert_not_awaited()
    webhook.duplicate.assert_not_awaited()
    webhook.db.add.assert_not_called()
    webhook.db.commit.assert_not_awaited()
    webhook.db.refresh.assert_not_awaited()
    assert webhook.db.info == {}


async def test_verified_webhook_remembers_only_database_routing_before_commit(
    webhook: WebhookHarness,
) -> None:
    timeline: list[str] = []

    async def duplicate(provider_key: str, event_id: str) -> bool:
        webhook.bind.assert_awaited_once_with(webhook.db, webhook.routing.organization_id)
        assert webhook.routing.organization_id in webhook.db.info.values()
        timeline.append("deduplicate")
        return False

    async def commit() -> None:
        assert timeline == ["deduplicate"]
        assert webhook.routing.organization_id in webhook.db.info.values()
        assert uuid.UUID(str(webhook.payload["organization_id"])) not in webhook.db.info.values()
        timeline.append("commit")

    async def refresh(event: WebhookEvent) -> None:
        assert timeline == ["deduplicate", "commit"]
        assert event.organization_id == webhook.routing.organization_id
        timeline.append("refresh")

    webhook.duplicate.side_effect = duplicate
    webhook.db.commit.side_effect = commit
    webhook.db.refresh.side_effect = refresh
    body, headers = webhook.signed_request()
    result = await services.ingest_provider_webhook(
        webhook.db,
        provider_id_or_key="facebook",
        payload_bytes=body,
        headers=headers,
        dispatch_async=False,
    )

    assert result["status"] == "accepted"
    assert timeline == ["deduplicate", "commit", "refresh"]
    webhook.bind.assert_awaited_once_with(webhook.db, webhook.routing.organization_id)
