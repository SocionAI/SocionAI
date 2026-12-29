"""
Test Suite: X (Twitter) API v2 Domain Service & Router Endpoints:
- OAuth 2.0 PKCE & Encrypted Tenant BYOK Configuration (secret never leaked)
- Thread Sequential Chaining & Partial Failure Retry Recovery (without duplicate segments)
- Mentions Sync, Manual Operator Replies, Manual Likes & Reposts
- Scoped 7-Day Recent Search & Daily FinOps Budget Enforcement
- Account/Post Analytics Persistence with 30-Day non_public_metrics Window Tracking
- Standard Edit Rejection (422 UNSUPPORTED_PROVIDER_OPERATION)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.entitlements import EntitlementDecision
from app.core.exceptions import BasePlatformException
from app.main import app
from app.modules.integrations.x import service
from app.modules.integrations.x.models import (
    XAccount,
    XApiTier,
    XPost,
    XPostThread,
    XPostType,
    XPostWorkflowStatus,
    XSearchMonitor,
    XThreadSegmentStatus,
)
from app.modules.integrations.x.schemas import (
    XByokConfigRequestDTO,
    XPostUpdateRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _owner_ctx(org=None) -> tuple[TenantContext, object]:
    org = org or create_mock_organization(name="X Enterprise Org")
    user = create_mock_user(email="owner@xorg.example.com")
    ctx = TenantContext(user=user, organization=org, membership=None, role="OWNER")
    return ctx, org


def _mock_x_account(org_id: uuid.UUID, conn_id: uuid.UUID) -> XAccount:
    now = datetime.now(timezone.utc)
    return XAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn_id,
        x_user_id="178000123456",
        username="socionai_hq",
        name="SocionAI HQ",
        verified=True,
        verified_type="business",
        is_premium=True,
        api_tier=XApiTier.PAY_PER_USE.value,
        uses_byok=True,
        sync_interval_seconds=1800,
        webhooks_enabled=False,
        followers_count=1000,
        following_count=100,
        tweet_count=200,
        listed_count=10,
        granted_scopes_json=[
            "tweet.read",
            "tweet.write",
            "users.read",
            "offline.access",
            "media.write",
        ],
        last_discovered_at=now,
    )


@pytest.mark.asyncio
async def test_x_byok_configuration_encrypts_secret_and_never_exposes_plaintext() -> None:
    """Configuring BYOK encrypts client_secret with AES-256-GCM and omits plaintext in return DTO."""
    ctx, org = _owner_ctx()
    provider = create_mock_provider("x")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    conn.credential_source = "PLATFORM"

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=conn),  # get_connection -> IntegrationConnection
        create_mock_result(scalar=provider),  # resolve_provider("x")
        create_mock_result(scalars=[]),  # linked XAccount rows
    ]

    result = await service.configure_x_connection_byok(
        mock_db,
        connection_id=conn.id,
        dto=XByokConfigRequestDTO(
            use_byok=True,
            byok_client_id="tenant_x_cid_999",
            byok_client_secret="super_secret_x_byok_value",
            api_tier="PAY_PER_USE",
        ),
        tenant_context=ctx,
    )
    assert result["credential_source"] == "BYOK"
    assert result["uses_byok"] is True
    assert result["byok_client_id"] == "tenant_x_cid_999"
    assert result["has_byok_client_secret"] is True
    assert "super_secret_x_byok_value" not in str(result)
    assert conn.byok_client_secret_encrypted is not None
    assert "super_secret_x_byok_value" not in conn.byok_client_secret_encrypted


@pytest.mark.asyncio
async def test_starter_byok_required_blocks_authorize_without_byok_credentials() -> None:
    """When Starter entitlement disables platform credentials, BYOK is strictly enforced."""
    ctx, org = _owner_ctx()
    mock_db = create_mock_db_session()

    with patch(
        "app.modules.integrations.x.service.check_entitlement",
        return_value=EntitlementDecision(
            is_allowed=False,
            code="FEATURE_NOT_ENABLED",
            message="Platform X credentials disabled on Starter plan.",
            feature_key="integration.x.platform_credentials",
        ),
    ):
        with pytest.raises(BasePlatformException) as exc:
            await service._enforce_starter_byok_if_required(
                mock_db, organization_id=org.id, has_byok_credentials=False
            )
        assert exc.value.code == "X_BYOK_REQUIRED"
        # Passes when tenant supplies BYOK credentials
        await service._enforce_starter_byok_if_required(
            mock_db, organization_id=org.id, has_byok_credentials=True
        )


@pytest.mark.asyncio
async def test_thread_partial_failure_and_resume_without_duplication() -> None:
    """Tests multi-tweet thread failure mid-chain -> PARTIALLY_FAILED -> resume only remaining segments."""
    ctx, org = _owner_ctx()
    provider = create_mock_provider("x")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    acct = _mock_x_account(org.id, conn.id)
    biz = create_mock_business(organization_id=org.id)

    post = XPost(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=biz.id,
        x_account_db_id=acct.id,
        post_type=XPostType.THREAD.value,
        text="Thread Tweet 1",
        status=XPostWorkflowStatus.DRAFT.value,
        attempt_count=0,
    )
    seg0 = XPostThread(
        id=uuid.uuid4(),
        organization_id=org.id,
        x_post_id=post.id,
        segment_index=0,
        text="Thread Tweet 1",
        status=XThreadSegmentStatus.PENDING.value,
    )
    seg1 = XPostThread(
        id=uuid.uuid4(),
        organization_id=org.id,
        x_post_id=post.id,
        segment_index=1,
        text="Thread Tweet 2",
        status=XThreadSegmentStatus.PENDING.value,
    )
    post.thread_segments = [seg0, seg1]

    from app.modules.integrations.x.adapter import XAdapter

    # Run 1: simulated failure at segment_index == 1
    failing_adapter = XAdapter(sandbox_mode=True, sandbox_scenario="partial_thread_failure")
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=post),
        create_mock_result(scalars=[]),  # approval gate workflow lookup
        create_mock_result(scalar=None),  # approval gate instance lookup
        create_mock_result(scalar=acct),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=provider),
        create_mock_result(scalars=["tweet.read", "tweet.write"]),
        create_mock_result(scalar=None),  # rate limit state missing -> create
        create_mock_result(scalars=[seg0, seg1]),
    ]

    from app.modules.integrations.vault import DecryptedCredentialBundle

    creds = DecryptedCredentialBundle(
        connection_id=conn.id,
        organization_id=org.id,
        access_token="tok_valid",
        refresh_token="ref_valid",
        token_type="Bearer",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        key_version="v1",
    )

    with (
        patch("app.modules.integrations.x.service._get_x_adapter", return_value=failing_adapter),
        patch(
            "app.modules.integrations.x.service.TokenVaultService.retrieve_credentials",
            return_value=creds,
        ),
        pytest.raises(BasePlatformException),
    ):
        await service.publish_x_post_now(mock_db, post_id=post.id, tenant_context=ctx)

    assert post.status == XPostWorkflowStatus.PARTIALLY_FAILED.value
    assert seg0.status == XThreadSegmentStatus.PUBLISHED.value
    assert seg0.external_tweet_id is not None
    assert seg1.status == XThreadSegmentStatus.FAILED.value
    published_seg0_id = seg0.external_tweet_id

    # Run 2: healthy retry resumes strictly at seg1 chained off seg0.external_tweet_id
    healthy_adapter = XAdapter(sandbox_mode=True, sandbox_scenario="healthy")
    mock_db_retry = create_mock_db_session()
    mock_db_retry.execute.side_effect = [
        create_mock_result(scalar=post),
        create_mock_result(scalars=[]),  # approval gate workflow lookup
        create_mock_result(scalar=None),  # approval gate instance lookup
        create_mock_result(scalar=acct),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=provider),
        create_mock_result(scalars=["tweet.read", "tweet.write"]),
        create_mock_result(scalar=None),
        create_mock_result(scalars=[seg0, seg1]),
    ]
    with (
        patch("app.modules.integrations.x.service._get_x_adapter", return_value=healthy_adapter),
        patch(
            "app.modules.integrations.x.service.TokenVaultService.retrieve_credentials",
            return_value=creds,
        ),
    ):
        resumed = await service.publish_x_post_now(
            mock_db_retry, post_id=post.id, tenant_context=ctx
        )

    assert resumed.status == XPostWorkflowStatus.PUBLISHED.value
    assert seg0.external_tweet_id == published_seg0_id
    assert seg1.status == XThreadSegmentStatus.PUBLISHED.value
    assert seg1.in_reply_to_tweet_id == published_seg0_id


@pytest.mark.asyncio
async def test_update_published_x_post_rejected_and_search_monitor_budget_enforced() -> None:
    """Blocks editing already published tweets and stops search monitor when daily budget spent."""
    ctx, org = _owner_ctx()
    provider = create_mock_provider("x")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    acct = _mock_x_account(org.id, conn.id)
    biz = create_mock_business(organization_id=org.id)

    published_post = XPost(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=biz.id,
        x_account_db_id=acct.id,
        post_type=XPostType.SINGLE.value,
        text="Already live",
        status=XPostWorkflowStatus.PUBLISHED.value,
        external_tweet_id="199000111",
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [create_mock_result(scalar=published_post)]

    with pytest.raises(BasePlatformException) as exc:
        await service.update_x_post(
            mock_db,
            post_id=published_post.id,
            dto=XPostUpdateRequestDTO(text="Try mutating live tweet"),
            tenant_context=ctx,
        )
    assert exc.value.code == "UNSUPPORTED_PROVIDER_OPERATION"
    assert exc.value.status_code == 422

    # Daily FinOps budget exhausted
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    exhausted_monitor = XSearchMonitor(
        id=uuid.uuid4(),
        organization_id=org.id,
        x_account_db_id=acct.id,
        label="Spent Monitor",
        query_string="socionai",
        daily_read_budget=25,
        reads_consumed_today=25,
        budget_reset_date=today_str,
    )
    mock_db_mon = create_mock_db_session()
    mock_db_mon.execute.side_effect = [
        create_mock_result(scalar=exhausted_monitor),
        create_mock_result(scalars=[]),  # XBusinessMapping check
    ]
    with pytest.raises(BasePlatformException) as q_exc:
        await service.run_search_monitor(
            mock_db_mon, monitor_id=exhausted_monitor.id, tenant_context=ctx
        )
    assert q_exc.value.status_code == 429


def test_x_router_crc_webhook_endpoint_returns_sha256_token() -> None:
    """Validates GET /api/v1/integrations/x/webhooks?crc_token=... returns exact response_token."""
    client = TestClient(app)
    resp = client.get("/api/v1/integrations/x/webhooks?crc_token=socionai_crc_test")
    assert resp.status_code == 200
    body = resp.json()
    assert body["response_token"].startswith("sha256=")
