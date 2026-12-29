# 19 — Page-by-Page Redesign Plan & Matrix

> **Scope:** Summarizes current experience, customer perspective, recommended redesign, research alignment, technical dependencies, and business impact across every page group. Individual page approvals happen one-by-one during execution.

---

## 1. Master Page Redesign Matrix

| Page ID(s) | App | Current Experience | Key Problems | Recommended Redesign | Shared Components | Mobile Impact | Priority |
|---|---|---|---|---|---|---|---|
| `CUS-PUB-001` | Customer Web | Landing with hero, hardcoded `"Acme Retail Group"` preview, pricing, footer | Fake sample metrics, no dedicated feature/integration depth, inconsistent brand copy | Conversion-focused hero, authentic product walkthrough, trust/security badges, clear ICP segmentation | `PublicHeader`, `PulseCard`, `PublicFooter` | Sticky CTA, single-col cards | **P0** |
| `CUS-PUB-003` | Customer Web | `/pricing` with live `/api/v1/plans` + static comparison matrix | Monthly default, fallback hardcoded limits, encoding artifacts (`<3â˜…`) | Stripe/Linear pattern: 3–4 concise cards (Annual default, "Save 20%"), unit clarity, plan-backed comparison matrix | `PulseCard`, `StatusBadge` | Vertical plan cards + sticky CTA | **P0** |
| `CUS-PUB-004` | Customer Web | `/contact` form with client-only `submitted` state | **Stub:** submits nowhere; `.example.com` email | Wire to backend support/CRM API + `Captcha` + real business identity | `FormErrorBanner`, `Captcha` | Touch-friendly single-col form | **P0** |
| `CUS-AUTH-001`, `PAR-AUTH-001`, `ADM-AUTH-001` | All 3 Web | 3 separate auth gates; password-first + MFA + Captcha | Duplicated code, no Passkey/WebAuthn conditional UI | Unified `<AuthGate />` in `@socion/ui` with Passkey-first login, post-login passkey prompt, intent routing | `AuthGate`, `Captcha`, `FormErrorBanner` | Biometric / Passkey parity | **P0** |
| `CUS-DASH-001` | Customer Web | `CustomerDashboardPanel` / `AgencyDashboardPanel` inside 30-tab shell | Cluttered 30-tab sidebar, no guided onboarding checklist | Intent-routed onboarding checklist + KPI cards + `Cmd+K` palette + grouped 6-domain nav | `AppShell`, `KpiStatCard`, `AnalyticsCharts` | Native bottom tabs + KPI cards | **P1** |
| `CUS-PUBL-001`, `CUS-INBX-001`, `CUS-APPR-001`, `CUS-CRM-001`, `CUS-CAMP-001` | Customer Web | Functional panels with `"SocionAI"` copy & mixed local patterns | Brand drift (`SocionAI`), mobile drawer/table ergonomics | Clean SocionAI copy, unified `DataTable` + `FilterBar` + slide-over drawers | `DataTable`, `FilterBar`, `Pagination`, `ConfirmDialog` | **High:** Build full mobile parity for Approvals, Inbox replies, Publishing | **P1** |
| `CUS-CREA-001`, `CUS-SEO-001`, `CUS-ANLY-001`, `CUS-AUTO-001`, `CUS-BILL-001`, `CUS-SET-001` | Customer Web | Deep domain workspaces | `AutomationGraphEditor` drag-only risk; `"SocionAI"` SEO copy | WCAG 2.2 `2.5.7` keyboard/click node controls, live AI token usage meter, Stripe Checkout | `DataTable`, `AnalyticsCharts`, `ConfirmDialog` | Keep Graph Editor & deep SEO `Web-Only`; add mobile run monitor & billing view | **P2** |
| `PAR-DASH-001`, `PAR-CUST-001`, `PAR-WLBL-001`, `PAR-BOOK-001`, `PAR-PAY-001`, `PAR-SET-001` | Partner Web | All 6 routes render identical monolithic `PartnerPortalShell`; `/whitelabel` missing | **Broken section routing**, missing white-label UI, stub AI tab, missing `aria-label`s, legacy `#FAF8F5` colors | True Next.js route isolation per section, real White-Label domain/brand config, `DataTable` for clients & payouts, S3 KYC upload | `AppShell`, `DataTable`, `FilterBar`, `Pagination` | Full mobile parity for KYC camera upload, Bookings, Payouts | **P1** |
| `PAR-PUB-001..006`, `ADM-PUB-001..006` | Partner & Admin Web | 1-paragraph static stubs; static `/status`; `.example.com` emails | Unprofessional stubs, fake "operational" status | Shared `<PublicComplianceLayout />`, live `/status` health fetch, real Partner tier matrix on `/pricing` | `PublicComplianceLayout`, `PublicHeader` | Responsive footer & header | **P1** |
| `ADM-COMP-001` (`/compliance`) | Admin Web | Renders `AdminEcosystemGovernancePanel` **twice** | **Critical duplicate render bug** + duplicate Role Simulator | Remove duplicate branch in `AdminPortalShell.tsx`; consolidate Role Simulator | `AppShell`, `DataTable` | Keep GDPR export + audit summary on mobile | **P0** |
| `ADM-DASH-001`..`ADM-TAX-001` | Admin Web | 23 unique panels, some mixing `#26201A` dark colors & hardcoded `"DEV"` | Environment hardcoding (`DEV` in Incidents/Configs), 24-item nav crowding | Unified high-density `@socion/ui` tokens, explicit env selector, grouped Admin sidebar | `AppShell`, `DataTable`, `FilterBar`, `ConfirmDialog` | Incident triage & promotion approval on Admin Mobile | **P2** |

---

## 2. Implementation Progress Tracker (Updated December 26, 2026)

| Stage | Target ID(s) | Summary of Implemented Changes | Status |
|---|---|---|---|
| **Stage 1** | `PKG-001` (`@socion/ui`) | Standardized 3-tier `brandTokens.ts` & `theme.css` on SocionAI palette; removed legacy `#FAF8F5`/`#181410`/`#26201A`/`#FF9408` overrides across 91 files. | **Completed** |
| **Stage 1** | `COMP-LOC-001`, `COMP-LOC-004` | Consolidated `<PublicComplianceLayout />` and `<AuthGate />` into `@socion/ui` and migrated `customer-portal`, `partner-portal`, and `admin-portal`. | **Completed** |
| **Stage 1** | `COMP-UI-003` (`DataTable`) | Upgraded `DataTable` with automatic `< md` touch-friendly mobile card-stacking, selection, and keyboard row click. | **Completed** |
| **Stage 2** | `ADM-COMP-001` (`/compliance`) | Removed duplicate `ecosystem_governance` tab and double render of `AdminEcosystemGovernancePanel` in `AdminPortalShell.tsx`. | **Completed** |
| **Stage 2** | `CUS-PUB-004` (`/contact`) | Added `POST /api/v1/platform/public/contact` and wired `customer-portal` `/contact` form with `Idempotency-Key` & `EmailService`. | **Completed** |
| **Stage 2** | `PAR-PUB-006`, `ADM-PUB-*`, `CUS-LEG-006` | Wired Partner & Admin `/status` pages to live `/api/v1/platform/status`; replaced `.example.com` emails with `@socionai.com`. | **Completed** |
| **Stage 3** | `CUS-PUB-001` (`/`), `CUS-PUB-003` (`/pricing`) | Removed hardcoded `"Acme Retail Group"` / `88/100` preview metrics; defaulted Annual billing; rendered live plan-backed comparison via `DataTable`. | **Completed** |
| **Stage 2/4** | `CUS-*` (14 panels) | Replaced customer-facing `"SocionAI"` copy across 14 `customer-portal` channel/workspace panels with **SocionAI** (`DEC-001`). | **Completed** |
| **Stage 6** | `PAR-DASH-001`..`PAR-SET-001` | Isolated all 6 Partner routes in `PartnerPortalShell.tsx`, adopted `DataTable` + `@socion/ts-types`, added `<label>`s & `flex-wrap`. | **Completed** |
| **Stage 5/7** | `PKG-004` (`@socion/mobile-core`) | Wired `expo-secure-store` session persistence (`secureSession.ts`), 401 refresh interceptor, and `Idempotency-Key` headers. | **Completed** |
| **Stage 5** | `CUS-MOB-003..005` | Upgraded Customer Mobile Publishing (platform + schedule), Inbox (live `/conversations` + reply), and Approvals (approve/reject). | **Completed** |
| **Stage 8** | `ADM-INC-001`, `ADM-SUP-001` | Replaced hardcoded `"DEV"` `environment_key` in `AdminIncidentsAlertsPanel.tsx` and `AdminSupportDrConfigPanel.tsx` with `DEV`/`QA`/`PROD` selectors. | **Completed** |
