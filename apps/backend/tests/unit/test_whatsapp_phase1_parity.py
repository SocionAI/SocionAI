"""Unit tests for WhatsApp & Inbox Phase 1 parity features."""

from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import ValidationException
from app.modules.inbox.schemas import InboxConversationStatusUpdateDTO, InboxSavedReplyUpdateDTO
from app.modules.integrations.whatsapp.bulk_helpers import (
    build_csv_bytes,
    build_official_groups_eligibility,
    parse_campaign_recipients,
    sanitize_csv_cell,
    validate_campaign_pacing,
)
from app.modules.integrations.whatsapp.schemas import (
    WhatsAppCampaignCreateRequestDTO,
    WhatsAppCampaignParseRecipientsRequestDTO,
    WhatsAppContactOptStatusUpdateDTO,
)


def test_parse_csv_recipients_with_custom_variables_and_dedup() -> None:
    csv_text = (
        "phone,name,order_id\n"
        "+15550101111,Alice,ORD-101\n"
        "+15550101111,Alice Dup,ORD-102\n"
        "bad-phone,Broken,ORD-103\n"
        "+15550102222,Bob,ORD-104\n"
    )
    res = parse_campaign_recipients(
        WhatsAppCampaignParseRecipientsRequestDTO(source_format="CSV", content_text=csv_text)
    )
    assert res.total_rows == 4
    assert res.valid_count == 2
    assert res.duplicate_count == 1
    assert res.invalid_count == 1
    assert res.rows[0].phone_e164 == "+15550101111"
    assert res.rows[0].profile_name == "Alice"
    assert res.rows[0].variables["order_id"] == "ORD-101"
    assert res.rows[0].variables["name"] == "Alice"


def test_parse_pasted_recipients_without_header() -> None:
    pasted = "+15550103333,Carol,VIP\n+15550104444,Dave,STD"
    res = parse_campaign_recipients(
        WhatsAppCampaignParseRecipientsRequestDTO(source_format="PASTE", content_text=pasted)
    )
    assert res.valid_count == 2
    assert res.rows[0].profile_name == "Carol"
    assert res.rows[1].phone_e164 == "+15550104444"


def test_csv_export_neutralizes_formula_injection() -> None:
    assert sanitize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert sanitize_csv_cell("+15550101111") == "'+15550101111"
    assert sanitize_csv_cell("SafeText") == "SafeText"
    raw = build_csv_bytes(["phone", "note"], [["+15550101111", "=SUM(A1:A2)"]]).decode("utf-8")
    assert "'+15550101111" in raw
    assert "'=SUM(A1:A2)" in raw


def test_official_groups_api_eligibility_gate() -> None:
    eligibility_off = build_official_groups_eligibility(enabled=False)
    assert eligibility_off.enabled is False
    assert eligibility_off.consumer_group_scraping_allowed is False
    assert eligibility_off.max_participants_per_group == 8
    assert eligibility_off.max_groups_per_phone == 10000
    assert "group_lifecycle_update" in eligibility_off.required_webhook_fields

    eligibility_on = build_official_groups_eligibility(enabled=True)
    assert eligibility_on.enabled is True
    assert eligibility_on.consumer_group_scraping_allowed is False


def test_campaign_pacing_validation_rejects_inverted_delays() -> None:
    validate_campaign_pacing(2, 10)
    with pytest.raises(ValidationException):
        validate_campaign_pacing(15, 5)


def test_phase1_dto_contracts() -> None:
    camp = WhatsAppCampaignCreateRequestDTO(
        whatsapp_phone_db_id=uuid.uuid4(),
        template_db_id=uuid.uuid4(),
        name="Spring Promo",
        recipient_rows=[
            {"phone_e164": "+15550105555", "profile_name": "Eve", "variables": {"1": "Eve"}}
        ],
        min_delay_seconds=3,
        max_delay_seconds=10,
        batch_size=25,
        batch_break_seconds=45,
        daily_send_cap=250,
        warmup_enabled=True,
        auto_pause_on_quality_drop=True,
    )
    assert camp.daily_send_cap == 250
    assert camp.warmup_enabled is True

    opt = WhatsAppContactOptStatusUpdateDTO(opt_in_status="OPTED_OUT", reason="MANUAL_DND")
    assert opt.opt_in_status == "OPTED_OUT"

    pin = InboxConversationStatusUpdateDTO(is_pinned=True)
    assert pin.is_pinned is True

    qr = InboxSavedReplyUpdateDTO(title="Pricing Reply", shortcut="pricing")
    assert qr.shortcut == "pricing"
