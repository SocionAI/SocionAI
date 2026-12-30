"""Verification tests for Phase 1 P0 remediation items (ARCH-P0-001..006)."""

from __future__ import annotations

import hashlib
import hmac
import inspect
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core import entitlements
from app.core.config import Settings
from app.core.exceptions import ValidationException
from app.core.ssrf import SSRFBlockedException
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter
from app.modules.integrations.tiktok import service as tiktok_service
from app.modules.platform_ops import tasks as platform_ops_tasks

REPO_ROOT = Path(__file__).resolve().parents[4]


def test_p0_001_migration_database_url_required_in_workflows_and_settings() -> None:
    deploy_prod = (REPO_ROOT / ".github" / "workflows" / "deploy-prod.yml").read_text(
        encoding="utf-8"
    )
    promote_qa = (REPO_ROOT / ".github" / "workflows" / "promote-qa.yml").read_text(
        encoding="utf-8"
    )
    assert "MIGRATION_DATABASE_URL:" in deploy_prod
    assert "MIGRATION_DATABASE_URL:" in promote_qa

    qa_without_migration = Settings(
        _env_file=None,
        ENVIRONMENT="qa",
        DEBUG=False,
        JWT_SECRET_KEY="qa_isolated_jwt_secret_key_32_chars_min",
        AES_SECRET_KEY="cWFfYWVzXzMyX2J5dGVzX2tleV9mb3JfdGVzdGluZ18=",
        POSTGRES_PASSWORD="qa_db_password",
        REDIS_PASSWORD="qa_redis_password",
        S3_ACCESS_KEY="qa_s3_access_key",
        S3_SECRET_KEY="qa_s3_secret_key",
        ALLOWED_HOSTS=["qa.example.test"],
        MIGRATION_DATABASE_URL=None,
    )
    with pytest.raises(ValueError, match="MIGRATION_DATABASE_URL"):
        _ = qa_without_migration.alembic_database_url


def test_p0_002_platform_ops_tasks_import_and_webhooks_queue() -> None:
    assert callable(platform_ops_tasks.run_url_threat_analysis_task)
    src = inspect.getsource(platform_ops_tasks)
    assert "AsyncSessionLocal" in src
    assert "async_session_factory" not in src

    compose_text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "-Q default,publishing,ai_gen,sync,webhooks" in compose_text


def test_p0_004_reserve_quota_uses_row_locking() -> None:
    src = inspect.getsource(entitlements.reserve_quota)
    assert ".with_for_update()" in src


def test_p0_005_stripe_webhook_rejects_replayed_or_invalid_timestamp() -> None:
    secret = "whsec_test_secret_1234567890"
    adapter = StripePaymentGatewayAdapter(secret_key="sk_test_123", webhook_secret=secret)
    payload = b'{"id":"evt_1","type":"invoice.paid"}'

    def _sign(ts: str) -> str:
        signed = f"{ts}.".encode("utf-8") + payload
        sig = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
        return f"t={ts},v1={sig}"

    fresh_ts = str(int(time.time()))
    assert adapter.verify_webhook_signature(payload, _sign(fresh_ts)) is True

    stale_ts = str(int(time.time()) - 600)
    assert adapter.verify_webhook_signature(payload, _sign(stale_ts)) is False
    assert adapter.verify_webhook_signature(payload, _sign("not-an-int")) is False


@pytest.mark.asyncio
async def test_p0_006_tiktok_rejects_cross_tenant_s3_key_and_ssrf_url() -> None:
    org_id = uuid.uuid4()
    other_org_id = uuid.uuid4()
    acct = SimpleNamespace(id=uuid.uuid4(), connection_id=uuid.uuid4())

    db = AsyncMock()
    acct_result = MagicMock()
    acct_result.scalar_one_or_none.return_value = acct
    conn_result = MagicMock()
    conn_result.scalar_one_or_none.return_value = None
    db.execute.side_effect = [acct_result, conn_result]

    tenant_ctx = SimpleNamespace(organization=SimpleNamespace(id=org_id))

    cross_tenant_dto = SimpleNamespace(
        tiktok_account_db_id=acct.id,
        business_id=None,
        location_id=None,
        title="Test",
        caption="Test",
        privacy_level="PUBLIC_TO_EVERYONE",
        disable_duet=False,
        disable_comment=False,
        disable_stitch=False,
        source_video_url=None,
        source_s3_key=f"tenants/{other_org_id}/tiktok/video.mp4",
        duration_seconds=10,
    )
    with pytest.raises(ValidationException, match="tenant storage prefix"):
        await tiktok_service.create_tiktok_video(
            db, dto=cross_tenant_dto, tenant_context=tenant_ctx
        )

    db.execute.side_effect = [acct_result, conn_result]
    ssrf_dto = SimpleNamespace(
        tiktok_account_db_id=acct.id,
        business_id=None,
        location_id=None,
        title="Test",
        caption="Test",
        privacy_level="PUBLIC_TO_EVERYONE",
        disable_duet=False,
        disable_comment=False,
        disable_stitch=False,
        source_video_url="https://169.254.169.254/latest/meta-data/",
        source_s3_key=None,
        duration_seconds=10,
    )
    with pytest.raises(SSRFBlockedException):
        await tiktok_service.create_tiktok_video(db, dto=ssrf_dto, tenant_context=tenant_ctx)


def test_url_threat_webhook_rejects_duplicate_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.platform_ops import url_threat_service

    secret = "whsec_soar_replay_test_secret_12345"
    monkeypatch.setattr(
        url_threat_service,
        "get_settings",
        lambda: SimpleNamespace(
            ENVIRONMENT="production",
            URL_THREAT_WEBHOOK_SECRET=secret,
            WEBHOOK_REPLAY_WINDOW_SECONDS=300,
        ),
    )
    url_threat_service._SEEN_WEBHOOK_SIGNATURES.clear()
    ts = str(int(time.time()))
    body = b'{"url":"https://suspicious.example.test/login"}'
    sig = hmac.new(
        secret.encode("utf-8"), f"{ts}.".encode("utf-8") + body, hashlib.sha256
    ).hexdigest()

    url_threat_service.verify_url_threat_webhook_signature(
        raw_body=body, signature_header=f"sha256={sig}", timestamp_header=ts
    )
    with pytest.raises(ValidationException, match="Duplicate webhook delivery"):
        url_threat_service.verify_url_threat_webhook_signature(
            raw_body=body, signature_header=f"sha256={sig}", timestamp_header=ts
        )
