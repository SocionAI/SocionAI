# Content Calendar & Omnichannel Publishing Scheduler (Prompt 28)

> **Module Path:** `apps/backend/app/modules/publishing/`  
> **Web UI:** `apps/web-customer/src/components/ContentCalendarPanel.tsx` & `apps/web-customer/src/components/publishing/`  
> **API Prefix:** `/api/v1/publishing`  
> **Migration:** `20261125_0018_publishing_calendar_scheduler_schema.py`  

---

## 1. Documentation Index

| Specification | Scope |
| :--- | :--- |
| [CONTENT_CALENDAR_ARCHITECTURE.md](./CONTENT_CALENDAR_ARCHITECTURE.md) | Month / Week / Day / Agenda views, multi-axis filters, IANA timezones, DST safety |
| [PUBLISHING_SCHEDULER_DESIGN.md](./PUBLISHING_SCHEDULER_DESIGN.md) | Composer, AI Creative Studio reuse, S3 media staging, multi-target execution, reschedule/cancel |
| [QUEUE_WORKERS_AND_RECONCILIATION.md](./QUEUE_WORKERS_AND_RECONCILIATION.md) | Celery Beat 60s sweep, Redis lock, exponential backoff, permanent auth halt, crash reconciliation |
| [PLATFORM_PUBLISHING_CAPABILITIES.md](./PLATFORM_PUBLISHING_CAPABILITIES.md) | Per-channel limits, API capabilities, WhatsApp template gating & honest readiness matrix |
| [API_AND_RBAC_REFERENCE.md](./API_AND_RBAC_REFERENCE.md) | REST endpoints, `Idempotency-Key` headers, RBAC `Permission` matrix, SaaS subscription quotas |
| [ADR-0009](../adr/0009-content-calendar-and-publishing-scheduler.md) | Architectural Decision Record for independent per-target fan-out & adapter reuse |

---

## 2. Capability & Readiness Classification

| Capability Area | Classification | Notes |
| :--- | :--- | :--- |
| **Content Calendar (Month/Week/Day/Agenda)** | *Implemented and tested with mocks* | Backed by PostgreSQL 16 RLS tables + unified legacy channel merge |
| **Timezone & DST Safe Scheduling (`Asia/Kolkata`, IANA)** | *Implemented and tested with mocks* | Spring-forward wall times rejected; fall-back folds disambiguated with warning |
| **GBP / Facebook / Instagram / LinkedIn / X / YouTube / Pinterest Adapters** | *Implemented and tested with mocks* | Reuses verified Prompt 18–23 integrations (`PublishingAdapterRegistry`); live publishing requires verified real-world OAuth credentials per tenant |
| **WhatsApp Business Scheduled Dispatch** | *Implemented and tested with mocks* | Strictly limited to `APPROVED` Meta templates & `OPTED_IN` recipients; unapproved promotional blasts are rejected |
| **Worker Queue, Locks, Retry Backoff & Crash Reconciliation** | *Implemented and tested with mocks* | Redis distributed lock + `FOR UPDATE SKIP LOCKED` + ambiguous state reconciliation |
| **SaaS Quotas & Deduplicated Notifications** | *Implemented and tested with mocks* | `publishing.scheduled.max`, `publishing.posts.monthly`, `publishing.media.mb` |
| **Drag-and-Drop Visual Timeline** | *Not implemented (planned UI refinement)* | Rescheduling is supported cleanly via Event Inspector date/time/timezone picker |
| **Mobile App Calendar/Composer** | *Not implemented* | `apps/mobile/` does not exist in this monorepo (`apps/` contains `backend`, `web-admin`, `web-customer`) |
| **Approval Workflows, Campaigns & Unified Inbox** | *Intentionally excluded* | Explicitly out of scope for Prompt 28 |
