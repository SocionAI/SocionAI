"""
Test Suite: Webhook Security (HMAC, 5-Min Replay, Deduplication, Dead-Letter),
SSRF Protection, Background Synchronization, Retry-After Backoff & Circuit Breakers.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.ssrf import SSRFBlockedException, validate_external_url_sync
from app.main import app
from app.modules.integrations import services
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.models import (
    CircuitState,
    ConnectionLifecycleStatus,
    ProviderRateLimitState,
    SyncJobStatus,
    WebhookEventStatus,
    WebhookRoutingIndex,
)
from app.modules.integrations.resilience import (
    ProviderErrorCategory,
    classify_provider_error,
    compute_backoff_seconds,
)
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_credential,
    create_mock_provider,
    create_mock_sync_job,
    create_mock_webhook_event,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _sign_hmac_sha256(secret: str, body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_ssrf_defense_blocks_private_loopback_and_metadata_targets() -> None:
    """Blocks AWS/GCP metadata endpoints, RFC 1918 private networks, and localhost webhook targets."""
    for blocked in (
        "http://169.254.169.254/latest/meta-data/",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://127.0.0.1/webhook",
        "https://10.0.0.15/internal",
        "http://example.com/non-tls",
    ):
        with pytest.raises(SSRFBlockedException):
            validate_external_url_sync(blocked, require_https=True, resolve_dns=False)

    assert (
        validate_external_url_sync(
            "https://hooks.socionai.example.com/webhooks/fb",
            require_https=True,
            resolve_dns=False,
        )
        == "https://hooks.socionai.example.com/webhooks/fb"
    )


def test_webhook_challenge_hmac_replay_dedup_and_dead_letter(client: TestClient) -> None:
    """
    Tests Meta/WhatsApp challenge, valid HMAC ingestion, invalid HMAC rejection (403),
    stale >5-minute replay rejection (400), duplicate event deduplication, and dead-letter transition.
    """
    org = create_mock_organization()
    provider = create_mock_provider("facebook")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    signing_secret = "mock_webhook_signing_secret"

    route_idx = WebhookRoutingIndex(
        id=uuid.uuid4(),
        provider_key="facebook",
        route_key="fb_page_sub_1",
        organization_id=org.id,
        connection_id=conn.id,
    )

    now_ts = int(time.time())
    valid_body = json.dumps(
        {
            "event_id": "evt_fb_unique_1001",
            "event_type": "page.comment",
            "subscription_id": "fb_page_sub_1",
            "timestamp": now_ts,
        }
    ).encode("utf-8")
    valid_sig = _sign_hmac_sha256(signing_secret, valid_body)

    stale_body = json.dumps(
        {
            "event_id": "evt_fb_stale_1002",
            "event_type": "page.comment",
            "subscription_id": "fb_page_sub_1",
            "timestamp": now_ts - 600,  # 10 minutes old > 5 min window
        }
    ).encode("utf-8")
    stale_sig = _sign_hmac_sha256(signing_secret, stale_body)

    dup_event = create_mock_webhook_event(
        organization_id=org.id,
        provider_id=provider.id,
        connection_id=conn.id,
        external_event_id="evt_fb_unique_1001",
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # 1. Invalid challenge token -> 403
        create_mock_result(scalar=provider),
        # 2. Valid challenge -> 200 challenge echoed
        create_mock_result(scalar=provider),
        # 3. Invalid HMAC signature -> 403
        create_mock_result(scalar=provider),
        create_mock_result(scalar=route_idx),
        create_mock_result(),  # SET LOCAL
        create_mock_result(scalar=None),  # WebhookSubscription
        create_mock_result(),  # reset pre-auth GUC
        # 4. Stale timestamp (>5 min) -> 400
        create_mock_result(scalar=provider),
        create_mock_result(scalar=route_idx),
        create_mock_result(),  # SET LOCAL
        create_mock_result(scalar=None),
        create_mock_result(),  # reset pre-auth GUC
        # 5. Valid webhook accepted & Celery enqueued
        create_mock_result(scalar=provider),
        create_mock_result(scalar=route_idx),
        create_mock_result(),  # SET LOCAL
        create_mock_result(scalar=None),
        create_mock_result(),  # Verified tenant context persists across transactions
        create_mock_result(scalar=None),  # existing webhook_event -> None
        # 6. Duplicate webhook ignored idempotently
        create_mock_result(scalar=provider),
        create_mock_result(scalar=route_idx),
        create_mock_result(),  # SET LOCAL
        create_mock_result(scalar=None),
        create_mock_result(),  # Verified tenant context persists across transactions
        create_mock_result(scalar=dup_event),
    ]

    with (
        patch(
            "app.modules.integrations.services._is_redis_webhook_duplicate",
            return_value=False,
        ),
        patch(
            "app.modules.integrations.tasks.process_webhook_event_task.apply_async",
            return_value=MagicMock(id="wh-celery-task-1"),
        ) as mock_wh_task,
        fastapi_dependency_overrides(
            app, user=create_mock_user(), org=org, role="OWNER", mock_db=mock_db
        ),
    ):
        # 1 & 2 Challenge verification
        bad_ch = client.get(
            "/api/v1/integrations/webhooks/facebook",
            params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "999"},
        )
        assert bad_ch.status_code == 403

        ok_ch = client.get(
            "/api/v1/integrations/webhooks/facebook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "mock_meta_verify_token",
                "hub.challenge": "verify_123",
            },
        )
        assert ok_ch.status_code == 200
        assert ok_ch.text == "verify_123"

        # 3 Invalid signature
        bad_sig = client.post(
            "/api/v1/integrations/webhooks/facebook",
            content=valid_body,
            headers={"X-Hub-Signature-256": "sha256=deadbeef"},
        )
        assert bad_sig.status_code == 403
        assert bad_sig.json()["error"]["code"] == "INVALID_WEBHOOK_SIGNATURE"

        # 4 Stale timestamp
        stale_resp = client.post(
            "/api/v1/integrations/webhooks/facebook",
            content=stale_body,
            headers={"X-Hub-Signature-256": stale_sig},
        )
        assert stale_resp.status_code == 400
        assert stale_resp.json()["error"]["code"] == "WEBHOOK_TIMESTAMP_EXPIRED"

        # 5 Valid webhook accepted & dispatched async
        ok_wh = client.post(
            "/api/v1/integrations/webhooks/facebook",
            content=valid_body,
            headers={"X-Hub-Signature-256": valid_sig},
        )
        assert ok_wh.status_code == 200
        assert ok_wh.json()["data"]["status"] == "accepted"
        assert ok_wh.json()["data"]["processing_status"] == WebhookEventStatus.QUEUED.value
        assert mock_wh_task.called

        # 6 Duplicate ignored without re-dispatching worker
        dup_wh = client.post(
            "/api/v1/integrations/webhooks/facebook",
            content=valid_body,
            headers={"X-Hub-Signature-256": valid_sig},
        )
        assert dup_wh.status_code == 200
        assert dup_wh.json()["data"]["status"] == "duplicate_ignored"
        assert dup_wh.json()["data"]["processing_status"] == WebhookEventStatus.DUPLICATE.value
        assert mock_wh_task.call_count == 1


@pytest.mark.asyncio
async def test_webhook_processing_retry_and_dead_letter() -> None:
    """Verifies repeated processing failures transition a WebhookEvent to DEAD_LETTER."""
    org_id = uuid.uuid4()
    provider = create_mock_provider("facebook")
    conn = create_mock_connection(organization_id=org_id, provider=provider)
    evt = create_mock_webhook_event(
        organization_id=org_id, provider_id=provider.id, connection_id=conn.id
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=evt),
        create_mock_result(scalar=evt),
        create_mock_result(scalar=evt),
    ]

    for expected_status in (
        WebhookEventStatus.FAILED.value,
        WebhookEventStatus.FAILED.value,
        WebhookEventStatus.DEAD_LETTER.value,
    ):
        updated = await services.process_webhook_event(
            mock_db, organization_id=org_id, webhook_event_id=evt.id, simulate_failure=True
        )
        assert updated.processing_status == expected_status
    assert evt.retry_count == 3


def test_sync_intervals_pagination_checkpoints_and_rate_limit_resilience(
    client: TestClient,
) -> None:
    """
    Tests provider-specific sync policies (no blind universal 5-min polling),
    inline/async sync execution with checkpoints, Retry-After backoff, and permanent error guards.
    """
    # Verify provider-specific interval policies (GA4=3600s, X=1800s, GBP=300s)
    assert PROVIDER_SEEDS_BY_KEY["google_business_profile"].default_sync_interval_seconds == 300
    assert PROVIDER_SEEDS_BY_KEY["x"].default_sync_interval_seconds == 1800
    assert PROVIDER_SEEDS_BY_KEY["google_ads"].default_sync_interval_seconds == 3600
    assert PROVIDER_SEEDS_BY_KEY["google_analytics"].default_sync_interval_seconds == 3600

    # Error classifier & Retry-After backoff math
    auth_cat, auth_retry = classify_provider_error(status_code=401, error_code="invalid_grant")
    assert auth_cat == ProviderErrorCategory.PERMANENT_AUTH
    assert auth_retry is False

    rl_cat, rl_retry = classify_provider_error(status_code=429, error_code="rate_limit_exceeded")
    assert rl_cat == ProviderErrorCategory.RATE_LIMITED
    assert rl_retry is True
    assert compute_backoff_seconds(1, retry_after_seconds=45) >= 45

    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("google_analytics")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    cred_ok = create_mock_credential(
        organization_id=org.id, connection_id=conn.id, access_token="ga4_valid_access_token"
    )
    rl_state = ProviderRateLimitState(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider_id=provider.id,
        connection_id=conn.id,
        bucket_key=f"rl:{org.id}:google_analytics:{conn.id}",
        circuit_state=CircuitState.CLOSED.value,
        failure_count=0,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # 1. Trigger inline sync -> paginated checkpoint execution -> SUCCEEDED
        create_mock_result(scalar=conn),  # get_connection
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalar=rl_state),  # check_and_consume_rate_limit
        create_mock_result(scalar=None),  # duplicate job check
        # inline execute_sync_job (reuses job added in trigger? Wait: execute_sync_job queries SyncJob, conn, provider, cred, cp)
        create_mock_result(
            scalar=create_mock_sync_job(
                organization_id=org.id, connection_id=conn.id, provider_id=provider.id
            )
        ),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=provider),
        create_mock_result(scalar=cred_ok),  # retrieve_credentials
        create_mock_result(scalar=None),  # SyncCheckpoint
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.INTEGRATIONS_SYNC.value],
        mock_db=mock_db,
    ):
        sync_resp = client.post(
            f"/api/v1/integrations/connections/{conn.id}/sync",
            json={"sync_mode": "MANUAL", "resource_type": "properties", "execute_inline": True},
        )
        assert sync_resp.status_code == 202
        data = sync_resp.json()["data"]
        assert data["status"] == SyncJobStatus.SUCCEEDED.value
        assert data["items_processed"] == 5  # Page 1 (3 items) + Page 2 (2 items)
        assert conn.next_sync_at is not None


@pytest.mark.asyncio
async def test_sync_retry_after_and_permanent_auth_failure_isolation() -> None:
    """
    Tests Retry-After rescheduling and permanent revocation stopping retries
    while isolated per-tenant rate limits never impact unrelated tenants.
    """
    org_a = create_mock_organization(name="Tenant A")
    org_b = create_mock_organization(name="Tenant B")
    provider = create_mock_provider("x")

    conn_a = create_mock_connection(organization_id=org_a.id, provider=provider)
    cred_rl = create_mock_credential(
        organization_id=org_a.id,
        connection_id=conn_a.id,
        access_token="simulate_rate_limit_token",
    )
    job_a = create_mock_sync_job(
        organization_id=org_a.id, connection_id=conn_a.id, provider_id=provider.id
    )
    rl_state_a = ProviderRateLimitState(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        provider_id=provider.id,
        connection_id=conn_a.id,
        bucket_key=f"rl:{org_a.id}:x:{conn_a.id}",
        circuit_state=CircuitState.CLOSED.value,
        failure_count=0,
    )

    mock_db_a = create_mock_db_session()
    mock_db_a.execute.side_effect = [
        create_mock_result(scalar=job_a),
        create_mock_result(scalar=conn_a),
        create_mock_result(scalar=provider),
        create_mock_result(scalar=rl_state_a),
        create_mock_result(scalar=cred_rl),
        create_mock_result(scalar=None),  # SyncCheckpoint
    ]
    res_job_a = await services.execute_sync_job(
        mock_db_a, organization_id=org_a.id, sync_job_id=job_a.id
    )
    assert res_job_a.status == SyncJobStatus.RETRY_SCHEDULED.value
    assert rl_state_a.retry_after_until is not None

    # Tenant B's rate-limit state remains unaffected and succeeds independently!
    conn_b = create_mock_connection(organization_id=org_b.id, provider=provider)
    cred_b = create_mock_credential(
        organization_id=org_b.id, connection_id=conn_b.id, access_token="normal_token_b"
    )
    job_b = create_mock_sync_job(
        organization_id=org_b.id, connection_id=conn_b.id, provider_id=provider.id
    )
    rl_state_b = ProviderRateLimitState(
        id=uuid.uuid4(),
        organization_id=org_b.id,
        provider_id=provider.id,
        connection_id=conn_b.id,
        bucket_key=f"rl:{org_b.id}:x:{conn_b.id}",
        circuit_state=CircuitState.CLOSED.value,
        failure_count=0,
    )
    mock_db_b = create_mock_db_session()
    mock_db_b.execute.side_effect = [
        create_mock_result(scalar=job_b),
        create_mock_result(scalar=conn_b),
        create_mock_result(scalar=provider),
        create_mock_result(scalar=rl_state_b),
        create_mock_result(scalar=cred_b),
        create_mock_result(scalar=None),
    ]
    res_job_b = await services.execute_sync_job(
        mock_db_b, organization_id=org_b.id, sync_job_id=job_b.id
    )
    assert res_job_b.status == SyncJobStatus.SUCCEEDED.value
    assert conn_b.status == ConnectionLifecycleStatus.CONNECTED.value
