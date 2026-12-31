"""Unit, Security, Encryption, Vault Fallback & Migration Tests for Platform Service Setup Hub."""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.authorization import PlatformAdminRole
from app.main import app
from app.modules.integrations import setup_service
from app.modules.integrations.models import (
    PlatformServiceConnectionConfig,
    ProviderOAuthConfig,
)
from app.modules.integrations.services import resolve_connection_oauth_client_pair_with_vault
from app.modules.tenancy.models import MemberRole
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.mark.asyncio
async def test_platform_service_vault_encrypts_secrets_and_never_exposes_plaintext() -> None:
    admin_user = create_mock_user(email="setup.admin@socionai.example.com")
    admin_user.is_platform_admin = True
    admin_user.platform_role = PlatformAdminRole.SUPER_ADMIN.value
    org = create_mock_organization(name="Platform Setup Org")

    db = create_mock_db_session()
    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    raw_secret = "super-secret-meta-client-key-9876"

    saved = await setup_service.upsert_platform_service_connection(
        db,
        service_key="meta_oauth",
        dto=setup_service.PlatformServiceConnectionUpdateRequest(
            mode="LIVE",
            is_enabled=True,
            config_json={
                "client_id": "meta-app-12345",
                "graph_api_version": "v27.0",
                "meta_lead_ads_approved": True,
            },
            primary_secret=raw_secret,
        ),
        actor=admin_user,
    )

    assert saved["has_primary_secret"] is True
    assert saved["primary_secret_hint"] == "****9876"
    assert raw_secret not in str(saved)
    assert saved["config_json"]["meta_lead_ads_approved"] is True

    # Verify stored ORM row encrypted secret decrypts via resolve_connection_oauth_client_pair_with_vault
    added_rows = [
        call.args[0]
        for call in db.add.call_args_list
        if isinstance(call.args[0], PlatformServiceConnectionConfig)
    ]
    assert len(added_rows) == 1
    row = added_rows[0]
    assert row.primary_secret_encrypted is not None
    assert raw_secret not in row.primary_secret_encrypted

    db_resolve = create_mock_db_session()
    db_resolve.execute = AsyncMock(return_value=create_mock_result(scalar=row))
    oauth_cfg = ProviderOAuthConfig(
        id=uuid.uuid4(),
        provider_id=uuid.uuid4(),
        authorize_url="https://www.facebook.com/v27.0/dialog/oauth",
        token_url="https://graph.facebook.com/v27.0/oauth/access_token",
        client_id_env_var="META_APP_ID",
        client_secret_env_var="META_APP_SECRET",
    )
    with (
        patch("app.modules.integrations.services._resolve_oauth_client_pair") as mock_env_pair,
        patch.dict("os.environ", {}, clear=False),
    ):
        from app.core.exceptions import BasePlatformException

        mock_env_pair.side_effect = BasePlatformException(
            message="missing env", code="PROVIDER_CREDENTIALS_NOT_CONFIGURED", status_code=503
        )
        cid, csec, source = await resolve_connection_oauth_client_pair_with_vault(
            db_resolve, oauth_cfg
        )
    assert cid == "meta-app-12345"
    assert csec == raw_secret
    assert source == "PLATFORM_VAULT"
    _ = org


@pytest.mark.asyncio
async def test_platform_service_setup_rbac_and_customer_readiness_routes() -> None:
    admin_user = create_mock_user(email="sec.admin@socionai.example.com")
    admin_user.is_platform_admin = True
    admin_user.platform_role = PlatformAdminRole.OPS_ADMIN.value
    org = create_mock_organization(name="Setup Customer Org")

    db_admin = create_mock_db_session()
    db_admin.execute = AsyncMock(return_value=create_mock_result(scalars=[]))

    with fastapi_dependency_overrides(
        app, user=admin_user, org=org, role=MemberRole.OWNER.value, mock_db=db_admin
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/v1/integrations/admin/service-connections")
            assert resp.status_code == 200
            keys = {item["service_key"] for item in resp.json()["data"]}
            assert {
                "google_oauth",
                "meta_oauth",
                "smtp_email",
                "stripe_billing",
                "google_calendar",
                "twilio_sms",
                "msg91_sms",
                "gemini_ai",
                "openai_ai",
                "anthropic_ai",
                "stability_ai",
                "replicate_ai",
                "apple_signin",
                "s3_storage",
                "twilio_voice",
                "exotel_voice",
                "plivo_voice",
            } <= keys

            test_resp = await client.post(
                "/api/v1/integrations/admin/service-connections/stripe_billing/test"
            )
            assert test_resp.status_code == 200
            assert test_resp.json()["data"]["service_key"] == "stripe_billing"

    # Non-admin customer user denied from admin vault routes
    regular_user = create_mock_user(email="owner@socionai.example.com")
    regular_user.is_platform_admin = False
    db_cust = create_mock_db_session()
    db_cust.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=1),  # businesses
            create_mock_result(scalar=2),  # locations
            create_mock_result(scalar=SimpleNamespace(status="ACTIVE")),  # sub
            create_mock_result(scalar=11),  # providers_total
            create_mock_result(all_items=[]),  # connections
            create_mock_result(scalar=0),  # whatsapp templates
            create_mock_result(scalar=None),  # meta_oauth
            create_mock_result(scalar=None),  # google_calendar
            create_mock_result(scalar=0),  # seo backlinks
            create_mock_result(scalar=2),  # ai providers
            create_mock_result(scalar=None),  # crm settings
        ]
    )

    with fastapi_dependency_overrides(
        app, user=regular_user, org=org, role=MemberRole.OWNER.value, mock_db=db_cust
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            denied = await client.get("/api/v1/integrations/admin/service-connections")
            assert denied.status_code == 403

            readiness = await client.get("/api/v1/integrations/setup-readiness")
            assert readiness.status_code == 200
            data = readiness.json()["data"]
            assert data["businesses_count"] == 1
            assert data["subscription_status"] == "ACTIVE"
            assert data["total_providers_count"] == 11
            assert len(data["steps"]) >= 6


def test_migration_0030_defines_platform_service_configs_and_downgrade() -> None:
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261215_0030_platform_service_connections.py"
    )
    spec = importlib.util.spec_from_file_location("mig_0030", mig_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "20261215_0030"
    assert mod.down_revision == "20261203_0029"
    source = mig_path.read_text(encoding="utf-8")
    assert "platform_service_configs" in source
    assert "DROP TABLE IF EXISTS platform_service_configs" in source
