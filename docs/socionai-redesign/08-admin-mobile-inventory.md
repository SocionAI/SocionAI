# 08 — Admin Mobile Application Inventory (`admin-android-app` & `admin-ios-app`)

> **Discovery Basis:** `apps/admin-android-app/app/index.tsx`, `apps/admin-ios-app/app/index.tsx`, `packages/mobile-core/src/screens/PersonaMobileSuites.tsx`.  
> **Architecture Note:** Both apps wrap `<AdminMobileApp />` with 1 route (`app/index.tsx`) and in-memory auth. `admin-ios-app` lacks `extra.eas.projectId` in `app.config.ts`.

---

## 1. Master Screen & Tab Inventory

| ID | Application | Service / Module | Screen / Tab Name | Route / Tab ID | User Role | Access Type | Current Status | Web Parity | Redesign Required |
|---|---|---|---|---|---|---|---|---|---|
| `ADM-MOB-001` | Admin Android & iOS | Identity | Admin Sign In + Legal | `app/index.tsx` (`MobileAuthScaffold`) | Platform Admin | Public | Implemented (MFA + Captcha) | `ADM-AUTH-001` | Yes (High — add Passkey/biometric step-up) |
| `ADM-MOB-002` | Admin Android & iOS | Health & RBAC | Health, Security Events & Role Simulator | `app/index.tsx` (`tab="health"`) | Platform Admin | Authenticated | **Partial** (2 `MobileEndpointCard` count summaries + `AdminRoleSimulatorPanel`) | `ADM-HLTH-001`, `ADM-SEC-001` | Yes (High — add live incident alerts & triage) |
| `ADM-MOB-003` | Admin Android & iOS | Tenancy & Billing | Tenants & Licenses | `app/index.tsx` (`tab="tenants"`) | Platform Admin | Authenticated | **Partial** (`MobileEndpointCard` org count + `AdminLicensePanel` list/issue) | `ADM-TEN-001`, `ADM-BILL-001` | Yes (High — add org search & suspend/reinstate) |
| `ADM-MOB-004` | Admin Android & iOS | Audit & Compliance | Audit Center & GDPR Exports | `app/index.tsx` (`tab="audit"`) | Platform Admin | Authenticated | **Partial** (`MobileEndpointCard` audit count + `AdminComplianceExportPanel`) | `ADM-COMP-001`, `ADM-SEC-001` | Yes (Medium) |
| `ADM-MOB-005` | Admin Android & iOS | Identity / Security | Admin Security, MFA & Sessions | `app/index.tsx` (`tab="security"`) | Platform Admin | Authenticated | Implemented (`MobileSecurityPanel`) | `ADM-SEC-001` | Yes (Medium) |

---

## 2. Intentionally Web-Only vs Mobile-Essential Admin Capabilities
- **Keep Web-Only (Security/Ergonomics):** `Brand Studio` JSON nav editor (`ADM-BRND-001`), `CMS Pages` editor (`ADM-CMS-001`), `Service Connections & Vault` secret editing (`ADM-SVC-001`), `AI Provider Vault` keys (`ADM-AI-001`), `Release Governance` production rollbacks (`ADM-REL-001` — or view-only + approval on mobile with Passkey step-up).
- **Add to Admin Mobile (High Value):** Incident & Alert triage (`ADM-INC-001`), Promotion approval/rejection (`ADM-REL-001`), Tenant lookup & emergency suspend (`ADM-TEN-001`), System health probes (`ADM-HLTH-001`).
