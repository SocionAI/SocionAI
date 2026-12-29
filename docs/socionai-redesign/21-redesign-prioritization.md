# 21 — Redesign Prioritization & Phased Implementation Roadmap

> **Rule:** Do not redesign all applications simultaneously. Execute sequentially with user approval per stage/page.

---

## 1. Phased Rollout Table

| Stage | Application / Scope | Target Pages / Components | Priority | Dependencies | Relative Complexity | Reason |
|---|---|---|---|---|---|---|
| **Stage 1: Foundation** | `@socion/ui`, `@socion/ts-types` | Brand resolution (`DEC-001`), 3-tier tokens, `PublicComplianceLayout`, `AuthGate`, `DataTable` mobile cards, `AppShell` nav | **P0** | Owner brand decision (`DEC-001`) | **High** | Prevents 3x rework across Customer, Partner, and Admin portals. |
| **Stage 2: Critical Bug & Trust Fixes** | Customer, Partner, Admin Web | Fix `ADM-COMP-001` double render, wire `CUS-PUB-004` (`/contact`), fix `/status` & `.example.com` emails, remove `"SocionAI"` strings | **P0** | Stage 1 tokens/layouts | **Medium** | Immediate credibility, legal, and payment-readiness blockers. |
| **Stage 3: Customer Public Site** | `customer-portal` | `CUS-PUB-001` (`/`), `CUS-PUB-003` (`/pricing`), new `/features`, `/solutions`, `/integrations`, `/help`, Stripe Checkout flow | **P0** | Stage 1 + Legal/Entity details (`DEC-002`) | **High** | Primary revenue & customer acquisition engine. |
| **Stage 4: Customer Portal** | `customer-portal` | Route-split `CustomerPortalShell`, `CUS-DASH-001` onboarding, `CUS-PUBL-001`, `CUS-INBX-001`, `CUS-APPR-001`, `CUS-CRM-001`, `CUS-CREA-001`, `CUS-SEO-001`, `CUS-AUTO-001`, `CUS-BILL-001` | **P1** | Stage 1 + Passkey backend (`DEP-001`) | **Very High** | Core daily product experience & retention. |
| **Stage 5: Customer Mobile** | `customer-{android,ios}-app`, `@socion/mobile-core` | Multi-screen Expo Router, `expo-secure-store`, Approvals, Inbox replies, Publishing w/ media upload, Push notifications | **P1** | Stage 4 APIs + S3 presign | **High** | Closes critical mobile parity gaps (`CUS-MOB-003..005`). |
| **Stage 6: Partner Portal** | `partner-portal` | Isolate `/customers`, `/whitelabel`, `/bookings`, `/payouts`, `/settings/security`; build White-Label UI; adopt `DataTable` & `@socion/ts-types` | **P1** | Stage 1 + White-label APIs | **High** | Fixes broken section routing & unlocks agency tier. |
| **Stage 7: Partner Mobile** | `partner-{android,ios}-app` | Camera/doc KYC upload, Bookings picker, Payout ledger | **P2** | Stage 6 | **Medium** | Brings agency mobile ops to parity. |
| **Stage 8: Admin Portal & Mobile** | `admin-portal`, `admin-{android,ios}-app` | Fix env hardcoding (`DEV`), consolidate Role Simulator, compact `DataTable`s, mobile incident triage & promotion approvals | **P2** | Stage 1 | **Medium–High** | Improves operator efficiency & security. |
| **Stage 9: Cross-Platform QA** | All Apps | WCAG 2.2 AA audit, Playwright responsive matrix, Pytest/Vitest regression, `cspell` | **P0 (Gate)** | Stages 1–8 | **Medium** | Mandatory DoD gate before release. |
