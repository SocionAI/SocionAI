# 05. Platform Administration & Governance

**Portal:** `apps/admin-portal` (`:3002`)  
**Mobile:** `apps/admin-android-app`, `apps/admin-ios-app` (`AdminMobileApp`)  
**Backend:** `apps/backend/app/modules/platform_ops/`

## Key Capabilities
- **Tenant & Organization Oversight:** Manage organizations, partner approvals, and platform health (`/api/v1/health`, `/api/v1/platform/organizations`).
- **SOC & URL Threat SOAR:** Automated URL phishing/brand-impersonation analysis (`UrlThreatAnalysis`) and security event audit trail (`/api/v1/platform/security/events`).
- **Ecosystem & Engagement Oversight:** `AdminEngagementOpsSection` for reviewing Support Tickets, Partner KYC Docs, and Consent-Gated IVR Queues, plus GDPR Compliance Exports and Data Retention Policies.
- **RBAC Role Simulator:** Simulate permissions across `tenant`, `platform`, and `business` roles on both web and `AdminMobileApp`.
