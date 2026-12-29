# ADR-0030: Enterprise CRM, Lead Management & Customer Lifecycle Architecture

**Status:** Accepted  
**Date:** 2026-12-02  
**Context:** Prompt 35 requires enterprise CRM capabilities (contacts, companies, leads, scoring, pipelines, activities, timelines, segmentation, consent-gated 1:1 outreach, AI assist, import/export, and analytics) integrated across existing SocionAI modules without duplicating working services.

## Decision

1. **Modular CRM Domain (`apps/backend/app/modules/crm/`):** Add 26 RLS-enforced tables (`20261202_0026`) keyed by `organization_id` with composite `(organization_id, created_at DESC)` indexes and FK B-tree indexes.
2. **Non-Duplicating Cross-Channel Linking:** `CrmContact` references `inbox_contacts` and `whatsapp_contacts` by foreign key; `CrmTimelineService` projects `InboxItem`, `WhatsAppMessage`, and `Campaign` records on read rather than copying message histories. Uncertain Inbox identity matches require explicit `confirmed_match=true` operator confirmation.
3. **Field-Level PII Redaction:** Users without `crm:contacts_pii_view` receive masked email/phone/address fields in API responses and exports.
4. **Honest Provider & Capability Boundaries:** Unsupported external operations (Meta Lead Ads retrieval without approved Leadgen access, Google Calendar sync without an installed Calendar connector, incomplete CAC/attribution data) report explicit availability statuses and `data_limitations` instead of fabricated values.
5. **Reused Infrastructure:** Automation workflows reuse `DomainEvent` + `automation.actions`; communications reuse `EmailService`, `WhatsAppTemplate`, and `PublishingNotification`; exports reuse `analytics.exporters` and private S3 storage (`app/core/storage.py`); AI features reuse `ai_engine.gateway` with `AiUsageRecord` FinOps accounting and mandatory human review.

## Consequences

- Cross-tenant and agency-client boundaries remain enforced at both PostgreSQL RLS and service layers.
- Zero competing workflow, notification, mail, or export engines are introduced.
