# Prompt 30 Implementation Report — Unified Social Inbox & Customer Engagement Management

## Scope Delivered
- **Provider-Independent Unified Inbox Schema (`20261125_0020_unified_social_inbox_schema.py`):**
  - Added 12 tenant-scoped RLS-enforced tables (`inbox_contacts`, `inbox_sla_policies`, `inbox_conversations`, `inbox_items`, `inbox_labels`, `inbox_conversation_labels`, `inbox_internal_notes`, `inbox_assignment_history`, `inbox_saved_views`, `inbox_saved_replies`, `inbox_ai_drafts`, `inbox_audit_logs`), expanding verified tenant isolation coverage across `144` RLS-protected PostgreSQL tables.
- **Verified Capability Matrix & Non-Simulated Ingestion (`capability_guard.py`, `normalizer.py`):**
  - Enforced real API capabilities across Google Business Profile reviews, Facebook & Instagram comments + App-Review-gated Messenger/IG DMs, LinkedIn comments, X mentions/manual engagement, YouTube comments, and WhatsApp Business 24h Customer Service Window + template gating.
  - Explicitly refuses unsupported operations (`pinterest` sync/messaging, `linkedin`/`youtube` DMs, and Google customer review deletion) with `422 UNSUPPORTED_PROVIDER_OPERATION`.
  - Added real-time projection hooks in `gbp`, `meta` (comments + DMs), `linkedin`, `x`, `youtube`, and `whatsapp` webhook/sync handlers with monotonic `occurred_at` ordering.
- **Internal Collaboration, Business-Hours SLA, AI Assist & Approvals Integration:**
  - `inbox_internal_notes` are strictly excluded from external dispatch and emit deduplicated `PublishingNotification` `@mention` alerts via Prompt 28 infrastructure.
  - `sla.py` evaluates deadlines against `BusinessOperatingHours` and `BusinessSpecialHours`, driving Celery Beat warning & breach escalation alerts (`inbox-sla-escalation-sweep`).
  - `ai_assistant.py` integrates AI Creative Studio with two-phase FinOps accounting (`_reserve_ai_units` / `confirm_usage`) producing strictly human-reviewed `DRAFT_READY` outputs (zero auto-send).
  - Outbound replies enforce `Idempotency-Key`, preserve honest delivery failure diagnostics, and integrate natively with Prompt 29 approvals (`ApprovalTargetType.INBOX_REPLY`).
- **RBAC & Plan Entitlements (`authorization.py`, `seed_default_accounts.py`):**
  - Extended unified `Permission` enum with 9 `inbox:*` permissions (`ROLE_PERMISSIONS` + `BUSINESS_ROLE_PERMISSIONS`) and seeded `inbox.enabled`, `inbox.sla.enabled`, `inbox.ai_assist.enabled`, and `inbox.saved_replies.max` entitlements.
- **Customer Portal 3-Panel Unified Inbox UI (`apps/web-customer/src/components/inbox/`):**
  - Built `UnifiedInboxPanel`, `InboxQueueRail`, `InboxThreadWorkspace`, `InboxContextInspector`, and `ReviewsReputationView` wired into the Customer Portal `"inbox"` tab with queue filters, SLA badges, platform capability matrix drawer, AI Studio Draft drawer, private note composer, approval status markers, saved views/replies, and reputation analytics.

## Verification Results
- **Database Migration & Multi-Tenancy:** Applied Alembic `20261125_0020` cleanly on PostgreSQL 16 and verified `ENABLE + FORCE ROW LEVEL SECURITY` active across all `144` tenant tables.
- **Master Quality Gate (`.\enterprise.ps1 -Action test` & `pnpm build`):** Clean `ruff check` & `ruff format --check`, `442/442` Pytest unit/integration tests, clean `pnpm lint` & `pnpm type-check`, `26/26` Vitest component tests across `14` files (`@socion/ui`: `5`, `web-admin`: `2`, `web-customer`: `19` including `inbox.test.tsx`), clean Next.js `pnpm build`, and `0` `cSpell` issues.
- **Full-Stack Real-Service & Browser E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** `18/18` backend real-service E2E suites passed (`78.907s`, `418` HTTP traces, `22` isolation assertions, `6` infra checks) and `4/4` Playwright Chromium specs passed (`105.77s`, `0` flaky, `26` PNG screenshots including `10i-customer-unified-inbox.png`) with zero console errors.
