# Enterprise CRM, Lead Management & Customer Lifecycle Management (Prompt 35)

**Document ID:** `CRM-ARCH-2026-001`  
**ADR Reference:** [ADR-0030](../adr/0030-enterprise-crm-and-customer-lifecycle.md)  
**Migration:** `20261202_0026_enterprise_crm_schema.py`

---

## 1. Architecture & Reuse Boundaries

`apps/backend/app/modules/crm/` extends the modular monolith without duplicating existing platform services:

- **Tenancy & RBAC:** Enforces `organization_id` + PostgreSQL `ENABLE/FORCE ROW LEVEL SECURITY` across all 26 CRM tables, `authorize_business_access`, `AgencyClientRelationship` (`restricted_business_ids`), and 17 atomic `crm:*` permissions in `app/core/authorization.py` (including field-level `crm:contacts_pii_view` masking).
- **Contacts, Companies & Unified Inbox:** `CrmContact` links optionally to `InboxContact` and `WhatsAppContact` without duplicating social/WhatsApp message ledgers. `/api/v1/crm/inbox/conversations/{id}/context` and `POST /api/v1/crm/inbox/link` enforce explicit operator confirmation (`confirmed_match=true`) when matching uncertain identities (never auto-merged by name).
- **Lead Capture & Honest Provider Capabilities:** Supports Website Forms, Landing Pages, Campaigns, WhatsApp, Social Inbox, Manual, CSV/XLSX Import, and API intake. Meta Lead Ads (`FACEBOOK_LEAD_FORM`, `INSTAGRAM_LEAD_FORM`), `GOOGLE_ADS`, and `GBP` declare explicit capability statuses (`REQUIRES_META_LEADS_ACCESS`, `CONVERSION_ATTRIBUTION_ONLY`, `INTERACTION_ATTRIBUTION_ONLY`) rather than fabricating live lead retrieval.
- **Lead Scoring & AI Assistance:** Deterministic rule/completeness/source/campaign/engagement scoring (`scoring.py`) plus advisory AI scoring (`ai_engine.gateway.execute_text_with_failover` + `AiUsageRecord`) requiring human review (`ai_reviewed_by_user_id`), never auto-rejecting or deleting leads.
- **Sales Pipelines & Opportunities:** Multi-pipeline Kanban + Table management, `business_product_services` line items, immutable `CrmOpportunityStageHistory`, win/loss tracking, and stage conversion summaries.
- **Tasks, Activities & Timeline:** Centralized `CrmActivity` (calls, meetings, emails, WhatsApp, follow-ups, tasks, notes, reminders, custom), overdue alerts via `PublishingNotification`, honest Google Calendar status (`NOT_CONNECTED` / `CONNECTOR_UNAVAILABLE`), and a read-through `CrmTimelineService` projecting CRM, Inbox, WhatsApp, Campaign, and Lifecycle events.
- **Marketing Automation Integration:** Extends `app/common/events.py` (`EVENT_TYPES`, `EVENT_FIELDS`) and `apps/backend/app/modules/automation/` (`crm_assign_lead`, `crm_update_lead_status`, `crm_update_contact_field`, `crm_add_tag`, `crm_remove_tag`, `crm_create_task`, `crm_create_reminder`, `crm_add_to_campaign`, `crm_update_lifecycle_stage`).
- **Consent-Gated 1:1 Communications:** `comms_service.py` enforces `OPTED_IN` consent, `do_not_contact` checks, human approval confirmation (`human_approved=true`), `EmailService` dispatch, and Meta `APPROVED` WhatsApp templates.
- **Import / Export & CRM Analytics:** Pure-Python CSV/XLSX import preview & duplicate-aware execution (`import_export.py`), formula-safe CSV/XLSX exports (`analytics/exporters.py`) stored in private S3 (`app/core/storage.py`) with expiring authenticated downloads, and CRM KPIs exposed at `/api/v1/crm/analytics` and `/api/v1/analytics/crm` with explicit `data_limitations` disclosures.

---

## 2. Database Tables (26 Tenant RLS Tables)

`crm_settings`, `crm_lifecycle_stages`, `crm_tags`, `crm_custom_field_definitions`, `crm_companies`, `crm_contacts`, `crm_contact_tags`, `crm_consent_records`, `crm_lead_sources`, `crm_lead_assignment_rules`, `crm_scoring_rules`, `crm_leads`, `crm_pipelines`, `crm_pipeline_stages`, `crm_opportunities`, `crm_opportunity_products`, `crm_opportunity_stage_history`, `crm_activities`, `crm_segments`, `crm_segment_membership_history`, `crm_lifecycle_history`, `crm_merge_history`, `crm_communication_logs`, `crm_import_jobs`, `crm_export_jobs`, `crm_audit_logs`.

Every table carries `organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`, composite `(organization_id, created_at DESC)` index, FK B-tree indexes, and `ENABLE + FORCE ROW LEVEL SECURITY`.

---

## 3. Cross-Platform UI

- **Shared Contracts:** `packages/ts-types/src/crm.ts`
- **Customer Web (`apps/web-customer`):** `CRM & Leads` tab (`CrmWorkspacePanel.tsx`, `CrmPipelineAndOpsViews.tsx`) + Inbox sidebar (`InboxContextInspector.tsx`)
- **Mobile (`apps/mobile`):** `CRM` bottom tab (`apps/mobile/app/(tabs)/crm.tsx`)
