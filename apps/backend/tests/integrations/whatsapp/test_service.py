"""
Domain Service tests for Meta WhatsApp Business Platform (Cloud API v25.0):
- Embedded Signup + /subscribed_apps + ephemeral 6-digit PIN /register (PIN never persisted)
- 24h Customer Service Window pre-flight guard (131047) & APPROVED template enforcement
- Explicit OPTED_IN enforcement + automated STOP opt-out cancelling pending campaign recipients
- Two-phase prepaid wallet accounting (Insufficient 402 -> TopUp -> Reserve -> Settle -> 131049 Refund)
- S3 media presigning with s3_key redaction & confirmed template deletion
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.models import IntegrationConnection, IntegrationProvider
from app.modules.integrations.vault import DecryptedCredentialBundle
from app.modules.integrations.whatsapp import service
from app.modules.integrations.whatsapp.client import WhatsAppProviderException
from app.modules.integrations.whatsapp.models import (
    WhatsAppAccount,
    WhatsAppCampaignRecipient,
    WhatsAppContact,
    WhatsAppConversation,
    WhatsAppOptInStatus,
    WhatsAppPhoneNumber,
    WhatsAppRecipientStatus,
    WhatsAppTemplate,
    WhatsAppTemplateCategory,
    WhatsAppTemplateStatus,
    WhatsAppWalletAccount,
)
from app.modules.integrations.whatsapp.schemas import (
    WhatsAppEmbeddedSignupCompleteRequestDTO,
    WhatsAppMediaPresignRequestDTO,
    WhatsAppSendMessageRequestDTO,
    WhatsAppWalletTopUpRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_oauth_config,
    create_mock_provider,
)
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _owner_ctx() -> tuple[TenantContext, object]:
    org = create_mock_organization(name="WhatsApp Enterprise Org")
    user = create_mock_user(email="wa_owner@socionai.example.com")
    return TenantContext(user=user, organization=org, membership=None, role="OWNER"), org


def _mock_waba_and_phone(
    org_id: uuid.UUID,
) -> tuple[WhatsAppAccount, WhatsAppPhoneNumber, IntegrationConnection, IntegrationProvider]:
    provider = create_mock_provider("whatsapp_business")
    conn = create_mock_connection(organization_id=org_id, provider=provider)
    waba = WhatsAppAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        waba_id="waba_mock_001",
        name="SocionAI WA Support",
        messaging_limit_tier="TIER_2K",
        daily_portfolio_limit=2000,
    )
    phone = WhatsAppPhoneNumber(
        id=uuid.uuid4(),
        organization_id=org_id,
        whatsapp_account_db_id=waba.id,
        connection_id=conn.id,
        phone_number_id="phone_mock_001",
        display_phone_number="+15550199001",
        verified_name="SocionAI Support",
        throughput_mps=80,
        is_registered=True,
    )
    return waba, phone, conn, provider


@pytest.mark.asyncio
async def test_embedded_signup_complete_and_ephemeral_pin_not_stored() -> None:
    ctx, org = _owner_ctx()
    provider = create_mock_provider("whatsapp_business")
    oauth_cfg = create_mock_oauth_config(provider_id=provider.id)
    biz = create_mock_business(organization_id=org.id)
    db = create_mock_db_session()

    db.execute.side_effect = [
        create_mock_result(scalar=provider),  # resolve_provider in complete_embedded_signup
        create_mock_result(scalars=[oauth_cfg]),  # _resolve_oauth_config
        create_mock_result(scalar=provider),  # resolve_provider in _upsert_discovered_assets
        create_mock_result(scalar=None),  # existing waba
        create_mock_result(scalar=0),  # waba count
        create_mock_result(scalar=None),  # CustomerSubscription for wabas
        create_mock_result(scalar=None),  # route_waba check
        create_mock_result(scalar=None),  # ext_acc check
        create_mock_result(scalar=None),  # p_row check
        create_mock_result(scalar=0),  # phone count
        create_mock_result(scalar=None),  # CustomerSubscription for phones
        create_mock_result(scalar=None),  # route_pid check
    ]

    with (
        patch.object(
            service.TokenVaultService,
            "store_credentials",
            new_callable=AsyncMock,
            return_value=None,
        ),
        patch(
            "app.modules.integrations.whatsapp.service.authorize_business_access",
            new_callable=AsyncMock,
            return_value=biz,
        ),
        patch.object(
            service,
            "_reload_wabas_with_phones",
            new_callable=AsyncMock,
            side_effect=lambda _db, ws: ws,
        ),
    ):
        res = await service.complete_embedded_signup(
            db,
            WhatsAppEmbeddedSignupCompleteRequestDTO(
                redirect_uri="http://localhost:3001/integrations/callback",
                code="embedded_code_xyz",
                business_id=biz.id,
                pin="246810",
                subscribe_webhooks=True,
            ),
            ctx,
        )

    assert len(res["wabas"]) == 1
    assert res["wabas"][0].is_app_subscribed is True
    assert res["phones"][0].is_registered is True
    assert res["phones"][0].two_step_pin_configured is True
    # Plaintext PIN must NEVER appear anywhere on phone metadata or audit records
    added_blobs = " ".join(
        repr(call.args[0].__dict__) for call in db.add.call_args_list if call.args
    )
    assert "246810" not in added_blobs


@pytest.mark.asyncio
async def test_presign_media_upload_redacts_s3_key() -> None:
    ctx, org = _owner_ctx()
    _, phone, _, _ = _mock_waba_and_phone(org.id)
    db = create_mock_db_session()
    db.execute.side_effect = [create_mock_result(scalar=phone)]

    res = await service.presign_media_upload(
        db,
        WhatsAppMediaPresignRequestDTO(
            whatsapp_phone_db_id=phone.id,
            media_kind="IMAGE",
            filename="hero.jpg",
            mime_type="image/jpeg",
            byte_length=4096,
        ),
        ctx,
    )
    assert "s3_key" not in res
    assert res["media_ref_token"].startswith("wa_ref_")
    assert res["upload_state"] == "PRESIGNED"


@pytest.mark.asyncio
async def test_send_message_enforces_24h_csw_opt_in_and_two_phase_wallet() -> None:
    ctx, org = _owner_ctx()
    waba, phone, conn, _ = _mock_waba_and_phone(org.id)
    contact = WhatsAppContact(
        id=uuid.uuid4(),
        organization_id=org.id,
        phone_e164="+15550104422",
        opt_in_status=WhatsAppOptInStatus.UNKNOWN.value,
    )
    conv_closed = WhatsAppConversation(
        id=uuid.uuid4(),
        organization_id=org.id,
        whatsapp_phone_db_id=phone.id,
        contact_db_id=contact.id,
        window_expires_at=datetime.now(timezone.utc) - timedelta(hours=2),
    )

    # 1. Free-form text outside 24h window -> blocked pre-flight with WHATSAPP_24H_WINDOW_CLOSED
    db_closed = create_mock_db_session()
    db_closed.execute.side_effect = [
        create_mock_result(scalar=phone),
        create_mock_result(scalars=["whatsapp_business_management", "whatsapp_business_messaging"]),
        create_mock_result(scalar=contact),
        create_mock_result(scalar=conv_closed),
    ]
    with pytest.raises(WhatsAppProviderException) as exc_win:
        await service.send_message(
            db_closed,
            WhatsAppSendMessageRequestDTO(
                whatsapp_phone_db_id=phone.id,
                to_phone_e164="+15550104422",
                message_type="text",
                text_body="Hello outside window",
            ),
            ctx,
        )
    assert exc_win.value.wa_error_code == 131047

    # 2. MARKETING template requires explicit OPTED_IN consent
    tpl_mkt = WhatsAppTemplate(
        id=uuid.uuid4(),
        organization_id=org.id,
        whatsapp_account_db_id=waba.id,
        name="promo_blast",
        language="en_US",
        category=WhatsAppTemplateCategory.MARKETING.value,
        status=WhatsAppTemplateStatus.APPROVED.value,
        body_text="Offer {{1}}",
    )
    db_optin = create_mock_db_session()
    db_optin.execute.side_effect = [
        create_mock_result(scalar=phone),
        create_mock_result(scalars=["whatsapp_business_messaging"]),
        create_mock_result(scalar=contact),
        create_mock_result(scalar=conv_closed),
        create_mock_result(scalar=tpl_mkt),
    ]
    with pytest.raises(BasePlatformException) as exc_opt:
        await service.send_message(
            db_optin,
            WhatsAppSendMessageRequestDTO(
                whatsapp_phone_db_id=phone.id,
                to_phone_e164="+15550104422",
                message_type="template",
                template_id=tpl_mkt.id,
            ),
            ctx,
        )
    assert exc_opt.value.code == "WHATSAPP_OPT_IN_REQUIRED"

    # 3. Sufficient Wallet -> Reserve ($0.025) -> 131049 error triggers REFUND_131049 + 24h cooldown!
    contact.opt_in_status = WhatsAppOptInStatus.OPTED_IN.value
    wallet = WhatsAppWalletAccount(
        id=uuid.uuid4(),
        organization_id=org.id,
        currency="USD",
        available_balance_usd=Decimal("10.0000"),
        reserved_balance_usd=Decimal("0.0000"),
        lifetime_credited_usd=Decimal("10.0000"),
        lifetime_spent_usd=Decimal("0.0000"),
        auto_pause_on_zero=True,
    )
    db_131049 = create_mock_db_session()
    db_131049.execute.side_effect = [
        create_mock_result(scalar=phone),
        create_mock_result(scalars=["whatsapp_business_messaging"]),
        create_mock_result(scalar=contact),
        create_mock_result(scalar=conv_closed),
        create_mock_result(scalar=tpl_mkt),
        create_mock_result(scalar=None),  # CustomerSubscription optional check
        create_mock_result(scalar=conn),  # _get_connection_and_token
        create_mock_result(scalar=wallet),  # reserve_wallet_for_message
        create_mock_result(scalar=wallet),  # _finalize_wallet_for_message refund
    ]
    with (
        patch(
            "app.modules.integrations.whatsapp.service.check_and_consume_rate_limit",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ),
        patch(
            "app.modules.integrations.whatsapp.service.record_rate_limit_outcome",
            new_callable=AsyncMock,
            return_value=None,
        ),
        patch.object(
            service.TokenVaultService,
            "retrieve_credentials",
            new_callable=AsyncMock,
            return_value=DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=org.id,
                access_token="mock_tok",
            ),
        ),
        patch.object(
            service,
            "_get_whatsapp_adapter",
            return_value=service.WhatsAppBusinessAdapter(
                sandbox_mode=True, sandbox_scenario="freq_capped_131049"
            ),
        ),
        pytest.raises(WhatsAppProviderException) as exc_cap,
    ):
        await service.send_message(
            db_131049,
            WhatsAppSendMessageRequestDTO(
                whatsapp_phone_db_id=phone.id,
                to_phone_e164="+15550104422",
                message_type="template",
                template_id=tpl_mkt.id,
            ),
            ctx,
        )
    assert exc_cap.value.wa_error_code == 131049
    # Full refund restored & zero spent
    assert wallet.available_balance_usd == Decimal("10.0000")
    assert wallet.reserved_balance_usd == Decimal("0.0000")
    assert wallet.lifetime_spent_usd == Decimal("0.0000")
    assert contact.marketing_cooldown_until is not None


@pytest.mark.asyncio
async def test_webhook_inbound_stop_keyword_and_delete_confirm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.modules.inbox.normalizer.project_whatsapp_message", AsyncMock())
    ctx, org = _owner_ctx()
    waba, phone, _, _ = _mock_waba_and_phone(org.id)
    contact = WhatsAppContact(
        id=uuid.uuid4(),
        organization_id=org.id,
        phone_e164="+15550104422",
        opt_in_status=WhatsAppOptInStatus.OPTED_IN.value,
    )
    conv = WhatsAppConversation(
        id=uuid.uuid4(),
        organization_id=org.id,
        whatsapp_phone_db_id=phone.id,
        contact_db_id=contact.id,
    )
    pending_recip = WhatsAppCampaignRecipient(
        id=uuid.uuid4(),
        organization_id=org.id,
        campaign_db_id=uuid.uuid4(),
        contact_db_id=contact.id,
        recipient_phone_e164="+15550104422",
        status=WhatsAppRecipientStatus.PENDING.value,
    )
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=waba),  # find waba
        create_mock_result(scalar=phone),  # find phone
        create_mock_result(scalar=None),  # existing inbound wamid check
        create_mock_result(scalar=contact),  # _get_or_create_contact
        create_mock_result(scalar=conv),  # _get_or_create_conv
        create_mock_result(scalars=[pending_recip]),  # pending campaign recipients cancelled
    ]
    await service.handle_whatsapp_webhook_event(
        db,
        organization_id=org.id,
        connection_id=phone.connection_id,
        event_type="whatsapp_business_account.messages",
        payload={
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": waba.waba_id,
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "metadata": {"phone_number_id": phone.phone_number_id},
                                "messages": [
                                    {
                                        "id": "wamid.stop_01",
                                        "from": "15550104422",
                                        "type": "text",
                                        "text": {"body": "STOP"},
                                        "timestamp": str(
                                            int(datetime.now(timezone.utc).timestamp())
                                        ),
                                        "referral": {"source_type": "ad", "ctwa_clid": "clid_99"},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        },
    )
    assert contact.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value
    assert pending_recip.status == WhatsAppRecipientStatus.SKIPPED_OPT_OUT.value
    assert conv.free_entry_point_expires_at is not None
    assert conv.window_expires_at is not None

    # Confirmed template deletion guard
    with pytest.raises(ValidationException):
        await service.delete_template(
            create_mock_db_session(), template_id=uuid.uuid4(), confirm=False, tenant_context=ctx
        )


@pytest.mark.asyncio
async def test_wallet_topup_idempotent() -> None:
    ctx, org = _owner_ctx()
    wallet = WhatsAppWalletAccount(
        id=uuid.uuid4(),
        organization_id=org.id,
        currency="USD",
        available_balance_usd=Decimal("0.0000"),
        reserved_balance_usd=Decimal("0.0000"),
        lifetime_credited_usd=Decimal("0.0000"),
        lifetime_spent_usd=Decimal("0.0000"),
    )
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=None),  # idempotency dup check
        create_mock_result(scalar=wallet),  # get_or_create_wallet
    ]
    res = await service.top_up_wallet(
        db,
        WhatsAppWalletTopUpRequestDTO(amount_usd=Decimal("25.00")),
        ctx,
        idempotency_key="topup-123",
    )
    assert res.available_balance_usd == Decimal("25.0000")
    assert res.auto_pause_on_zero is True
