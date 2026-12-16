"""SOP, Employee Feedback, Improvement Suggestions, and Baserow Connection models (n8n-8677)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.automation.models import AutomationTenantMixin, tenant_constraints


class SopProcedure(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    """Standard Operating Procedure (SOP) tracked for continuous improvement."""

    __tablename__ = "sop_procedures"
    __table_args__ = (
        *tenant_constraints("sop_procedures"),
        Index("ix_sop_procedures_biz_status", "business_id", "status"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(80), default="Operations")
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", index=True)
    external_baserow_row_id: Mapped[str | None] = mapped_column(String(64), default=None)


class SopProcedureStep(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    """Ordered operational step belonging to an SOP procedure."""

    __tablename__ = "sop_procedure_steps"
    __table_args__ = (
        *tenant_constraints("sop_procedure_steps"),
        Index("ix_sop_steps_proc_order", "procedure_id", "step_order"),
    )

    procedure_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("sop_procedures.id", ondelete="CASCADE"), index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    external_baserow_row_id: Mapped[str | None] = mapped_column(String(64), default=None)


class SopTaskFeedback(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    """Employee feedback captured during daily SOP task execution."""

    __tablename__ = "sop_task_feedback"
    __table_args__ = (
        *tenant_constraints("sop_task_feedback"),
        Index("ix_sop_feedback_biz_proc", "business_id", "processed"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("businesses.id"), index=True)
    procedure_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("sop_procedures.id", ondelete="CASCADE"), index=True
    )
    step_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sop_procedure_steps.id", ondelete="SET NULL"), default=None, index=True
    )
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), default=None, index=True
    )
    employee_name: Mapped[str] = mapped_column(String(120), default="Team Member")
    feedback_text: Mapped[str] = mapped_column(Text)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    external_baserow_row_id: Mapped[str | None] = mapped_column(String(64), default=None)


class SopImprovementSuggestion(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    """AI-generated SOP modification proposal pending manager review."""

    __tablename__ = "sop_improvement_suggestions"
    __table_args__ = (
        *tenant_constraints("sop_improvement_suggestions"),
        Index("ix_sop_suggestions_biz_status", "business_id", "status"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("businesses.id"), index=True)
    procedure_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("sop_procedures.id", ondelete="CASCADE"), index=True
    )
    target_step_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sop_procedure_steps.id", ondelete="SET NULL"), default=None, index=True
    )
    feedback_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sop_task_feedback.id", ondelete="SET NULL"), default=None, index=True
    )
    automation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("automation_runs.id", ondelete="SET NULL"), default=None, index=True
    )
    action_type: Mapped[str] = mapped_column(String(24), default="UPDATE")
    proposed_title: Mapped[str] = mapped_column(String(200))
    proposed_description: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    external_baserow_row_id: Mapped[str | None] = mapped_column(String(64), default=None)


class SopBaserowConnection(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    """Optional external Baserow workspace connection encrypted with AES-256-GCM."""

    __tablename__ = "sop_baserow_connections"
    __table_args__ = (
        *tenant_constraints("sop_baserow_connections"),
        UniqueConstraint("organization_id", "business_id", name="uq_sop_baserow_org_biz"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("businesses.id"), index=True)
    base_url: Mapped[str] = mapped_column(String(500), default="https://api.baserow.io")
    api_token_encrypted: Mapped[str] = mapped_column(Text)
    api_token_hint: Mapped[str] = mapped_column(String(32), default="")
    procedures_table_id: Mapped[str | None] = mapped_column(String(64), default=None)
    steps_table_id: Mapped[str | None] = mapped_column(String(64), default=None)
    tasks_table_id: Mapped[str | None] = mapped_column(String(64), default=None)
    suggestions_table_id: Mapped[str | None] = mapped_column(String(64), default=None)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
