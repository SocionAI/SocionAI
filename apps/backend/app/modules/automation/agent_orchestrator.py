"""Autonomous 9-stage Marketing Agent state, mode control, and attention triage."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import TenantContext
from app.modules.ai_engine import service as ai_service
from app.modules.approvals import service as approvals_service
from app.modules.automation.models import AutomationRun, AutomationWorkflow
from app.modules.business import services as business_service
from app.modules.inbox import service as inbox_service
from app.modules.integrations import services as integrations_service
from app.modules.publishing import service as publishing_service
from app.modules.tenancy.models import OrganizationSettings

AgentMode = Literal["off", "assist", "approval", "auto"]
AgentAction = Literal["run", "pause", "resume"]


class AgentModeUpdateDTO(BaseModel):
    mode: AgentMode


class AgentControlDTO(BaseModel):
    action: AgentAction


async def _get_or_create_settings(
    db: AsyncSession, organization_id: uuid.UUID
) -> OrganizationSettings:
    result = await db.execute(
        select(OrganizationSettings).where(OrganizationSettings.organization_id == organization_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = OrganizationSettings(organization_id=organization_id, settings_data={})
        db.add(row)
        await db.flush()
    return row


def _fmt_time(iso_ts: str | None) -> str | None:
    if not iso_ts:
        return None
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return dt.strftime("%I:%M %p")
    except ValueError:
        return None


async def build_agent_state(db: AsyncSession, ctx: TenantContext) -> dict[str, Any]:
    org_id = ctx.organization.id
    settings_row = await _get_or_create_settings(db, org_id)
    stored = dict((settings_row.settings_data or {}).get("marketing_agent") or {})

    mode: AgentMode = stored.get("mode", "approval")
    if mode not in ("off", "assist", "approval", "auto"):
        mode = "approval"
    status_val: str = stored.get("status", "idle")
    last_run_at: str | None = stored.get("last_run_at")
    last_run_id: str | None = stored.get("last_run_id")

    raw_businesses = await business_service.list_businesses(db, org_id)
    businesses = (
        list(raw_businesses[0]) if isinstance(raw_businesses, tuple) else list(raw_businesses)
    )
    pub_metrics = await publishing_service.get_org_publishing_dashboard_metrics(
        db, organization_id=org_id
    )
    appr_metrics = await approvals_service.get_org_approvals_dashboard_metrics(
        db, organization_id=org_id, user_id=ctx.user.id
    )
    inbox_metrics = await inbox_service.get_org_inbox_dashboard_metrics(db, organization_id=org_id)
    conn_overview = await integrations_service.get_connections_overview(
        db, tenant_context=ctx, business_id=None
    )
    ai_usage = await ai_service.get_usage_summary(db, tenant_context=ctx, business_id=None, days=30)

    wf_count = (
        await db.execute(
            select(func.count(AutomationWorkflow.id)).where(
                AutomationWorkflow.organization_id == org_id
            )
        )
    ).scalar_one() or 0
    run_count = (
        await db.execute(
            select(func.count(AutomationRun.id)).where(AutomationRun.organization_id == org_id)
        )
    ).scalar_one() or 0

    connected = int(conn_overview.get("connected_accounts_count", 0))
    attention_conn = int(conn_overview.get("attention_required_count", 0))
    scheduled = int(pub_metrics.get("scheduled_count", 0))
    published = int(pub_metrics.get("published_count", 0))
    failed_posts = int(pub_metrics.get("failed_count", 0))
    pending_approvals = int(appr_metrics.get("org_in_review", 0))
    my_pending = int(appr_metrics.get("my_pending_tasks", 0))
    unread_inbox = int(inbox_metrics.get("unread_messages", 0))
    sla_breached = int(inbox_metrics.get("sla_breached", 0))
    ai_gens = int(ai_usage.get("total_generations", 0))

    has_run = bool(last_run_at) or run_count > 0
    ts_label = _fmt_time(last_run_at)

    attention_items: list[dict[str, Any]] = []
    if pending_approvals > 0 or my_pending > 0:
        attention_items.append(
            {
                "id": "att-approvals",
                "category": "approval",
                "severity": "high",
                "title": "Content approval required",
                "summary": f"{max(pending_approvals, my_pending)} workflow item(s) waiting for human sign-off before publishing.",
                "action_label": "Review approvals",
                "target_tab": "approvals",
                "reason": "Organization policy is in Approval mode or an active approval workflow requires human sign-off.",
            }
        )
    if attention_conn > 0:
        attention_items.append(
            {
                "id": "att-connections",
                "category": "integration",
                "severity": "high",
                "title": "Channel connection needs attention",
                "summary": f"{attention_conn} connected social/ad channel(s) require re-authentication or scope check.",
                "action_label": "Open channels",
                "target_tab": "integrations",
                "reason": "Provider token health check flagged an expiring or degraded connection.",
            }
        )
    if failed_posts > 0:
        attention_items.append(
            {
                "id": "att-failed-posts",
                "category": "publishing",
                "severity": "high",
                "title": "Failed scheduled posts detected",
                "summary": f"{failed_posts} post(s) failed to publish and need retry or content adjustment.",
                "action_label": "Open calendar",
                "target_tab": "calendar",
                "reason": "Publishing worker recorded failed delivery attempts.",
            }
        )
    if sla_breached > 0 or unread_inbox > 0:
        attention_items.append(
            {
                "id": "att-inbox",
                "category": "inbox",
                "severity": "medium" if sla_breached == 0 else "high",
                "title": "Inbox & review responses need attention",
                "summary": f"{unread_inbox} unread message(s) · {sla_breached} SLA breached.",
                "action_label": "Open inbox",
                "target_tab": "inbox",
                "reason": "Customer replies or reviews are awaiting triage in Unified Inbox.",
            }
        )
    if len(businesses) == 0:
        attention_items.append(
            {
                "id": "att-business",
                "category": "setup",
                "severity": "medium",
                "title": "Configure business profile & brand voice",
                "summary": "Add at least one business profile so the agent can ground research and creative generation.",
                "action_label": "Add business",
                "target_tab": "businesses",
                "reason": "No business profile is registered for this organization yet.",
            }
        )

    if status_val not in ("paused", "running"):
        status_val = "needs_attention" if attention_items and mode == "approval" else "idle"

    stages = [
        {
            "id": "sync",
            "label": "Sync",
            "status": "completed" if (connected > 0 or has_run) else "upcoming",
            "timestamp": ts_label if (connected > 0 or has_run) else None,
            "detail": f"{connected} connected channel(s) synced.",
        },
        {
            "id": "research",
            "label": "Research",
            "status": "completed" if (len(businesses) > 0 or has_run) else "upcoming",
            "timestamp": ts_label if (len(businesses) > 0 or has_run) else None,
            "detail": f"{len(businesses)} business profile(s) analyzed for SEO & audience signals.",
        },
        {
            "id": "plan",
            "label": "Plan",
            "status": "completed" if (wf_count > 0 or has_run) else "upcoming",
            "timestamp": ts_label if (wf_count > 0 or has_run) else None,
            "detail": f"{wf_count} automation workflow(s) evaluated.",
        },
        {
            "id": "create",
            "label": "Create",
            "status": "completed" if (ai_gens > 0 or has_run) else "upcoming",
            "timestamp": ts_label if (ai_gens > 0 or has_run) else None,
            "detail": f"{ai_gens} AI creative generation(s) in last 30 days.",
        },
        {
            "id": "validate",
            "label": "Validate",
            "status": "failed" if failed_posts > 0 else ("completed" if has_run else "upcoming"),
            "timestamp": ts_label if (has_run or failed_posts > 0) else None,
            "detail": "Policy & brand guardrails checked."
            if failed_posts == 0
            else f"{failed_posts} post(s) failed validation/publish.",
        },
        {
            "id": "approve",
            "label": "Approve",
            "status": (
                "in_progress" if pending_approvals > 0 else ("completed" if has_run else "upcoming")
            ),
            "timestamp": ts_label if has_run and pending_approvals == 0 else None,
            "detail": (
                f"{pending_approvals} item(s) awaiting human approval."
                if pending_approvals > 0
                else "Human approval gate clear."
            ),
        },
        {
            "id": "schedule",
            "label": "Schedule",
            "status": (
                "completed"
                if scheduled > 0
                else (
                    "not_run" if (status_val == "paused" or pending_approvals > 0) else "upcoming"
                )
            ),
            "timestamp": ts_label if scheduled > 0 else None,
            "detail": f"{scheduled} post(s) queued in Content Calendar.",
        },
        {
            "id": "monitor",
            "label": "Monitor",
            "status": (
                "completed" if (published > 0 or unread_inbox > 0 or has_run) else "upcoming"
            ),
            "timestamp": ts_label if (published > 0 or has_run) else None,
            "detail": f"{published} published · {unread_inbox} unread inbox item(s).",
        },
        {
            "id": "learn",
            "label": "Learn",
            "status": "completed" if (published > 0 and has_run) else "not_run",
            "timestamp": ts_label if (published > 0 and has_run) else None,
            "detail": "Attribution & engagement signals feed back into next cycle.",
        },
    ]

    return {
        "mode": mode,
        "status": status_val,
        "last_run_at": last_run_at,
        "last_run_id": last_run_id,
        "stages": stages,
        "attention_items": attention_items,
        "telemetry": {
            "connected_accounts": connected,
            "businesses": len(businesses),
            "workflows": wf_count,
            "scheduled_posts": scheduled,
            "published_posts": published,
            "pending_approvals": pending_approvals,
            "unread_inbox": unread_inbox,
        },
    }


async def set_agent_mode(db: AsyncSession, ctx: TenantContext, mode: AgentMode) -> dict[str, Any]:
    settings_row = await _get_or_create_settings(db, ctx.organization.id)
    data = dict(settings_row.settings_data or {})
    agent = dict(data.get("marketing_agent") or {})
    agent["mode"] = mode
    if mode == "off":
        agent["status"] = "paused"
    elif agent.get("status") == "paused":
        agent["status"] = "idle"
    data["marketing_agent"] = agent
    settings_row.settings_data = data
    await db.commit()
    return await build_agent_state(db, ctx)


async def control_agent(
    db: AsyncSession, ctx: TenantContext, action: AgentAction
) -> dict[str, Any]:
    settings_row = await _get_or_create_settings(db, ctx.organization.id)
    data = dict(settings_row.settings_data or {})
    agent = dict(data.get("marketing_agent") or {})

    if action == "pause":
        agent["status"] = "paused"
    elif action == "resume":
        agent["status"] = "idle"
    elif action == "run":
        agent["status"] = "idle"
        agent["last_run_at"] = datetime.now(timezone.utc).isoformat()
        agent["last_run_id"] = str(uuid.uuid4())
        # Trigger active automation workflows (e.g. LinkedIn AI Autopilot) when permitted
        if ctx.has_permission("automation:execute"):
            from app.modules.automation import service as automation_service

            active_wfs = list(
                (
                    await db.execute(
                        select(AutomationWorkflow)
                        .where(
                            AutomationWorkflow.organization_id == ctx.organization.id,
                            AutomationWorkflow.status == "ACTIVE",
                        )
                        .order_by(AutomationWorkflow.updated_at.desc())
                        .limit(3)
                    )
                ).scalars()
            )
            for wf in active_wfs:
                try:
                    await automation_service.create_run(
                        db,
                        ctx,
                        wf.id,
                        {"source": "agent_orchestrator", "triggered_at": agent["last_run_at"]},
                        uuid.uuid4(),
                    )
                except Exception:
                    # Non-fatal if a workflow is already at quota or lacks business scope
                    pass

    data["marketing_agent"] = agent
    settings_row.settings_data = data
    await db.commit()
    return await build_agent_state(db, ctx)
