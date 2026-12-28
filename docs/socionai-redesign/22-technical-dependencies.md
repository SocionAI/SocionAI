# 22 — Technical Dependencies & Backend Prerequisites

> **Purpose:** Backend, database, package, and infrastructure prerequisites required to support the redesign blueprint.

---

## 1. Prerequisite Register

| ID | Dependency | Affected Pages / Apps | Current State | Required Action |
|---|---|---|---|---|
| `DEP-001` | **Public Contact / Lead Capture Endpoint** | `CUS-PUB-004` (`/contact`) | Missing (form is client-only stub) | Add `POST /api/v1/public/contact` (rate-limited + Captcha-verified) or wire to CRM/support intake. |
| `DEP-002` | **Partner AI Assistant Endpoint** | `PAR-DASH-001` (`PartnerWorkspaceSuite`) | Missing (returns hardcoded string) | Wire `PartnerWorkspaceSuite` AI tab to `/api/v1/ai/*` with `organizationId` header. |
| `DEP-003` | **Partner White-Label Config APIs** | `PAR-WLBL-001` (`/whitelabel`) | Partial (`/api/v1/platform/whitelabel` exists for Admin; Partner self-serve UI missing) | Expose partner-scoped white-label domain/branding endpoints & custom domain verification. |
| `DEP-004` | **WebAuthn / Passkey Endpoints** | `CUS-AUTH-001`, `PAR-AUTH-001`, `ADM-AUTH-001`, Mobile | Missing (only TOTP MFA + Password + OTP Reset exist) | Add FIDO2/WebAuthn registration & assertion endpoints in `apps/backend/app/modules/identity/`. |
| `DEP-005` | **Mobile Token Refresh, `expo-secure-store` & Push Tokens** | `@socion/mobile-core`, all 6 mobile apps | Missing (`expo-secure-store` installed but unused) | Implement secure token storage, 401 refresh interceptor, `Idempotency-Key`, and device push token registration. |
| `DEP-006` | **Telephony Disposition Wiring** | `CUS-MOB-004` (`SocionMobileTelephonyCard`) | `apps/backend/app/modules/telephony/` exists, but mobile card prop is unwired | Wire `onSubmitDisposition` in `CustomerMobileApp` to `/api/v1/telephony/*`. |
| `DEP-007` | **iOS EAS Project IDs** | `customer-ios-app`, `partner-ios-app`, `admin-ios-app` | `extra.eas.projectId` missing in iOS `app.config.ts` | Register EAS project IDs for all 3 iOS apps. |
| `DEP-008` | **Next.js `middleware.ts` & Cookie Alignment** | `customer-portal`, `partner-portal`, `admin-portal` | No `middleware.ts`; `partner-portal` stores `access_token` in React state | Standardize all 3 portals on `HttpOnly` cookies + `middleware.ts` route protection. |
