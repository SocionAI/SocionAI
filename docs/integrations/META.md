# Meta (Facebook Pages & Instagram Professional) Integration

**Document ID:** `INT-META-2026-001`  
**Verified Graph API Baseline:** Graph API `v27.0` (`META_GRAPH_API_VERSION` configurable; incorporates v22.0+ metric consolidation effective April 21, 2025)  
**Canonical Registry Keys:** `facebook` (`meta_facebook` alias), `instagram` (`meta_instagram` alias)  
**Detailed Sub-Guides:** See [docs/integrations/meta/overview.md](./meta/overview.md)

---

## 1. Architecture Summary

The Meta integration extends SocionAI's Prompt 17 integration framework (`IntegrationProvider`, `IntegrationConnection`, `TokenVaultService`, `WebhookRoutingIndex`, `SyncJob`, `ProviderRateLimitState`, `IntegrationAuditLog`), Prompt 16 `Business`/`BusinessLocation` ownership & agency delegation rules, and Prompt 15 SaaS entitlements without duplicating generic OAuth, token storage, or webhook tables.

## 2. Sub-Documentation Index

- [Overview & Architecture](./meta/overview.md)
- [Meta App Setup, Business Verification & App Review](./meta/app-setup-and-review.md)
- [OAuth, Long-Lived Tokens & Sub-Vaulted Page Tokens](./meta/authentication.md)
- [Facebook Pages Discovery & Tasks](./meta/facebook-pages.md)
- [Instagram Professional Eligibility & Quotas](./meta/instagram-accounts.md)
- [Social Publishing Engine & 3-Step IG Containers](./meta/publishing.md)
- [Comments & Manual Moderation](./meta/comments-and-moderation.md)
- [Insights & Verified Metrics (`views` Transition)](./meta/insights.md)
- [Webhooks (`X-Hub-Signature-256`)](./meta/webhooks.md)
- [Verified API Limitations & Exclusions](./meta/api-limitations.md)
