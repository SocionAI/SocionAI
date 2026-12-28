# 07 — Partner Mobile Application Inventory (`partner-android-app` & `partner-ios-app`)

> **Discovery Basis:** `apps/partner-android-app/app/index.tsx`, `apps/partner-ios-app/app/index.tsx`, `packages/mobile-core/src/screens/PersonaMobileSuites.tsx`.  
> **Architecture Note:** Both apps wrap `<PartnerMobileApp />` with 1 route (`app/index.tsx`) and in-memory auth. `partner-ios-app` lacks `extra.eas.projectId` in `app.config.ts`.

---

## 1. Master Screen & Tab Inventory

| ID | Application | Service / Module | Screen / Tab Name | Route / Tab ID | User Role | Access Type | Current Status | Web Parity | Redesign Required |
|---|---|---|---|---|---|---|---|---|---|
| `PAR-MOB-001` | Partner Android & iOS | Identity | Partner Sign In / Register / Reset + Legal | `app/index.tsx` (`MobileAuthScaffold`) | Visitor / Partner | Public | Implemented (MFA + Captcha + 11 static legal cards) | `PAR-AUTH-001` | Yes (High) |
| `PAR-MOB-002` | Partner Android & iOS | KYC & Payouts | Overview (Verification Docs & Payouts Summary) | `app/index.tsx` (`tab="overview"`) | Partner / Agency | Authenticated | **Partial** (`PartnerVerificationPanel` manual URL input + `MobileEndpointCard` summary-only payouts) | `PAR-DASH-001`, `PAR-PAY-001` | Yes (High — needs camera/doc upload & payout ledger) |
| `PAR-MOB-003` | Partner Android & iOS | Bookings | Staff Availability | `app/index.tsx` (`tab="bookings"`) | Partner / Agency | Authenticated | **Partial** (`PartnerAvailabilityPanel`; `day_of_week` hardcoded to `1`) | `PAR-BOOK-001` | Yes (High — needs day/time picker & booking list) |
| `PAR-MOB-004` | Partner Android & iOS | Directories & CRM | Directories NAP Sync & Success Plans | `app/index.tsx` (`tab="directories"`) | Partner / Agency | Authenticated | **Partial** (`PartnerDirectoryPanel` + `PartnerSuccessPanel`) | `PAR-CUST-001` | Yes (High) |
| `PAR-MOB-005` | Partner Android & iOS | Identity / Security | Partner Security, MFA & Sessions | `app/index.tsx` (`tab="security"`) | Partner / Agency | Authenticated | Implemented (`MobileSecurityPanel`) | `PAR-SET-001` | Yes (Medium) |

---

## 2. Missing Partner Web Modules on Mobile
- **White-Label Branding & Custom Domains** (`PAR-WLBL-001` — missing on both web and mobile), **Client Org Switcher & Portfolio Management**, **Detailed Payout History & Tax Docs**, **Inbox Channels & Files/Proposals**.
