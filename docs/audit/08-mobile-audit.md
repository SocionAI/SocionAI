# 08 — Mobile Applications Audit (Android & iOS)

## Scope Inspected
- **Customer:** `apps/customer-android-app`, `apps/customer-ios-app`
- **Partner:** `apps/partner-android-app`, `apps/partner-ios-app`
- **Admin:** `apps/admin-android-app`, `apps/admin-ios-app`
- **Shared Core:** `packages/mobile-core` (`apiClient.ts`, `authHelpers.ts`, `MobileAuthScaffold.tsx`, `PersonaMobileSuites.tsx`, `SocionMobileTelephonyCard.tsx`)

## Findings
- **Type Safety & Unit Tests:** `tsc --noEmit` passed across all 6 mobile apps and `@socion/mobile-core`; `packages/mobile-core` Vitest passed (`3/3`).
- **API Client & Offline Handling (`apiClient.ts`):** Implements `15000ms` `AbortController` timeout (`408 TIMEOUT`), `NETWORK_OFFLINE` detection, `Authorization: Bearer` header, and `X-Organization-Id` tenant scoping.
- **Auth & Legal Parity (`MobileAuthScaffold.tsx`):** Supports Login, Register, Forgot OTP, dynamic SVG CAPTCHA, and all 11 public/compliance views (`privacy`, `terms`, `refund-policy`, `data-deletion`, `acceptable-use`, `cookies`, `security`, `pricing`, `about`, `contact`, `status`).
- **Blocked Native Verification:** On this Windows host, `adb`, `eas`, and `expo` CLI are not on `PATH` and Xcode/iOS Simulator are unavailable; `mobile-app.spec.ts` was skipped (`MOBILE_URL` unset). Native Android/iOS builds and simulator runs remain **Blocked**.
