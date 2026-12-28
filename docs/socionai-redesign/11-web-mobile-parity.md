# 11 — Cross-Platform Functional Parity Matrix (Web ↔ Android ↔ iOS)

> **Status Legend:** `Full` | `Partial` | `Stub` (UI or count summary only) | `Missing` | `Web-Only (Intentional)`

---

## 1. Customer Ecosystem Parity (`customer-portal` ↔ `customer-android-app` ↔ `customer-ios-app`)

| Feature / Module | Customer Web | Customer Android | Customer iOS | Gap / Justification |
|---|---|---|---|---|
| Auth, Register, OTP Reset, TOTP MFA | `Full` | `Partial` | `Partial` | Mobile lacks `expo-secure-store` persistence, refresh flow, and biometrics/Passkeys. |
| Public Marketing, Pricing & Legal | `Full` (except `/contact` stub) | `Partial` (11 text cards) | `Partial` (11 text cards) | Mobile needs native legal links; marketing belongs on Web. |
| Dashboard & Marketing Score | `Full` | `Stub` | `Stub` | Mobile shows only integration counts; needs KPI summary cards. |
| Publishing & Content Calendar | `Full` | `Partial` | `Partial` | Mobile hardcodes `linkedin` + `DRAFT` with no media upload or scheduling. |
| Approvals & Content Review | `Full` | `Stub` (count only) | `Stub` (count only) | **Critical Parity Gap:** Mobile must support approve/reject/comment push workflows. |
| Unified Inbox & Reviews | `Full` | `Partial` (list only) | `Partial` (list only) | **Critical Parity Gap:** Mobile must support thread replies & review responses. |
| CRM Leads & Pipeline | `Full` | `Partial` (list+create) | `Partial` (list+create) | Mobile needs lead detail, status updates, and pipeline view. |
| Campaigns | `Full` | `Stub` (count only) | `Stub` (count only) | Mobile should support campaign status view & pause/resume. |
| AI Creative Studio | `Full` | `Missing` | `Missing` | Mobile should support prompt generation & asset preview; heavy canvas editor can remain Web-primary. |
| Analytics & BI | `Full` | `Missing` | `Missing` | Mobile needs executive KPI cards & trend summaries. |
| SEO & Landing Page CRO | `Full` | `Missing` | `Missing` | Complex audits/CRO tables can remain `Web-Only (Intentional)` with mobile score summary. |
| Visual Workflow Automations | `Full` | `Missing` | `Missing` | Graph node editor should remain `Web-Only (Intentional)`; mobile needs run monitor & approval triggers. |
| Billing & Subscription | `Full` | `Missing` | `Missing` | Web Stripe checkout + mobile plan/usage viewer (respecting App Store / Play Store rules). |
| OAuth Channel Connections | `Full` | `Missing` | `Missing` | Mobile can launch ASWebAuthenticationSession / Custom Tabs to `/integrations/callback`. |

---

## 2. Partner Ecosystem Parity (`partner-portal` ↔ `partner-android-app` ↔ `partner-ios-app`)

| Feature / Module | Partner Web | Partner Android | Partner iOS | Gap / Justification |
|---|---|---|---|---|
| Auth, Register (`AGENCY`), MFA | `Full` | `Partial` | `Partial` | Mobile needs `expo-secure-store` & biometrics. |
| Partner KYC Verification | `Partial` (URL only) | `Partial` (URL only) | `Partial` (URL only) | Both need S3 presigned file/camera upload. |
| Client Orgs & Directory NAP Sync | `Partial` (no route isolation) | `Partial` | `Partial` | Web needs dedicated `/customers` table; mobile needs client list & quick sync. |
| White-Label & Custom Domains | `Missing` | `Missing` | `Missing` | **Both Web & Mobile missing**; domain/DNS/theme setup should be `Web-Only (Intentional)` once built. |
| Bookings & Staff Availability | `Partial` | `Partial` (`day=1` hardcoded) | `Partial` (`day=1` hardcoded) | Mobile needs full day/time picker and booking notifications. |
| Payouts & Settlements | `Partial` | `Stub` (count only) | `Stub` (count only) | Web & mobile need full payout ledger & invoice downloads. |

---

## 3. Admin Ecosystem Parity (`admin-portal` ↔ `admin-android-app` ↔ `admin-ios-app`)

| Feature / Module | Admin Web | Admin Android | Admin iOS | Gap / Justification |
|---|---|---|---|---|
| Health, Incidents & Alerts | `Full` | `Stub` (count only) | `Stub` (count only) | Mobile needs live incident triage, ack/resolve, and push alerts. |
| Release Governance & Promotions | `Full` | `Missing` | `Missing` | Complex config remains `Web-Only`; mobile should support QA/PROD promotion approval with Passkey step-up. |
| Tenants / Organizations | `Full` | `Stub` (count only) | `Stub` (count only) | Mobile needs tenant search & emergency suspend/reinstate. |
| Security Audit & Role Simulator | `Full` | `Partial` (simulator only) | `Partial` (simulator only) | Mobile needs security event triage & user session revocation. |
| Brand Studio, CMS, Service Vault, AI Keys, Billing Config | `Full` | `Missing` | `Missing` | **Web-Only (Intentional):** High-risk JSON/secret/schema configuration is safer and more ergonomic on desktop web. |
