# 18 — Data, Content, Brand & Copyright Audit

<!-- cspell:ignore engagementsâ -->

> **Rule:** Never silently convert an unsupported claim into a factual marketing statement. Classify every finding accurately.

---

## 1. Content, Branding & Accuracy Findings (Verified in Source)

| ID | Location | Finding | Classification | Recommended Replacement / Action |
|---|---|---|---|---|
| `AUD-CON-001` | `apps/customer-portal/src/components/` (`GoogleAdsPanel`, `GoogleAnalyticsPanel`, `GoogleBusinessPanel`, `LinkedInSocialPanel`, `PinterestPanel`, `WhatsAppPanel`, `XSocialPanel`, `YouTubePanel`, `CampaignsWorkspacePanel`, `ReviewsReputationView`, `PublishingComposerModal`, `SeoAuditAndKeywordsViews`) & `session.ts` | Hardcoded `"SocionAI"` strings (`"SocionAI AI Marketing"`, `"Select SocionAI Business..."`, `"SocionAI Heuristic Site Health Score"`, `socionai_customer_session`, `socionai-campaigns-report`, `https://socionai.example/offer`). | `Placeholder / Brand Drift` | Replace all customer-facing `"SocionAI"` strings with active tenant brand or `SocionAI` (pending `DEC-001`). |
| `AUD-CON-002` | `AGENTS.md`, `manifest.ts` (`SocionAI Admin`), Mobile `app.config.ts` (`socionai-*`, `com.socionai.*`) vs Portals (`SocionAI`) | Three competing product names (`SocionAI`, legacy `SocionAI`, `SocionAI`) across metadata, manifests, schemes, and UI. | `Inconsistent Branding` (`Requires Owner Confirmation`) | Confirm canonical commercial brand (`SocionAI`) and align all manifests, titles, and copy. |
| `AUD-CON-003` | `PublicMarketingLanding.tsx` (`CUS-PUB-001`) | Hardcoded preview metrics (`88 / 100` Marketing Score, `42` Scheduled Posts, `34%` AI Quota Used, `"Acme Retail Group (OWNER)"`) + claim `"Web + 6 Apps"` / `"6 Native Android & iOS Apps"`. | `Placeholder / Partially Unsupported` | Label preview explicitly as `"Sample Workspace Preview"` or drive from sandbox demo data; clarify mobile apps are **Expo/React Native** (currently 1-screen wrappers, not full native parity yet). |
| `AUD-CON-004` | `customer-portal`, `partner-portal`, `admin-portal` `/contact` & `/data-deletion` | Placeholder emails (`support@socionai.example.com`, `privacy@socionai.example.com`, `billing@socionai.example.com`, `partners@socionai.example.com`, `ops-security@socionai.example.com`). | `Placeholder` (`Requires Owner Confirmation`) | Replace with verified production support/legal emails and physical business address. |
| `AUD-CON-005` | `customer-portal` `acceptable-use/page.tsx`, `pricing/page.tsx`, `status/page.tsx` | UTF-8 mojibake characters (`"engagementsâ€”including"`, `"<3â˜…"`, `"â†’"`). | `Content Defect` | Replace corrupted characters with clean UTF-8 typography (`—`, `★`, `→`). |
| `AUD-CON-006` | `PartnerWorkspaceSuite.tsx` (`ai` tab) | Returns hardcoded template string instead of calling an AI endpoint. | `Mock / Stub` | Wire to `/api/v1/ai/*` or remove AI tab until backend endpoint is connected. |
| `AUD-CON-007` | `partner-portal` `/status` & `admin-portal` `/status` | Hardcoded static `"All services are operational"` text with no `/api/v1/health` check. | `Unsupported Claim` | Wire to live `/api/v1/platform/status` / `/api/v1/health` (matching `customer-portal`). |
| `AUD-CON-008` | Third-Party Marks (`Google`, `YouTube`, `Meta`, `Instagram`, `LinkedIn`, `X`, `Pinterest`, `TikTok`, `WhatsApp`) | Rendered via `ProviderBrandIcon` (`@socion/ui`). | `Needs Trademark Review` | Audit `ProviderBrandIcon` SVGs against official brand guidelines; ensure copy never implies official endorsement/partnership. |
