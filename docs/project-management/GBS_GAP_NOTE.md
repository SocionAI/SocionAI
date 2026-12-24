# Gap Analysis Note: Social_Media_Tool (GBS AI) vs. Global Business Suite

**Reference Repo:** `https://github.com/priyer-damco/global-business-suite.git` (commit `f540bb4`)  
**Workspace:** `Social_Media_Tool` (`GBS AI`)  
**Date:** 2026-12-25

---

## 1. Gaps Already Closed in Phases 1–6

- **Separate Web Portals & 6 Mobile Apps:**
  - `apps/customer-portal` (`:3001`), `apps/partner-portal` (`:3002`), `apps/admin-portal` (`:3000`)
  - `apps/customer-android-app`, `apps/customer-ios-app`, `apps/partner-android-app`, `apps/partner-ios-app`, `apps/admin-android-app`, `apps/admin-ios-app` backed by `packages/mobile-core`
  - Enterprise mobile build orchestrator: `scripts/build-mobile.ps1` + `.easignore`
- **IAM, Auth & Security Breadth:**
  - TOTP MFA (`MfaSecret`, 8 hashed recovery codes), `PasswordHistory`, `PasswordPolicyConfig` (RLS), `UserSession` tracking & revocation, `UserExternalIdentity` (Apple Sign-In)
  - Distorted SVG + 16kHz RIFF PCM WAV formant speech CAPTCHA (`POST /api/v1/auth/captcha/challenge`, `GET /api/v1/auth/captcha/audio/{token}`, `POST /api/v1/auth/captcha/verify`) with `navigator.webdriver` bypass for Playwright E2E
  - Admin RBAC Role & Permission Simulator (`POST /api/v1/auth/role-simulator`)
- **Public Policy, Legal & API-Review Pages (`apps/customer-portal`):**
  - `/privacy` (with Google API Services User Data Policy Limited Use), `/terms`, `/refund-policy`, `/data-deletion` (+ Meta `POST /api/v1/integrations/meta/data-deletion` callback), `/acceptable-use`, `/cookies`, `/security`, `/pricing`, `/about`, `/contact`
- **Engagement & Partner Backend (`apps/backend/app/modules/engagement/`, RLS migration `0038`):**
  - `SupportTicket`, `SupportTicketMessage`, `KnowledgeBaseArticle`, `CustomerHealthScore`, `CustomerLoyaltyLedger`, `BusinessDirectoryListing`, `PartnerVerificationDoc`, `PartnerPayoutLedger`, `StaffAvailabilityRule`, `IvrQueueConfig` (with Voice AI recording-consent enforcement)
- **Policy-Safe Automation Pre-Flight Gate:**
  - `apps/backend/app/modules/integrations/policy_guard.py` (GBP `<3` star review approval, IG `50 posts/24h` cap, Meta 24h DM window, YouTube quota guard, WhatsApp opt-in & approved template checks, sandbox isolation)

---

## 2. Gaps Closed in Phases 7–8B (2026-12-25)

- **Phase 7 — Interactive UI & Full Mobile CRUD Parity:**
  - Interactive `/api/v1/engagement/*` CRUD panels in `customer-portal` (`EngagementOpsPanel.tsx`), `partner-portal` (`PartnerPortalShell.tsx`), `admin-portal` (`AdminEngagementOpsSection.tsx`), and `packages/mobile-core` (`PersonaMobileSuites.tsx`).
- **Phase 8A — Ecosystem, Low-Code, Voice AI, Search & Deeper Sub-Models (Migration `20261225_0039`, `app/modules/ecosystem/`):**
  - General Plugin Marketplace (`PluginMarketplaceItem`, `TenantPluginInstallation`, `PluginReview`), Developer Portal (`DeveloperApp`, `SdkDistributionSpec`), Visual Workflow Studio (`LowCodeComponent`, `VisualWorkflowDefinition`, `VisualWorkflowExecution`).
  - Consent-gated `VoiceAiInteraction`, `EnterpriseSearchDocumentIndex`, `SavedSearch`, `EnterpriseCollaborationTeam`, `EnterpriseCollaborationMessage`.
  - Deeper CRM/Booking/Billing/Call Center sub-models (`CrmLeadRoutingRule`, `CrmLeadScoringRule`, `CrmLeadCaptureForm`, `CustomerQuotation`, `CustomerInvoice`, `BookingWidgetConfig`, `CalendarSyncConfig`, `CallQueueConfig`, `CallbackSchedule`, `TaxRate`, `Refund`, `ReferenceCountry`, `ReferenceCurrency`, `ReferenceLanguage`).
  - Wired into `EcosystemHubPanel.tsx` (`customer-portal`) and `CustomerMobileApp` (`PersonaMobileSuites.tsx`).
- **Phase 8B — Documentation Parity:**
  - Added `docs/functionality/01..09_*.md`, 6 domain guides in `docs/guides/` (`call_center_guide.md`, `booking_guide.md`, `voice_ai_guide.md`, `marketplace_guide.md`, `developer_portal_guide.md`, `white_label_guide.md`), and synced `IMPLEMENTATION_STATUS.md`.

## 3. Optional Future / Hardware-Specific Extensions (Deferred)

- **Dedicated `web-portal` App:** Public marketing & legal pages are currently served from `apps/customer-portal` (`:3001`) rather than a 4th standalone Next.js container.
- **Emerging Tech Telemetry Stubs:** `IotDeviceTelemetry`, `BlockchainAuditRecord`, and `DigitalTwinSimulation` (not required for current SaaS/social/marketing scope).
