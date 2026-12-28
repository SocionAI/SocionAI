# 04 — Partner Web Application Page Inventory (`apps/partner-portal`)

> **Base URL (DEV):** `http://localhost:3001` | **Proposed PROD:** `https://partner.socionai.com`  
> **Discovery Basis:** `apps/partner-portal/src/app/**/page.tsx`, `PartnerPortalShell.tsx`, `PartnerWorkspaceSuite.tsx`.

---

## 1. Master Page Inventory Table

| ID | Application | Service / Module | Page Name | Route / Section ID | User Role | Access Type | Current Status | Redesign Required |
|---|---|---|---|---|---|---|---|---|
| `PAR-PUB-001` | Partner Web | Public Marketing | Partner Landing Page | `/` (unauthenticated) | Visitor / Agency | Public | Implemented (hero + 3 `PulseCard`s + 5-link footer) | Yes (High) |
| `PAR-PUB-002` | Partner Web | Public Info | About Partner Network | `/about` | Visitor | Public | **Stub** (1 paragraph) | Yes (High) |
| `PAR-PUB-003` | Partner Web | Public Billing | Partner & Agency Tiers | `/pricing` | Visitor | Public | **Stub** (1 paragraph, no tier table/prices) | Yes (High) |
| `PAR-PUB-004` | Partner Web | Public Support | Partner Support Contact | `/contact` | Visitor | Public | **Stub** (1 paragraph, `partners@socionai.example.com`) | Yes (High) |
| `PAR-PUB-005` | Partner Web | Trust & Security | Partner Security & Isolation | `/security` | Visitor | Public | **Stub** (1 paragraph) | Yes (Medium) |
| `PAR-PUB-006` | Partner Web | Platform Ops | Partner Service Status | `/status` | Visitor | Public | **Stub** (hardcoded "operational", no health fetch) | Yes (Medium) |
| `PAR-LEG-001` | Partner Web | Legal | Partner Privacy Policy | `/privacy` | Visitor | Public | Implemented (2 sections) | Yes (Medium) |
| `PAR-LEG-002` | Partner Web | Legal | Partner Terms of Service | `/terms` | Visitor | Public | Implemented (2 sections) | Yes (Medium) |
| `PAR-LEG-003` | Partner Web | Legal | Payout & Refund Policy | `/refund-policy` | Visitor | Public | Implemented (2 sections) | Yes (Medium) |
| `PAR-LEG-004` | Partner Web | Legal | Cookie Policy | `/cookies` | Visitor | Public | **Stub** (1 paragraph) | Yes (Medium) |
| `PAR-LEG-005` | Partner Web | Legal | Acceptable Use Policy | `/acceptable-use` | Visitor | Public | **Stub** (1 paragraph) | Yes (Medium) |
| `PAR-LEG-006` | Partner Web | Legal | Data Deletion & Offboarding | `/data-deletion` | Visitor | Public | Implemented (2 sections) | Yes (Medium) |
| `PAR-AUTH-001` | Partner Web | Identity | Partner Sign In / Register / Reset | `/` (`showAuthGate`) | Partner / Agency | Public | Implemented (hardcodes `org_type: "AGENCY"`, MFA + Captcha) | Yes (High) |
| `PAR-DASH-001` | Partner Web | Partner Core | Partner Workspace Overview | `/` (`section="overview"`) | Partner / Agency | Authenticated | Implemented (4 KPI cards + 4 CRUD cards + Payouts + Workspace Suite) | Yes (Critical) |
| `PAR-CUST-001` | Partner Web | Client & Directory | Clients & Directories | `/customers` (`section="customers"`) | Partner / Agency | Authenticated | **Partial** (renders identical full `PartnerPortalShell`; does not isolate clients/directories) | Yes (Critical) |
| `PAR-WLBL-001` | Partner Web | White-Label & KYC | Verification & White-Label | `/whitelabel` (`section="whitelabel"`) | Partner / Agency | Authenticated | **Partial / Missing White-Label** (no white-label domain/branding UI; renders identical shell) | Yes (Critical) |
| `PAR-BOOK-001` | Partner Web | Bookings | Staff Availability & Bookings | `/bookings` (`section="bookings"`) | Partner / Agency | Authenticated | **Partial** (renders identical full shell; only basic availability add form) | Yes (High) |
| `PAR-PAY-001` | Partner Web | Payouts | Payouts & Settlements | `/payouts` (`section="payouts"`) | Partner / Agency | Authenticated | **Partial** (renders identical full shell; summary/list only) | Yes (High) |
| `PAR-SET-001` | Partner Web | Identity | Security, MFA & Sessions | `/settings/security` (`section="security"`) | Partner / Agency | Authenticated | **Partial** (renders identical full shell; active sessions shows count only, no revoke button) | Yes (High) |

---

## 2. Embedded Workspace Suite (`PartnerWorkspaceSuite.tsx`)
Rendered at the bottom of every authenticated route (`crm` Success Plans, `inbox` Providers, `docs` Files & Proposals, `ai` Assistant). Note: `ai` tab is a **hardcoded template string** (no AI backend call), and `useQuery` calls omit `organizationId`.
