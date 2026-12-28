# Lead Management, Sales Pipelines, Lifecycle & Automation Guide (Prompt 35)

> **Status:** Active (`apps/backend/app/modules/crm/`, Migration `20261202_0026`)  
> **Related Docs:** [ENTERPRISE_CRM_ARCHITECTURE.md](file:///d:/GitHub/rakshakar/SocionAI/docs/crm/ENTERPRISE_CRM_ARCHITECTURE.md) | [ADR-0030](file:///d:/GitHub/rakshakar/SocionAI/docs/adr/0030-enterprise-crm-and-customer-lifecycle.md)

## 1. Lead Acquisition & Honest Provider Boundaries

`apps/backend/app/modules/crm/service.py` captures leads across Website Forms, Landing Pages, Campaigns, Manual Entry, Bulk CSV/XLSX Imports, Unified Social Inbox conversations (`POST /api/v1/crm/inbox/link`), and WhatsApp conversations.

- **Meta Lead Forms (`FACEBOOK_LEAD_FORM`, `INSTAGRAM_LEAD_FORM`):** Supported only when the tenant's Meta integration holds approved Lead Ads access. Absent that tier, source sync reports `REQUIRES_META_LEADS_ACCESS` rather than simulating lead payloads.
- **Google Calendar Activity Sync:** Setting `sync_google_calendar: true` on `POST /api/v1/crm/activities` records `external_calendar_status = NOT_CONNECTED` unless an authorized Google Calendar connector exists, preserving a single calendar integration boundary.

## 2. Lead Qualification, Deterministic Scoring & AI Advisory

- **Deterministic Scoring (`scoring.py`):** Evaluates configured `CrmScoringRule` predicates (`equals`, `not_equals`, `contains`, `exists`, `gte`, `lte`) alongside source quality and profile completeness, clamps the score between `0` and `100`, stores `score_breakdown_json`, and applies configurable tenant thresholds (`default_lead_score_threshold_qualified`, `default_lead_score_threshold_high_priority`).
- **AI Lead Scoring & Assistance (`ai_assist.py`):** Dispatches through `execute_text_with_failover`, records `AiUsageRecord` prompt/completion tokens, sets `is_prediction = True` and `requires_human_review = True`, and never auto-deletes or auto-rejects leads.

## 3. Configurable Sales Pipelines & Opportunity Tracking

- **Kanban & Table Pipelines (`pipeline_service.py`):** Multiple pipelines with ordered `OPEN`, `WON`, and `LOST` stages track expected revenue (`amount_cents * probability / 100`), won revenue, win rate, and immutable stage/amount transitions in `crm_opportunity_stage_history`.
- Moving an opportunity into a `WON` stage automatically advances linked contacts to `CUSTOMER` lifecycle stage with an audit record in `crm_lifecycle_history`.

## 4. Lifecycle Management, Automation Triggers & Permissions Matrix

- **11 Default Stages:** `VISITOR`, `LEAD`, `MARKETING_QUALIFIED_LEAD`, `SALES_QUALIFIED_LEAD`, `OPPORTUNITY`, `CUSTOMER`, `ACTIVE_CUSTOMER`, `REPEAT_CUSTOMER`, `AT_RISK`, `INACTIVE`, `CHURNED`.
- **Celery Sweep (`tasks.py`):** Periodic task `crm-overdue-and-retention-sweep` runs every 300s per active organization with `bind_organization_context`, sends overdue activity notifications (`notify_overdue_activities_for_org`), and marks stale customers `INACTIVE` after `inactive_customer_days`.
- **Marketing Automation Events & Actions (`app/common/events.py`, `app/modules/automation/actions.py`):**
  - Events: `crm.contact.created`, `crm.lead.created`, `crm.lead.qualified`, `crm.lead.score_changed`, `crm.contact.assigned`, `crm.opportunity.created`, `crm.opportunity.stage_changed`, `crm.opportunity.won`, `crm.opportunity.lost`, `crm.customer.converted`, `crm.customer.inactive`.
  - Actions: `crm_assign_lead`, `crm_update_lead_status`, `crm_update_contact_field`, `crm_add_tag`, `crm_remove_tag`, `crm_create_task`, `crm_create_reminder`, `crm_add_to_campaign`, `crm_update_lifecycle_stage`.

### CRM RBAC Permissions Matrix (`apps/backend/app/core/authorization.py`)

| Permission | Owner / Org Admin | Member / Sales | Viewer / Analyst / Collaborator |
| :--- | :---: | :---: | :---: |
| `crm:contacts:read`, `crm:leads:read`, `crm:pipelines:read`, `crm:activities:read`, `crm:segments:read`, `crm:analytics:read` | Yes | Yes | Yes (Analytics/Read-only roles) |
| `crm:contacts:pii_view` | Yes | Yes | **No (masked via `redact_contact_pii`)** |
| `crm:contacts:manage`, `crm:leads:manage`, `crm:pipelines:manage`, `crm:activities:manage` | Yes | Yes | No |
| `crm:contacts:merge`, `crm:comms:send`, `crm:import`, `crm:export`, `crm:settings:manage`, `crm:audit:read` | Yes | Partial (comms/assign policy) | No |
| Platform Admin `/api/v1/crm/admin/overview` | N/A | N/A | Requires `PlatformPermission.ANALYTICS_PLATFORM_VIEW` (zero PII) |
