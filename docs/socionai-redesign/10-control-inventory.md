# 10 — Interactive Control Inventory & Behavioral Audit

> **Discovery Basis:** `apps/{customer,partner,admin}-portal/src/components/`, `packages/ui/src/`, `packages/mobile-core/src/`.

---

## 1. Key Interactive Controls & Behavioral Matrix

| ID | App / Scope | Page ID | Control Name | Type | Expected Behavior & API Dependency | Validation / Error / Loading / Mobile / A11y Findings |
|---|---|---|---|---|---|---|
| `CTRL-001` | Customer Web | `CUS-PUB-004` | Contact Us Submit Form | Form + Submit | Should submit inquiry to backend support/CRM API. **Currently a stub** (`setSubmitted(true)` only; no API call). | **Missing API integration.** Must wire to backend endpoint + Captcha + RFC 7807 error banner. |
| `CTRL-002` | Customer Web | `CUS-PUB-003` | Monthly / Yearly Billing Toggle | Toggle Switch | Switches `/pricing` card prices and savings badge. | Verified working; defaults to Monthly (recommended: default to Annual per CRO research). |
| `CTRL-003` | Customer Web | `CUS-DASH-001` | Organization Switcher (`customer-org-switcher`) | Select Dropdown | Updates `activeOrgId` in Zustand + `localStorage`, refreshes queries with `X-Organization-ID`. | Verified working; ensure `aria-label` and keyboard navigation on mobile drawer. |
| `CTRL-004` | Customer Web | `CUS-DASH-001` | Global Entity Search | Search Input | Calls `GET /api/v1/platform/search?q=...` with debounce. | Verified; needs keyboard shortcut (`Cmd/Ctrl+K`) command palette UX. |
| `CTRL-005` | Customer Web | `CUS-AUTO-001` | Automation Graph & Literal Editors | Visual Canvas / Editor | Edits workflow nodes/edges; `ConfirmDialog` guards unsaved changes. | Canvas dragging must provide non-drag keyboard/click alternatives (WCAG 2.2 `2.5.7`). |
| `CTRL-006` | Partner Web | `PAR-DASH-001` | `PartnerPortalShell` Top Nav & `AppShell` Nav | Dual Navigation | `AppShell` `onNavigate` sets React `section` state without updating URL; inline `<nav>` uses `<Link>`. | **Duplicated & broken:** Navigating to `/payouts`, `/whitelabel`, etc. still renders all cards. |
| `CTRL-007` | Partner Web | `PAR-WLBL-001` | Partner KYC Verification Form | Select + URL Input + Submit | `POST /api/v1/engagement/partner/verification-docs`. | **A11y & Mobile defect:** Missing `<label>`/`aria-label`; `flex gap-2` lacks `flex-wrap` (overflows `< 375px`). |
| `CTRL-008` | Partner Web | `PAR-BOOK-001` | Staff Availability Form | 4-col Inputs + Submit | `POST /api/v1/engagement/availability`. | **A11y & UX defect:** `startTime`/`endTime` are plain `type="text"` with no `<label>`, `aria-label`, or time picker. |
| `CTRL-009` | Partner Web | `PAR-DASH-001` | `PartnerWorkspaceSuite` AI Prompt | Textarea + Submit | Should call AI assistant endpoint. **Currently returns hardcoded string** (no API call). | **Non-functional stub.** Also `PartnerWorkspaceSuite` queries omit `organizationId`. |
| `CTRL-010` | Admin Web | `ADM-COMP-001` | `ecosystem_governance` Tab / `/compliance` | Nav Tab | Should render `AdminEcosystemGovernancePanel` once. | **Bug:** Renders `AdminEcosystemGovernancePanel` **twice** in `AdminPortalShell.tsx` (lines 324 & 343). |
| `CTRL-011` | Admin Web | `ADM-REL-001` | Production Rollback Trigger | Button + `ConfirmDialog` | `POST /api/v1/platform/rollbacks` requiring confirmation phrase. | Verified safe pattern; keep phrase confirmation + add Passkey step-up. |
| `CTRL-012` | Admin Web | `ADM-INC-001`, `ADM-SUP-001` | Incident / Config Environment Key | Hidden / Hardcoded | `AdminIncidentsAlertsPanel` & `AdminSupportDrConfigPanel` hardcode `environment_key: "DEV"`. | **Defect:** Must use selected environment selector (`DEV`/`QA`/`PROD`) instead of hardcoding `"DEV"`. |
| `CTRL-013` | Mobile (All) | `CUS-MOB-004` | `SocionMobileTelephonyCard` Disposition | Modal + Submit | Records call outcome. **Currently local-only stub** (`onSubmitDisposition` not wired in `CustomerMobileApp`). | **Missing API wiring.** Wire to `/api/v1/telephony/*` or hide until enabled. |
| `CTRL-014` | Mobile (All) | `CUS-MOB-001` | Mobile Auth Session State | `useState` | Holds `access_token` in memory only. | **Missing persistence:** Wire `expo-secure-store` + refresh token interceptor. |
