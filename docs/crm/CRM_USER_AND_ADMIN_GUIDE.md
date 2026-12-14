# Enterprise CRM User, Admin & Testing Guide (Prompt 35)

> **Customer Portal:** `apps/web-customer/src/components/crm/`  
> **Admin Portal:** `apps/web-admin/src/components/AdminCrmPanel.tsx`  
> **Mobile:** `apps/mobile/app/(tabs)/crm.tsx`

## 1. Customer & Agency User Guide

1. Open **Customer & Agency Portal -> CRM & Leads** (`data-testid="customer-nav-crm"`).
2. **Dashboard:** Inspect CRM pipeline KPIs, lead conversion/qualification rates, and explicit `data_limitations` notices (e.g., CAC requires `actual_spend_cents > 0` and converted customers).
3. **Contacts & Companies:** Search, paginate, create/archive contacts (`Contacts` sub-tab), review duplicate suggestions, confirm operator merges (`Merge` requires explicit confirmation dialog), and view **Contact 360 Timeline** aggregating CRM activities, WhatsApp conversations, Inbox messages, campaign touches, and consent changes.
4. **One-to-One Email / WhatsApp Outreach:** Select an opted-in contact, draft copy (optionally using AI Assist with human review), verify approval checkbox (`human_approved`), and dispatch (`comms_service.send_crm_communication` blocks opted-out contacts and unapproved WhatsApp templates).
5. **Leads & Pipelines:** Capture leads, evaluate deterministic or AI advisory scores (`ai-score`), convert leads into opportunities, and drag/move deals across Kanban or table pipeline views.
6. **Activities, Segments, Import/Export & Settings:** Manage due/overdue tasks, run dynamic/static segment recalculations, preview/execute CSV or XLSX imports (`POST /api/v1/crm/imports/preview` -> `execute`), generate private S3 downloads, and configure scoring rules and AI capability toggles.
7. **Unified Social Inbox Linking:** Inside Unified Inbox, use `InboxContextInspector` to inspect linked CRM contacts/deals or link/create a lead with explicit manual confirmation.

## 2. Platform Admin Governance Guide

1. Sign in to `apps/web-admin` as a platform administrator holding `ANALYTICS_PLATFORM_VIEW`.
2. Navigate to **CRM Governance** (`data-testid="admin-nav-crm_governance"`).
3. `AdminCrmPanel` queries `GET /api/v1/crm/admin/overview`, which iterates non-deleted organizations with `bind_organization_context` to respect `FORCE ROW LEVEL SECURITY` and returns **only aggregate non-PII counts** (CRM-enabled orgs, contacts, leads, qualified/converted counts, opportunities, won deals, active pipelines/segments, and bulk import/export totals).

## 3. CRM Verification & Testing Guide

- **Backend Unit, RBAC, Consent, Import/Export, AI FinOps & Migration Static RLS:**
  ```powershell
  .local\venv-latest\Scripts\python.exe -m pytest apps/backend/tests/crm -v
  ```
- **Frontend Unit/Component Suites:**
  ```powershell
  pnpm --dir apps/web-customer exec vitest run src/__tests__/crm_workspace.test.tsx src/__tests__/inbox.test.tsx
  pnpm --dir apps/web-admin exec vitest run src/__tests__/admin_crm.test.tsx
  pnpm --dir apps/mobile exec vitest run src/__tests__/crm_mobile.test.ts
  ```
- **Real-Service Backend E2E & Playwright Specs (requires live DEV Compose stack):**
  ```powershell
  .local\venv-latest\Scripts\python.exe -m pytest apps/backend/tests/e2e/test_e2e_crm.py -v
  pnpm exec playwright test tests/e2e/playwright/crm.spec.ts
  ```
