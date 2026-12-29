"""Pydantic v2 schemas for WhatsApp Phase 2: 24/7 RAG AI Agent, Drip Sequences, and Lead Radar."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WhatsAppPhoneAiConfigUpdateDTO(BaseModel):
    ai_auto_reply_enabled: bool = False
    ai_mode: str = Field(default="DRAFT_ONLY", pattern="^(DRAFT_ONLY|AUTONOMOUS)$")
    ai_knowledge_base_id: uuid.UUID | None = None
    ai_confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    ai_handoff_keywords: list[str] = Field(
        default_factory=lambda: ["agent", "human", "support", "manager"], max_length=25
    )


class WhatsAppPhoneAiConfigDTO(BaseModel):
    phone_db_id: uuid.UUID
    display_phone_number: str
    ai_auto_reply_enabled: bool
    ai_mode: str
    ai_knowledge_base_id: uuid.UUID | None = None
    ai_confidence_threshold: float
    ai_handoff_keywords_json: list[str]


class WhatsAppPhoneAiTestRequestDTO(BaseModel):
    customer_message: str = Field(min_length=1, max_length=2000)


class WhatsAppPhoneAiTestResponseDTO(BaseModel):
    phone_db_id: uuid.UUID
    ai_mode: str
    confidence_score: float
    handoff_required: bool
    handoff_reason: str | None = None
    auto_send_allowed: bool
    suggested_reply: str
    citations: list[dict[str, Any]] = Field(default_factory=list)


class WhatsAppDripStepDTO(BaseModel):
    step_order: int = Field(ge=1, le=20)
    delay_hours: int = Field(ge=0, le=720)
    template_db_id: uuid.UUID
    variables_payload: dict[str, Any] = Field(default_factory=dict)


class WhatsAppDripSequenceCreateDTO(BaseModel):
    whatsapp_phone_db_id: uuid.UUID
    name: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=500)
    stop_on_reply: bool = True
    stop_on_opt_out: bool = True
    steps: list[WhatsAppDripStepDTO] = Field(min_length=1, max_length=10)


class WhatsAppDripSequenceResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    whatsapp_phone_db_id: uuid.UUID
    name: str
    description: str | None = None
    is_active: bool
    stop_on_reply: bool
    stop_on_opt_out: bool
    steps_json: list[dict[str, Any]]
    total_enrolled: int
    total_completed: int
    total_exited_reply: int
    total_exited_opt_out: int
    created_at: datetime


class WhatsAppDripEnrollRequestDTO(BaseModel):
    contact_ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)


class WhatsAppDripEnrollmentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sequence_id: uuid.UUID
    contact_db_id: uuid.UUID
    current_step_index: int
    status: str
    next_run_at: datetime | None = None
    last_sent_at: datetime | None = None
    exit_reason: str | None = None
    created_at: datetime


class WhatsAppDripExecuteSummaryDTO(BaseModel):
    processed: int
    sent: int
    completed: int
    exited_reply: int
    exited_opt_out: int
    failed: int


class WhatsAppLeadRadarItemDTO(BaseModel):
    conversation_id: uuid.UUID
    contact_id: uuid.UUID
    phone_e164: str
    profile_name: str | None = None
    whatsapp_phone_db_id: uuid.UUID
    last_activity_at: datetime
    idle_hours: float
    urgency: str
    window_24h_open: bool
    recommended_action: str
    opt_in_status: str


class WhatsAppLeadRadarResponseDTO(BaseModel):
    idle_hours_threshold: int
    total_cold_chats: int
    warm_count: int
    cooling_count: int
    cold_count: int
    items: list[WhatsAppLeadRadarItemDTO]


class WhatsAppLeadRadarNudgeRequestDTO(BaseModel):
    message_type: str = Field(default="template", pattern="^(text|template)$")
    text_body: str | None = Field(default=None, max_length=4096)
    template_id: uuid.UUID | None = None
    template_variables: dict[str, Any] = Field(default_factory=dict)
