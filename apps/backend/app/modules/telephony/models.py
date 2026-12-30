"""SQLAlchemy 2.0 models for Telephony Calls, Agent Presence, DID/IVR & User Groups (RLS)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TelephonyCallLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tenant-isolated call log with recording, AI transcription & sentiment."""

    __tablename__ = "telephony_call_logs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    provider_code: Mapped[str] = mapped_column(String(40), nullable=False, default="sandbox")
    direction: Mapped[str] = mapped_column(String(20), nullable=False, default="OUTBOUND")
    dial_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="MANUAL")
    did_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    caller_number: Mapped[str] = mapped_column(String(40), nullable=False)
    caller_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="COMPLETED", index=True)
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    talktime_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    disposition: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sub_disposition: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recording_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sentiment_label: Mapped[str | None] = mapped_column(String(30), nullable=True)
    sentiment_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentPresenceState(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Real-time agent presence & break/pause audit log (RLS-enforced)."""

    __tablename__ = "agent_presence_states"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ONLINE", index=True)
    reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    vpn_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_answer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acw_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active_call_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class DIDRouteConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """DID Number routing to User Group, IVR, Voicemail, Missed Call, Webhook, or AI Bot."""

    __tablename__ = "did_route_configs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    country_code: Mapped[str] = mapped_column(String(10), nullable=False, default="+91")
    did_number: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    route_type: Mapped[str] = mapped_column(String(30), nullable=False, default="USER_GROUP")
    target_ref: Mapped[str | None] = mapped_column(String(180), nullable=True)
    business_hours: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    sticky_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="LOOSELY_BIND")
    ring_strategy: Mapped[str] = mapped_column(String(30), nullable=False, default="ROUND_ROBIN")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
