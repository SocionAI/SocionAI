# 03 — Customer Web Application Page Inventory (`apps/customer-portal`)

> **Base URL (DEV):** `http://localhost:3000` | **Proposed PROD:** `https://socionai.com`  
> **Discovery Basis:** `apps/customer-portal/src/app/**/page.tsx`, `CustomerPortalShell.tsx`, `PublicMarketingLanding.tsx`.

---

## 1. Master Page Inventory Table

| ID | Application | Service / Module | Page Name | Route / Tab ID | User Role | Access Type | Current Status | Redesign Required |
|---|---|---|---|---|---|---|---|---|
| `CUS-PUB-001` | Customer Web | Public Marketing | Public Landing Page | `/` (unauthenticated) | Visitor | Public | Implemented (hardcoded preview metrics & `"Acme Retail Group"`) | Yes (High) |
| `CUS-PUB-002` | Customer Web | Public Marketing | About Us | `/about` | Visitor | Public | Implemented (static compliance layout) | Yes (High) |
| `CUS-PUB-003` | Customer Web | Public Billing | Pricing & Plans | `/pricing` | Visitor | Public | Implemented (live `/api/v1/plans` + static comparison matrix) | Yes (High) |
| `CUS-PUB-004` | Customer Web | Public Support | Contact Us | `/contact` | Visitor | Public | **Partial** (form is client-only stub; placeholder `.example.com` email) | Yes (Critical) |
| `CUS-PUB-005` | Customer Web | Trust & Security | Security Overview | `/security` | Visitor | Public | Implemented (static compliance layout) | Yes (High) |
| `CUS-PUB-006` | Customer Web | Platform Ops | System Status | `/status` | Visitor | Public | Implemented (live `/api/v1/platform/status`; encoding artifacts) | Yes (Medium) |
| `CUS-LEG-001` | Customer Web | Legal | Privacy Policy | `/privacy` | Visitor | Public | Implemented (static) | Yes (Medium) |
| `CUS-LEG-002` | Customer Web | Legal | Terms of Service | `/terms` | Visitor | Public | Implemented (static) | Yes (Medium) |
| `CUS-LEG-003` | Customer Web | Legal | Refund Policy | `/refund-policy` | Visitor | Public | Implemented (static) | Yes (Medium) |
| `CUS-LEG-004` | Customer Web | Legal | Cookie Policy | `/cookies` | Visitor | Public | Implemented (static) | Yes (Medium) |
| `CUS-LEG-005` | Customer Web | Legal | Acceptable Use Policy | `/acceptable-use` | Visitor | Public | Implemented (static; encoding artifacts) | Yes (Medium) |
| `CUS-LEG-006` | Customer Web | Legal | Data Deletion Policy | `/data-deletion` | Visitor | Public | Implemented (static; placeholder `.example.com` email) | Yes (Medium) |
| `CUS-AUTH-001` | Customer Web | Identity | Sign In / Register / Password Reset | `/` (`CustomerAuthGate`) | Visitor / User | Public | Implemented (TOTP MFA + Captcha; no Passkeys) | Yes (High) |
| `CUS-INT-001` | Customer Web | Integrations | OAuth Channel Callback | `/integrations/callback` | Customer / Agency | Authenticated | Implemented (`OAuthReturnPanel`, `no-referrer`) | Yes (Low) |
| `CUS-DASH-001` | Customer Web | Analytics / Core | Customer & Agency Dashboard | `/dashboard` (`?tab=dashboard`) | Customer / Agency | Authenticated | Implemented (`CustomerDashboardPanel`, `AgencyDashboardPanel`, `AgentOrchestratorSection`) | Yes (High) |
| `CUS-ANLY-001` | Customer Web | Analytics / BI | Analytics & Command Center | `/analytics` (`?tab=analytics`) | Customer / Agency | Authenticated | Implemented (`AnalyticsWorkspacePanel`, `AnalyticsCommandCenter`) | Yes (High) |
| `CUS-APPR-001` | Customer Web | Approvals | Content Approvals & Delegations | `/approvals` (`?tab=approvals`) | Customer / Agency | Authenticated | Implemented (`ApprovalsPanel`, `ContentReviewDrawer`, `DelegationsView`, `WorkflowBuilderView`) | Yes (High) |
| `CUS-AUTO-001` | Customer Web | Automation | Visual Workflow Automations | `/automations` (`?tab=automations`) | Customer / Agency | Authenticated | Implemented (`AutomationWorkspacePanel`, graph & literal editors, preset modals) | Yes (High) |
| `CUS-BILL-001` | Customer Web | Billing | Billing, Plans & AI Usage | `/billing` (`?tab=billing`) | Owner / Billing | Authenticated | Implemented (`BillingUsagePanel`) | Yes (High) |
| `CUS-CAMP-001` | Customer Web | Campaigns | Omnichannel Campaigns | `/campaigns` (`?tab=campaigns`) | Customer / Agency | Authenticated | Implemented (`CampaignsWorkspacePanel`; `"SocionAI"` copy) | Yes (High) |
| `CUS-CREA-001` | Customer Web | Creative Studio | AI Creative Studio | `/creative-studio` (`?tab=ai_studio`) | Customer / Agency | Authenticated | Implemented (`CreativeStudioWorkspace`, `AiCreativeStudioPanel`, wizard, editor) | Yes (High) |
| `CUS-CRM-001` | Customer Web | CRM | CRM & Pipeline | `/crm` (`?tab=crm`) | Customer / Agency | Authenticated | Implemented (`CrmWorkspacePanel`, pipeline & enterprise views) | Yes (High) |
| `CUS-INBX-001` | Customer Web | Inbox | Unified Inbox & Reviews | `/inbox` (`?tab=inbox`) | Customer / Agency | Authenticated | Implemented (`UnifiedInboxPanel`, queue rail, thread, inspector, reviews) | Yes (High) |
| `CUS-PUBL-001` | Customer Web | Publishing | Publishing & Content Calendar | `/publishing` (`?tab=calendar`) | Customer / Agency | Authenticated | Implemented (`ContentCalendarPanel`, queue/history/composer) | Yes (High) |
| `CUS-SEO-001` | Customer Web | SEO / CRO | SEO & Landing Page CRO | `/seo` (`?tab=seo`) | Customer / Agency | Authenticated | Implemented (`SeoWorkspacePanel`, audit/keywords/growth/CRO) | Yes (High) |
| `CUS-SET-001` | Customer Web | Identity / Setup | Settings, Security & Channels Setup | `/settings/security` (`?tab=setup`) | Customer / Agency | Authenticated | Implemented (`SetupSettingsHubPanel`, `AccountSecuritySettingsSection`) | Yes (High) |

---

## 2. Additional Workspace Tabs Inside `CustomerPortalShell` (30 Tabs Across 6 Groups)

Beyond the 13 dedicated Next.js routes above, `CustomerPortalShell` exposes additional workspace views via `?tab=` (without dedicated `app/<route>/page.tsx` files):
- **Account & Workspace:** Team (`WorkspaceTeamPanel`), Businesses (`BusinessesPanel`), White-Label (`TenantWhiteLabelPanel`), Reports & Support (`CustomerReportsAndSupportPanel`), Ecosystem Hub (`EcosystemHubPanel`), Ecosystem Parity (`EcosystemParitySuite`), Engagement Ops (`EngagementOpsPanel`), Marketing Score (`MarketingScorePanel`), Business Ops (`BusinessOpsSuitePanel`), Telephony Ops (`TelephonyOpsPanel`), AI Assistant (`AiAssistantStudioPanel`), Connected Accounts Hub (`ConnectedAccountsHubPanel`).
- **9 Channel Panels:** Google Business (`GoogleBusinessPanel`), Meta Social (`MetaSocialPanel`), LinkedIn (`LinkedInSocialPanel`), X (`XSocialPanel`), YouTube (`YouTubePanel`), Pinterest (`PinterestPanel`), WhatsApp (`WhatsAppPanel`), Google Ads (`GoogleAdsPanel`), Google Analytics (`GoogleAnalyticsPanel`). *(Note: Heavy `"SocionAI"` copy across nearly all 9 channel panels.)*
- **Missing Public Pages (Proposed in Phase 8):** Dedicated `/features`, `/solutions`, `/integrations` directory, `/help` / FAQ, `/cancellation-policy` (currently merged or absent).
