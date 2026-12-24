"""Pydantic v2 Schemas for Phase 4 Engagement, Support, Directory, Partner, Availability & IVR."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SupportTicketCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=3, max_length=200)
    category: str = Field(default="GENERAL", max_length=48)
    priority: str = Field(default="NORMAL", max_length=24)


class SupportTicketResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    subject: str
    category: str
    priority: str
    status: str
    created_at: datetime | None = None


class SupportTicketMessageCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=4000)
    is_internal: bool = False


class SupportTicketMessageResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    body: str
    is_internal: bool
    created_at: datetime | None = None


class KnowledgeBaseCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=200)
    slug: str = Field(min_length=2, max_length=160)
    category: str = Field(default="FAQ", max_length=64)
    content: str = Field(min_length=10, max_length=20000)
    is_published: bool = True


class KnowledgeBaseResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    slug: str
    category: str
    content: str
    is_published: bool


class CustomerHealthScoreUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_email: EmailStr
    score: int = Field(ge=0, le=100)
    risk_tier: str = Field(default="LOW", pattern="^(LOW|MEDIUM|HIGH)$")
    signals_json: dict[str, object] = Field(default_factory=dict)


class CustomerHealthScoreResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_email: str
    score: int
    risk_tier: str
    signals_json: dict[str, object]
    evaluated_at: datetime


class LoyaltyEntryCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_email: EmailStr
    points_delta: int
    reason: str = Field(min_length=2, max_length=200)
    reference_id: str | None = Field(default=None, max_length=120)


class LoyaltyEntryResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_email: str
    points_delta: int
    reason: str
    reference_id: str | None = None


class DirectoryListingUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    directory_key: str = Field(min_length=2, max_length=64)
    business_name: str = Field(min_length=2, max_length=200)
    address_line: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=48)
    website_url: str | None = Field(default=None, max_length=500)


class DirectoryListingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    directory_key: str
    business_name: str
    address_line: str | None = None
    phone: str | None = None
    website_url: str | None = None
    sync_status: str


class PartnerVerificationDocCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_type: str = Field(min_length=2, max_length=64)
    document_url: str = Field(min_length=8, max_length=500)


class PartnerVerificationDocResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    doc_type: str
    document_url: str
    verification_status: str
    reviewer_notes: str | None = None


class PartnerPayoutResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount_usd: float
    currency: str
    payout_status: str
    period_label: str


class StaffAvailabilityCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    staff_name: str = Field(min_length=2, max_length=160)
    day_of_week: int = Field(ge=0, le=6)
    start_time_hhmm: str = Field(pattern="^\\d{2}:\\d{2}$")
    end_time_hhmm: str = Field(pattern="^\\d{2}:\\d{2}$")


class StaffAvailabilityResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    staff_name: str
    day_of_week: int
    start_time_hhmm: str
    end_time_hhmm: str
    is_active: bool


class IvrQueueCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    queue_name: str = Field(min_length=2, max_length=120)
    greeting_prompt: str = Field(min_length=5, max_length=500)
    require_recording_consent: bool = True
    voice_ai_enabled: bool = False


class IvrQueueResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    queue_name: str
    greeting_prompt: str
    require_recording_consent: bool
    voice_ai_enabled: bool
    is_active: bool
