"""Unit tests for Meta WhatsApp Business Platform validators & compliance rules."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.exceptions import ValidationException
from app.modules.integrations.whatsapp.validators import (
    UnsupportedWhatsAppOperationError,
    compute_window_deadlines,
    detect_inbound_consent_keyword,
    estimate_message_cost_usd,
    is_customer_service_window_open,
    mask_sensitive_pin,
    normalize_e164_phone,
    raise_unsupported_whatsapp_operation,
    validate_interactive_payload,
    validate_template_definition,
    validate_two_step_pin,
    validate_whatsapp_media_constraints,
)


def test_normalize_e164_phone_and_reject_invalid() -> None:
    assert normalize_e164_phone("+1 (555) 019-9001") == "+15550199001"
    assert normalize_e164_phone("447911123456") == "+447911123456"
    with pytest.raises(ValidationException):
        normalize_e164_phone("not-a-phone")
    with pytest.raises(ValidationException):
        normalize_e164_phone("+01234567")


def test_validate_two_step_pin_and_masking() -> None:
    assert validate_two_step_pin(" 246810 ") == "246810"
    with pytest.raises(ValidationException):
        validate_two_step_pin("12345")
    with pytest.raises(ValidationException):
        validate_two_step_pin("abcdef")

    masked = mask_sensitive_pin('Payload failed with {"pin": "246810"} token ok', pin="246810")
    assert "246810" not in masked
    assert "******" in masked


def test_validate_whatsapp_media_constraints() -> None:
    assert validate_whatsapp_media_constraints(
        media_kind="image", mime_type="IMAGE/JPEG; charset=binary", byte_length=1024
    ) == ("IMAGE", "image/jpeg")
    assert validate_whatsapp_media_constraints(
        media_kind="sticker", mime_type="image/webp", byte_length=80_000, is_animated_sticker=False
    ) == ("STICKER", "image/webp")
    # Static sticker > 100 KB rejected; animated <= 500 KB allowed
    with pytest.raises(ValidationException):
        validate_whatsapp_media_constraints(
            media_kind="sticker",
            mime_type="image/webp",
            byte_length=200_000,
            is_animated_sticker=False,
        )
    assert validate_whatsapp_media_constraints(
        media_kind="sticker", mime_type="image/webp", byte_length=200_000, is_animated_sticker=True
    ) == ("STICKER", "image/webp")
    # Image > 5 MB rejected
    with pytest.raises(ValidationException):
        validate_whatsapp_media_constraints(
            media_kind="IMAGE", mime_type="image/png", byte_length=6 * 1024 * 1024
        )
    # Invalid MIME rejected
    with pytest.raises(ValidationException):
        validate_whatsapp_media_constraints(
            media_kind="IMAGE", mime_type="image/gif", byte_length=2048
        )


def test_window_deadlines_interactive_templates_and_opt_out() -> None:
    t0 = datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc)
    csw, fep = compute_window_deadlines(t0, has_referral_fep=True)
    assert csw == t0 + timedelta(hours=24)
    assert fep == t0 + timedelta(hours=72)
    assert is_customer_service_window_open(csw, now=t0 + timedelta(hours=23)) is True
    assert is_customer_service_window_open(csw, now=t0 + timedelta(hours=25)) is False

    # Reply button bounds (max 3 buttons, title <= 20 chars)
    valid_btn = {
        "type": "button",
        "body": {"text": "Choose"},
        "action": {
            "buttons": [
                {"type": "reply", "reply": {"id": "1", "title": "Yes"}},
                {"type": "reply", "reply": {"id": "2", "title": "No"}},
            ]
        },
    }
    assert validate_interactive_payload(valid_btn)["type"] == "button"
    with pytest.raises(ValidationException):
        validate_interactive_payload(
            {
                "type": "button",
                "action": {
                    "buttons": [{"reply": {"id": str(i), "title": f"Btn {i}"}} for i in range(4)]
                },
            }
        )
    with pytest.raises(ValidationException):
        validate_interactive_payload(
            {
                "type": "list",
                "action": {
                    "button": "Menu",
                    "sections": [
                        {
                            "title": "S1",
                            "rows": [{"id": str(i), "title": f"Item {i}"} for i in range(11)],
                        }
                    ],
                },
            }
        )

    tpl = validate_template_definition(
        name="Order_Update_Alert",
        language="en_US",
        category="utility",
        body_text="Hi {{1}}, tracking #{{2}} is ready.",
        footer_text="SocionAI",
    )
    assert tpl["name"] == "order_update_alert"
    assert tpl["category"] == "UTILITY"
    assert tpl["variable_names"] == ["1", "2"]

    assert detect_inbound_consent_keyword("STOP") == "OPTED_OUT"
    assert detect_inbound_consent_keyword("unsubscribe!") == "OPTED_OUT"
    assert detect_inbound_consent_keyword("START") == "OPTED_IN"
    assert detect_inbound_consent_keyword("When does my parcel arrive?") is None

    assert estimate_message_cost_usd("SERVICE", within_csw=True) == Decimal("0.000000")
    assert estimate_message_cost_usd("MARKETING", within_free_entry_point=True) == Decimal(
        "0.000000"
    )
    assert estimate_message_cost_usd("MARKETING") > Decimal("0")

    with pytest.raises(UnsupportedWhatsAppOperationError) as exc_info:
        raise_unsupported_whatsapp_operation("accounts.personal_consumer")
    assert exc_info.value.status_code == 422
