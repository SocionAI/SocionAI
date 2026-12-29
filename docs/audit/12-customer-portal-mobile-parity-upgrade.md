# 12 — SocionAI Customer Portal, Android & iOS Parity Audit and Upgrade Report

**Scope:** `apps/customer-portal` (`http://localhost:3000/`), `apps/customer-android-app`, `apps/customer-ios-app`, and `packages/mobile-core` (Customer Scope Only; Partner & Admin Portals untouched).

---

## 1. Customer Portal, Android & iOS Audit Summary

### 1.1 Customer Portal (`apps/customer-portal`)
- **Public Routes Audited & Verified:** `/`, `/features` *(added)*, `/solutions` *(added)*, `/pricing`, `/security`, `/about`, `/contact`, `/privacy`, `/terms`, `/refund-policy`, `/data-deletion`, `/acceptable-use`, `/cookies`, `/status`.
- **Authenticated Workspace Audited:** All 31 tabs in `CustomerPortalShell.tsx` (`dashboard`, `agency`, `integrations`, `setup`, `workspace`, `businesses`, `ai_studio`, `ai_assistant`, `calendar`, `approvals`, `inbox`, `gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`, `google_ads`, `google_analytics`, `seo`, `marketing_score`, `analytics`, `billing`, `campaigns`, `crm`, `business_ops`, `telephony`, `white_label`, `automations`, `support`).
- **UI/UX & Brand Fixes Applied:**
  - Added dedicated `/features` and `/solutions` pages using `PublicComplianceLayout` and `SocionAI` design tokens (`#4F46E5` Indigo, `#0D9488` Teal, `#0F172A` Slate, `#F8FAFC` Canvas).
  - Updated `PublicComplianceLayout.tsx` and `PublicMarketingLanding.tsx` header/footer/mobile navigation links to route directly to `/features` and `/solutions`.
  - Replaced legacy `"SocionAI Q4"` default copy in `YouTubePanel.tsx` with `"SocionAI Marketing Automation Launch"`.
  - Fixed React `act(...)` console warnings in `src/__tests__/oauth_popup.test.tsx`.

### 1.2 Customer Android & iOS Apps (`apps/customer-android-app`, `apps/customer-ios-app`, `packages/mobile-core`)
- **Previous State:** Single-screen `<CustomerMobileApp />` wrapper with 5 tabs (`Dashboard`, `Publishing`, `Inbox & CRM`, `Campaigns`, `Security`), raw ISO text input for scheduling, `MobileEndpointCard` count stubs, no offline queue, no light/dark theme tokens, and legacy `socionai-customer` / `#E32200` branding.
- **Upgraded Architecture:**
  - **App Config & Deep Linking:** Updated `app.config.ts` in both Android and iOS to `scheme: "socionai-customer"` and Android adaptive icon `#4F46E5` (preserving `com.socionai.customer` bundle/package ID for EAS continuity). Added Expo Router `_layout.tsx` (`StatusBar` + `Stack`, `gestureEnabled: true` on iOS) and `app/integrations/callback.tsx` for OAuth deep-link return.
  - **Shared Mobile Design System (`packages/mobile-core/src/theme/socionTheme.ts` & `MobileUiPrimitives.tsx`):** Standardized light/dark palette matching Web (`#4F46E5`, `#0D9488`, `#0F172A`, `#F8FAFC`, `#111827`), `44px` minimum touch targets, `accessibilityRole`/`accessibilityLabel`, loading/empty/error/success banners, stat cards, and chip selectors.
  - **Offline Resilience (`packages/mobile-core/src/offlineQueue.ts` & `customerSession.tsx`):** Persistent offline mutation queue with automatic `Idempotency-Key`, retry on `0`/`408`/`5xx` errors, and `Sync Now` banner; deduplicated 401 refresh via `refreshMobileSession`.
  - **Full 5-Tab Customer Mobile Suite (`packages/mobile-core/src/screens/customer/`):**
    1. `CustomerAuthScreen`: Sign In, Register (`STANDARD` / `AGENCY`), Email OTP Password Reset, TOTP MFA, CAPTCHA, and in-app Legal/Support sheet.
    2. `CustomerDashboardScreen`: Organization switcher, offline sync banner, email verification resend, Marketing Score, Connected Channels, Scheduled Posts, Pending Approvals KPIs, and Workspace Readiness.
    3. `CustomerStudioPublishingScreen`: Omnichannel Composer, Media Attachment via S3 Presign (`/api/v1/publishing/media/presign`), Schedule Presets (`1h`, `Tomorrow 09:00 UTC`, `Custom ISO`), Content Calendar/Queue, and AI Creative Studio (`/api/v1/ai/generate`) with "Use in Post Composer" handoff.
    4. `CustomerInboxCrmScreen`: Unified Inbox thread replies, Customer Reviews with `<3-star` manual approval guardrail, CRM Leads create & pipeline stage updates (`NEW` -> `QUALIFIED` -> `CONVERTED`), and Cloud Telephony card.
    5. `CustomerGrowthOpsScreen`: Content Approvals (Approve/Reject + reviewer note), Campaigns list & budgets, Analytics & Marketing Score, and Connected Channels OAuth launcher (`socionai-customer://integrations/callback`).
    6. `CustomerAccountScreen`: User Profile & Light/Dark Theme toggle, Subscription & AI Token Usage (`/api/v1/ai/usage`), Notifications (`/api/v1/publishing/notifications` + Mark All Read), Security (`MobileSecurityPanel`), and Help Desk Support Tickets.

---

## 2. Customer Feature Parity Matrix (Web ↔ Android ↔ iOS)

| Feature | Web | Android | iOS | Backend Dependency | Status |
|---|---|---|---|---|---|
| Public Pages (`/features`, `/solutions`, `/pricing`, `/contact`, Legal) | Implemented and Verified | Implemented but Not Verified (In-App Legal; `tsc` + `expo export` Passed) | Implemented but Not Verified (In-App Legal; `tsc` + `expo export` Passed) | `/api/v1/plans`, `/api/v1/platform/public/contact` | Web Verified / Mobile Bundle Verified |
| Auth, Register, OTP Reset, TOTP MFA, Token Refresh | Implemented and Verified | Implemented but Not Verified (`mobile-core` Vitest + `tsc` + `expo export` Passed) | Implemented but Not Verified (`mobile-core` Vitest + `tsc` + `expo export` Passed) | `/api/v1/auth/*` | Web Verified / Mobile Core Verified |
| Organization Switcher & Profile/Theme | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/auth/me` | Web Verified / Mobile Bundle Verified |
| Dashboard, Readiness & Marketing Score | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/analytics/marketing-score`, `/api/v1/integrations/setup-readiness` | Web Verified / Mobile Bundle Verified |
| AI Creative Studio | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/ai/generate` | Web Verified / Mobile Bundle Verified |
| Publishing, Calendar & Media Presign | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/publishing/posts`, `/api/v1/publishing/media/presign` | Web Verified / Mobile Bundle Verified |
| Content Approvals | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/approvals/tasks`, `/api/v1/approvals/instances/{id}/act` | Web Verified / Mobile Bundle Verified |
| Unified Inbox & `<3-star` Review Guardrail | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/inbox/conversations`, `/api/v1/inbox/reviews` | Web Verified / Mobile Bundle Verified |
| CRM Leads & Pipeline Stages | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/crm/leads` | Web Verified / Mobile Bundle Verified |
| Campaigns & Connected Accounts (OAuth) | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/campaigns`, `/api/v1/integrations/*` | Web Verified / Mobile Bundle Verified |
| Billing, AI Token Usage & Notifications | Implemented and Verified | Implemented but Not Verified (`tsc` + `expo export` Passed) | Implemented but Not Verified (`tsc` + `expo export` Passed) | `/api/v1/ai/usage`, `/api/v1/publishing/notifications` | Web Verified / Mobile Bundle Verified |
| Visual Workflow Graph & Dense SEO Keyword Tables | Implemented and Verified | Not Applicable (Web-Only Intentional) | Not Applicable (Web-Only Intentional) | `/api/v1/automations/*`, `/api/v1/seo/*` | Approved Scope |

---

## 3. Security, Performance & Outstanding Blockers

- **Security:** Mobile tokens stored via `expo-secure-store` (`secureSession.ts`); no hardcoded secrets; automatic 401 refresh; `Idempotency-Key` on all mutating requests; `<3-star` review approval policy enforced on both Web and Mobile.
- **Performance:** Dynamic code-splitting (`next/dynamic`) on all 31 Customer Portal tabs; offline mutation queue on mobile prevents data loss on flaky networks.
- **Host Blockers (Verified):** `eas-cli/28.5.0` (authenticated) and `Android Studio 2026.2.3.7` are installed, but the local Android SDK/emulator images await first-launch Android Studio setup, and macOS Xcode/iOS Simulator are unavailable on this Windows host. Live native Android/iOS runtime verification remains **Blocked** on this host.
- **Live Runtime Verification (`2026-12-26 15:25 IST`):**
  - `marketing_platform_web_customer` & `marketing_platform_backend` rebuilt (`15:25:29` / `15:25:23 +0530 IST`).
  - Live Chromium DOM check on `http://localhost:3000/` & `/pricing`: `HOME_HAS_E2E: false`, `HOME_HAS_STARTER: true`, `HOME_HAS_AGENCY: true`, `HOME_HAS_SIMULATE: true`, `HOME_HAS_CATEGORIZED: true`, `HOME_HAS_SOC2: false`, `HOME_HAS_AUDIT_RBAC: true`, `PRICING_HAS_E2E: false`, `PRICING_HAS_STARTER: true`.


---

## 4. Round 2 Defect Register (`WEB-011`–`WEB-017`) & Verification

| Finding ID | Severity | Affected Platform | Root Cause | Correction Implemented | Test Performed | Actual Result |
|---|---|---|---|---|---|---|
| `WEB-011` | Critical | Web & Backend | `GET /api/v1/plans` returned `E2E_PLAN_*` and `E2E_CUST_*` rows; frontend only filtered `description` | Filtered `~code.ilike("E2E_%")` & `~name.ilike("E2E %")` in `billing/services.py` + defense-in-depth filter in `PublicMarketingLanding.tsx` & `pricing/page.tsx` | Live `GET /api/v1/plans` + Vitest | **Passed** (Only `STARTER_MONTHLY` & `AGENCY_MONTHLY` returned) |
| `WEB-012` | Critical | Web Homepage | Approval demo had `"Approve & Publish"` without explicit simulated disclaimer | Relabeled `"Human Approval Workflow (Simulated Demo)"`, `"Simulate Approve & Queue"`, `"Reset Demo"` | Vitest + Playwright | **Passed** |
| `WEB-013` | High | Android & iOS | Homepage advertised 6 apps without reflecting actual Customer Mobile screens | Updated homepage card to showcase actual 5-tab Customer Mobile suite + verified `2.6 MB` Android & iOS `expo export` bundles | `tsc`, Vitest (`8/8`), `expo export` | **Passed** (Emulator runtime blocked on Windows host) |
| `WEB-014` | High | Web Pricing | `features` returned as array `{ feature_key, allowance }`, parsed as object | Fixed `readFeatureAllowance()` / `readFeature()` + added `trial_days` & total annual payment | Live `/pricing` + Vitest | **Passed** |
| `WEB-015` | High | Web Integrations | Flat `SUPPORTED_PROVIDERS` mixed GA4 with social channels | Categorized into 6 groups (`Social Publishing`, `Business Profile Management`, `Advertising`, `Messaging`, `Analytics & Reporting`, `AI Providers`) with status badges | Vitest + Playwright | **Passed** |
| `WEB-016` | High | Web Partner Link | Partner Portal port needed verification (`3001` vs `3002`) | Verified `docker-compose.yml` (`PARTNER_PORT:-3001:3001`) & `apps/partner-portal/package.json` (`--port 3001`); `:3001` confirmed | Config & Docker inspect | **Passed** |
| `WEB-017` | High | Web Security Copy | `"SOC2-Ready Audit Trail"` lacked external certification evidence | Verified RLS (`FORCE ROW LEVEL SECURITY`), `AESGCM` + `os.urandom(12)`, MFA, SSRF; replaced copy with `"Immutable Audit Trail & RBAC Logging"` | Backend `git grep` + Vitest | **Passed** |

### 4.1 `WEB-014` Pricing & Subscription Alignment Verification (`2026-12-26`)
- **Backend Source Verified (`apps/backend/app/modules/billing/services.py`):** Only `MONTHLY` plans (`STARTER_MONTHLY` `$79.00/mo`, `AGENCY_MONTHLY` `$249.00/mo`, `14d` trial) exist in `GET /api/v1/plans`; checkout charges `plan.price - coupon_discount` (`tax_rate_percent=0.00` in mock), with `7-day` read-only grace period on payment failure and period-end or immediate cancellation.
- **Frontend Fixes (`apps/customer-portal/src/app/pricing/page.tsx`, `PublicMarketingLanding.tsx`, `BillingUsagePanel.tsx`):** Removed fabricated 20% annual discount (`$63`/`$758`/`$2,390`); aligned toggle to Monthly (`$79`/`$249`) vs 12-Month Total (`$948/yr`, `$2,988/yr`); added Enterprise card (`Custom (5,000,000+ tokens/mo)` + `/contact` CTA); fixed `BillingUsagePanel` `success_url`/`cancel_url` from `:3001` to `window.location.origin`; passed `?tab=billing&plan=<code>&cycle=<cycle>` into checkout links.
- **Tests Passed:** `pricing_verification.test.tsx` (`1/1`), full `customer-portal` Vitest (`129/129`), `tsc --noEmit` (`0`), `eslint` (`0`), `cspell` (`0`), live Chromium `/pricing` DOM verification, and `landing-page-cro.spec.ts`.

### 4.2 `WEB-014` Final Discrepancy Closure (`2026-12-26`)
- **Grace Period & Annual Projection Wording:** Replaced `"annual plans include a 7-day grace/pro-rata review window"` with `"A 7-day read-only grace period applies after a failed renewal payment, subject to the applicable subscription terms."` Updated 12-month toggle to clearly state `"12-month cost projection: $948/yr (billed monthly)"` and kept checkout links strictly at `cycle=MONTHLY`.
- **Enterprise Contract Terms:** Relabeled Enterprise comparison column and card as `"Negotiated (Subject to Contract)"` / `"Subject to contract & Sales confirmation"` instead of asserting unconfigured `5M+` self-serve entitlements.
- **Checkout Pre-Selection & Origin Redirects:** `BillingUsagePanel.tsx` reads `?plan=` from `window.location.search`, highlights the pre-selected plan (`data-selected="true"`), and sends `window.location.origin` redirect URLs (`/?tab=billing&checkout=success` / `cancelled`) to `POST /api/v1/subscriptions/checkout`.
- **Verification Status:** `WEB-014` **Implemented and Verified** (`pricing_verification.test.tsx` `2/2`, live Chromium `/pricing` DOM check, `landing-page-cro.spec.ts` `2/2`).

### 4.3 `WEB-014` Customer Product-Scope Correction (`2026-12-26`)
- **Database & Seed (`scripts/seed_default_accounts.py` + live DEV `subscription_plans`):** Repositioned `AGENCY_MONTHLY` display name from `"Partner Agency Pro"` to `"Business Growth Pro"` and description to `"Advanced multi-location business, marketing and team growth tier."`, preserving `code="AGENCY_MONTHLY"` and `plan_type="AGENCY"` for subscription compatibility.
- **Comparison Table & Homepage (`apps/customer-portal/src/app/pricing/page.tsx`, `PublicMarketingLanding.tsx`):** Separated Businesses (`Up to 5` / `Up to 25`) and Branches / Locations (`Up to 15` / `Up to 100`), AI credits (`500,000` / `3,000,000 tokens/mo`), and Integrations (`Up to 10` / `Up to 50`); removed all `"Partner Agency"`, `"Multi-client agency"`, and `"client orgs"` terminology from Customer pricing.
- **Tests:** `pricing_verification.test.tsx`, `public_routes_and_branding.test.tsx`, live Chromium DOM checks on `/pricing` and `/`, and `landing-page-cro.spec.ts` passed.
