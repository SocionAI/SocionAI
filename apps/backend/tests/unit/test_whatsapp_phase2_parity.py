"""Unit tests for WhatsApp Phase 2: 24/7 RAG AI handoff, Drip DTOs, Lead Radar urgency."""

from __future__ import annotations

import uuid

from app.modules.inbox.schemas import InboxConversationStatusUpdateDTO
from app.modules.integrations.whatsapp.phase2_schemas import (
    WhatsAppDripSequenceCreateDTO,
    WhatsAppLeadRadarNudgeRequestDTO,
    WhatsAppPhoneAiConfigUpdateDTO,
)
from app.modules.integrations.whatsapp.phase2_service import (
    classify_lead_radar_urgency,
    evaluate_ai_handoff,
)


def test_ai_handoff_keyword_and_confidence() -> None:
    handoff, reason = evaluate_ai_handoff(
        "I want to speak with a human agent please",
        handoff_keywords=["agent", "human"],
        top_confidence=0.95,
        confidence_threshold=0.7,
    )
    assert handoff is True
    assert reason == "HANDOFF_KEYWORD_MATCH:agent"

    handoff_low, low_reason = evaluate_ai_handoff(
        "Where is my shipment?",
        handoff_keywords=["agent"],
        top_confidence=0.45,
        confidence_threshold=0.7,
    )
    assert handoff_low is True
    assert low_reason is not None and low_reason.startswith("LOW_CONFIDENCE:")

    handoff_ok, ok_reason = evaluate_ai_handoff(
        "What are your hours?",
        handoff_keywords=["agent"],
        top_confidence=0.88,
        confidence_threshold=0.7,
    )
    assert handoff_ok is False
    assert ok_reason is None


def test_lead_radar_urgency_classification() -> None:
    assert classify_lead_radar_urgency(12.0) == "WARM"
    assert classify_lead_radar_urgency(36.0) == "COOLING"
    assert classify_lead_radar_urgency(72.5) == "COLD"


def test_phase2_dto_contracts() -> None:
    ai_cfg = WhatsAppPhoneAiConfigUpdateDTO(
        ai_auto_reply_enabled=True,
        ai_mode="AUTONOMOUS",
        ai_knowledge_base_id=uuid.uuid4(),
        ai_confidence_threshold=0.75,
    )
    assert ai_cfg.ai_mode == "AUTONOMOUS"

    drip = WhatsAppDripSequenceCreateDTO(
        whatsapp_phone_db_id=uuid.uuid4(),
        name="3-Day Recovery",
        steps=[
            {"step_order": 1, "delay_hours": 24, "template_db_id": uuid.uuid4()},
            {"step_order": 2, "delay_hours": 72, "template_db_id": uuid.uuid4()},
        ],
    )
    assert len(drip.steps) == 2

    nudge = WhatsAppLeadRadarNudgeRequestDTO(message_type="text", text_body="Checking in!")
    assert nudge.message_type == "text"

    tr = InboxConversationStatusUpdateDTO(
        auto_translate_enabled=True, customer_language="es", agent_language="en"
    )
    assert tr.auto_translate_enabled is True
    assert tr.customer_language == "es"
