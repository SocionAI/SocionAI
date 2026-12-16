"""Organization-scoped workflow versions, executions and durable step history."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AutomationTenantMixin:
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id"), index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)


def tenant_constraints(table: str) -> tuple:
    return (
        UniqueConstraint("organization_id", "id", name=f"uq_{table}_org_id"),
        CheckConstraint("tenant_id = organization_id", name=f"ck_{table}_tenant"),
        Index(f"ix_{table}_org_created", "organization_id", text("created_at DESC")),
        Index(f"ix_{table}_tenant_created", "tenant_id", text("created_at DESC")),
    )


class AutomationWorkflow(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    __tablename__ = "automation_workflows"
    __table_args__ = (
        *tenant_constraints("automation_workflows"),
        UniqueConstraint("organization_id", "idempotency_key", name="uq_automation_workflows_key"),
    )
    business_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("businesses.id"), index=True)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(String(1000), default="")
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", index=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    active_revision: Mapped[int | None] = mapped_column(Integer)
    draft_graph: Mapped[dict] = mapped_column(JSON)
    next_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128))


from app.modules.automation.sop_models import (  # noqa: E402, F401
    SopBaserowConnection,
    SopImprovementSuggestion,
    SopProcedure,
    SopProcedureStep,
    SopTaskFeedback,
)


class AutomationVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    __tablename__ = "automation_versions"
    __table_args__ = (
        *tenant_constraints("automation_versions"),
        UniqueConstraint(
            "organization_id", "workflow_id", "id", name="uq_automation_version_workflow_id"
        ),
        UniqueConstraint(
            "organization_id", "workflow_id", "revision", name="uq_automation_version_revision"
        ),
        ForeignKeyConstraint(
            ["organization_id", "workflow_id"],
            ["automation_workflows.organization_id", "automation_workflows.id"],
        ),
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    revision: Mapped[int] = mapped_column(Integer)
    graph: Mapped[dict] = mapped_column(JSON)
    published_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id"), index=True
    )


class AutomationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    __tablename__ = "automation_runs"
    __table_args__ = (
        *tenant_constraints("automation_runs"),
        UniqueConstraint(
            "organization_id", "workflow_id", "root_event_id", name="uq_automation_run_root"
        ),
        ForeignKeyConstraint(
            ["organization_id", "workflow_id"],
            ["automation_workflows.organization_id", "automation_workflows.id"],
        ),
        ForeignKeyConstraint(
            ["organization_id", "workflow_id", "version_id"],
            [
                "automation_versions.organization_id",
                "automation_versions.workflow_id",
                "automation_versions.id",
            ],
        ),
        ForeignKeyConstraint(
            ["organization_id", "event_id"], ["domain_events.organization_id", "domain_events.id"]
        ),
        Index("ix_automation_runs_due", "organization_id", "status", "wake_at"),
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    version_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    root_event_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(24), default="QUEUED", index=True)
    cursor: Mapped[str] = mapped_column(String(48))
    wake_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    retry_count: Mapped[int] = mapped_column(Integer, default=0)


class AutomationStep(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    __tablename__ = "automation_steps"
    __table_args__ = (
        *tenant_constraints("automation_steps"),
        UniqueConstraint("organization_id", "run_id", "node_id", name="uq_automation_step_node"),
        ForeignKeyConstraint(
            ["organization_id", "run_id"], ["automation_runs.organization_id", "automation_runs.id"]
        ),
    )
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    node_id: Mapped[str] = mapped_column(String(48))
    node_type: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24), default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    output: Mapped[dict] = mapped_column(JSON, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(64))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AutomationCommand(Base, UUIDPrimaryKeyMixin, TimestampMixin, AutomationTenantMixin):
    """Successful mutation receipts prevent replaying lifecycle and control commands."""

    __tablename__ = "automation_commands"
    __table_args__ = (
        *tenant_constraints("automation_commands"),
        UniqueConstraint("organization_id", "command_key", name="uq_automation_command_key"),
    )
    command_key: Mapped[uuid.UUID] = mapped_column(Uuid)
    request_hash: Mapped[str] = mapped_column(String(64))
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    response: Mapped[dict] = mapped_column(JSON)
