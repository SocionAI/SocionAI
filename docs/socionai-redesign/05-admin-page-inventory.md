# 05 — Admin Web Application Page Inventory (`apps/admin-portal`)

> **Base URL (DEV):** `http://localhost:3002` | **Proposed PROD:** `https://admin.socionai.com`  
> **Discovery Basis:** `apps/admin-portal/src/app/**/page.tsx`, `AdminPortalShell.tsx`, `AdminAuthGate.tsx`.

---

## 1. Master Page Inventory Table

| ID | Application | Service / Module | Page Name | Route / Tab ID | User Role | Access Type | Current Status | Redesign Required |
|---|---|---|---|---|---|---|---|---|
| `ADM-AUTH-001` | Admin Web | Identity | Admin Sign In & Bootstrap | `/` (`AdminAuthGate`) | Platform Admin | Public | Implemented (Sign In + Bootstrap Admin + MFA + Captcha) | Yes (High) |
| `ADM-DASH-001` | Admin Web | Platform Ops | Control Center Overview | `/` (`?tab=overview`) | Platform Admin | Authenticated | Implemented (`AdminOverviewPanel`) | Yes (High) |
| `ADM-BI-001` | Admin Web | Analytics / BI | Platform BI & Revenue | `/?tab=bi` | Platform Admin | Authenticated | Implemented (`AdminBiPanel`) | Yes (High) |
| `ADM-BRND-001` | Admin Web | Branding | Brand Studio | `/?tab=brand_studio` | Platform Admin | Authenticated | Implemented (`AdminBrandStudioPanel`, JSON nav editor) | Yes (High) |
| `ADM-CMS-001` | Admin Web | CMS | CMS Pages Editor | `/?tab=cms_pages` | Platform Admin | Authenticated | Implemented (`AdminCmsPanel`, raw JSON sections) | Yes (High) |
| `ADM-HLTH-001` | Admin Web | Health / Jobs | Health & Diagnostic Jobs | `/?tab=health` | Platform Admin | Authenticated | Implemented (`HealthAndJobsPanel`) | Yes (Medium) |
| `ADM-MON-001` | Admin Web | Monitoring | Services, Infra, APM & Logs | `/?tab=monitoring_logs` | Platform Admin | Authenticated | Implemented (`AdminMonitoringLogsPanel`) | Yes (High) |
| `ADM-INC-001` | Admin Web | Incidents | Incidents, Alerts & Maintenance | `/?tab=incidents_alerts` | Platform Admin | Authenticated | Implemented (`AdminIncidentsAlertsPanel`; hardcodes `DEV` env) | Yes (High) |
| `ADM-INT-001` | Admin Web | Jobs / Integrations | Jobs & Integration Health | `/integrations` (`jobs_integrations`) | Platform Admin | Authenticated | Implemented (`AdminJobsIntegrationsPanel`) | Yes (High) |
| `ADM-AUTO-001` | Admin Web | Automation | Automation Fleet Monitor | `/automations` (`automations`) | Platform Admin | Authenticated | Implemented (`AdminAutomationMonitorPanel`, 5s polling) | Yes (Medium) |
| `ADM-OPS-001` | Admin Web | Platform Ops | Ops Telemetry, Alerts & Flags | `/?tab=ops` | Platform Admin | Authenticated | Implemented (`AdminOpsTelemetryPanel`) | Yes (High) |
| `ADM-SEC-001` | Admin Web | Security | Security Audit, URL Threats & RBAC | `/?tab=security_audit` | Platform Admin | Authenticated | Implemented (`AdminSecurityAuditPanel` + `AdminRoleSimulatorSection`) | Yes (High) |
| `ADM-COMP-001` | Admin Web | Governance | Ecosystem & Compliance Governance | `/compliance` (`ecosystem_governance`) | Platform Admin | Authenticated | **Bugged** (mounts `AdminEcosystemGovernancePanel` **twice** in `AdminPortalShell.tsx`) | Yes (Critical) |
| `ADM-REL-001` | Admin Web | Release Gov | Release, Promotion & Rollback | `/release-governance` (`releases`) | Platform Admin | Authenticated | Implemented (`AdminReleaseGovernancePanel`; hardcoded RC defaults) | Yes (High) |
| `ADM-SUP-001` | Admin Web | Support / DR | Support, SLA, DR & Top Banner | `/?tab=support_dr` | Platform Admin | Authenticated | Implemented (`AdminSupportDrConfigPanel`; hardcodes `DEV` config) | Yes (High) |
| `ADM-CRM-001` | Admin Web | CRM | CRM Governance Overview | `/?tab=crm_governance` | Platform Admin | Authenticated | Implemented (read-only 8-metric grid) | Yes (Medium) |
| `ADM-SEO-001` | Admin Web | SEO | SEO Settings & Backlink Providers | `/?tab=seo_settings` | Platform Admin | Authenticated | Implemented (read-only 3-metric grid + masked providers) | Yes (Medium) |
| `ADM-AI-001` | Admin Web | AI Engine | AI Provider & Model Governance | `/ai-governance` (`ai_governance`) | Platform Admin | Authenticated | Implemented (`AiGovernancePanel`) | Yes (High) |
| `ADM-CREA-001` | Admin Web | Creative Studio | System Templates & AI Caps | `/?tab=creative_governance` | Platform Admin | Authenticated | Implemented (`AdminCreativeStudioPanel`) | Yes (Medium) |
| `ADM-SVC-001` | Admin Web | Integrations | Service Connections & Vault | `/?tab=service_setup` | Platform Admin | Authenticated | Implemented (`AdminServiceSetupPanel`) | Yes (High) |
| `ADM-REG-001` | Admin Web | Branding / Services | Service Registry | `/?tab=service_registry` | Platform Admin | Authenticated | Implemented (`AdminServiceRegistrySection`) | Yes (Medium) |
| `ADM-TEN-001` | Admin Web | Tenancy | Organizations & Tenants | `/tenants` (`organizations`) | Platform Admin | Authenticated | Implemented (`AdminOrganizationsPanel`) | Yes (High) |
| `ADM-BILL-001` | Admin Web | Billing | Plans, Features & Coupons | `/billing` (`billing`) | Platform Admin | Authenticated | Implemented (`AdminBillingPanel`; `SOCION25` coupon ref) | Yes (High) |
| `ADM-TAX-001` | Admin Web | Business | Taxonomy & Categories | `/?tab=taxonomy` | Platform Admin | Authenticated | Implemented (`AdminTaxonomyBusinessPanel`) | Yes (Medium) |
| `ADM-PUB-001`..`006` | Admin Web | Public / Legal | `/about`, `/contact`, `/pricing`, `/security`, `/status`, `/privacy`, `/terms`, `/refund-policy`, `/cookies`, `/acceptable-use`, `/data-deletion` (11 routes) | `/about`, etc. | Visitor | Public | **Static Stubs** (1–2 paragraphs each; `/status` is static text; `/contact` uses `ops-security@socionai.example.com`) | Yes (Medium) |
