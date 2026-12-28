# 06 — Customer Mobile Application Inventory (`customer-android-app` & `customer-ios-app`)

> **Discovery Basis:** `apps/customer-android-app/app/index.tsx`, `apps/customer-ios-app/app/index.tsx`, `packages/mobile-core/src/components/MobileAuthScaffold.tsx`, `packages/mobile-core/src/screens/PersonaMobileSuites.tsx`.  
> **Architecture Note:** Both Android and iOS apps are identical Expo SDK 58.1.0 wrappers around `<CustomerMobileApp />` with **1 single route file** (`app/index.tsx`) and **in-memory-only** session state (`expo-secure-store` is unused).

---

## 1. Master Screen & Tab Inventory

| ID | Application | Service / Module | Screen / Tab Name | Route / Tab ID | User Role | Access Type | Current Status | Web Parity | Redesign Required |
|---|---|---|---|---|---|---|---|---|---|
| `CUS-MOB-001` | Customer Android & iOS | Identity | Sign In / Register / Forgot OTP + Legal Cards | `app/index.tsx` (`MobileAuthScaffold`) | Visitor / Customer | Public | Implemented (Email/Password/MFA/Captcha + 11 static legal cards) | `CUS-AUTH-001` | Yes (High — needs `expo-secure-store`, biometrics, Passkeys) |
| `CUS-MOB-002` | Customer Android & iOS | Core / Support / Ecosystem | Dashboard (`Integrations Overview`, `Tickets`, `Workflows`) | `app/index.tsx` (`tab="dashboard"`) | Customer / Agency | Authenticated | **Partial** (`MobileEndpointCard` summary + `CustomerTicketPanel` + `CustomerEcosystemPanel`) | `CUS-DASH-001` | Yes (High — lacks KPIs, Marketing Score, Agent Orchestrator) |
| `CUS-MOB-003` | Customer Android & iOS | Publishing | Publishing Drafts | `app/index.tsx` (`tab="publishing"`) | Customer / Agency | Authenticated | **Partial** (`CustomerPublishingPanel`: hardcoded `platform: "linkedin"`, `status: "DRAFT"`, no media/schedule) | `CUS-PUBL-001` | Yes (Critical — needs multi-platform, media picker, calendar) |
| `CUS-MOB-004` | Customer Android & iOS | Inbox / CRM / Telephony | Inbox, CRM Leads & Dialer | `app/index.tsx` (`tab="inbox_crm"`) | Customer / Agency | Authenticated | **Partial / Stubbed Dialer** (`CustomerInboxPanel` list-only; `CustomerCrmLeadPanel` list+create; `SocionMobileTelephonyCard` **not wired** to API) | `CUS-INBX-001`, `CUS-CRM-001` | Yes (Critical — needs thread reply, pipeline, wired dialer) |
| `CUS-MOB-005` | Customer Android & iOS | Campaigns / Approvals | Campaigns & Approvals Summary | `app/index.tsx` (`tab="campaigns_approvals"`) | Customer / Agency | Authenticated | **Stub / Summary-Only** (2 `MobileEndpointCard`s showing only counts, no list or approve/reject actions) | `CUS-CAMP-001`, `CUS-APPR-001` | Yes (Critical — mobile approvals are a core mobile use case) |
| `CUS-MOB-006` | Customer Android & iOS | Identity / Security | Account Security & Sessions | `app/index.tsx` (`tab="security"`) | Customer / Agency | Authenticated | Implemented (`MobileSecurityPanel`: TOTP MFA enroll/verify, change password, revoke sessions) | `CUS-SET-001` | Yes (Medium — add biometrics & push prefs) |

---

## 2. Missing Customer Web Modules on Mobile
- **Analytics & BI** (`CUS-ANLY-001`), **SEO & CRO** (`CUS-SEO-001`), **AI Creative Studio** (`CUS-CREA-001`), **Billing & Plans** (`CUS-BILL-001`), **OAuth Channel Connections** (`CUS-INT-001`), **Visual Automations** (`CUS-AUTO-001`), **Push Notifications**, and **S3 Presigned Media Uploads**.
