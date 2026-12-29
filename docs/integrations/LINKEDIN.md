# LinkedIn Integration Architecture

**Document ID:** `INT-LINK-001`  
**Classification:** Official Third-Party Channel Specification  
**API Target:** LinkedIn REST API (`LinkedIn-Version: 202611`, `X-Restli-Protocol-Version: 2.0.0`) & OpenID Connect  
**Lifecycle Status:** Implemented (Prompt 20)

---

## 1. LinkedIn API Overview

LinkedIn exposes versioned REST APIs under `https://api.linkedin.com/rest/` (replacing deprecated `/v2/ugcPosts`, `/v2/shares`, and `/v2/assets`) alongside OpenID Connect identity discovery (`https://api.linkedin.com/v2/userinfo`). SocionAI reuses the Prompt 17 Integration Framework (`IntegrationConnection`, `TokenVaultService`, `WebhookRoutingIndex`, `WebhookEvent`, `ProviderRateLimitState`, `IntegrationAuditLog`) and adds 7 PostgreSQL RLS-isolated domain tables in `20261125_0010_linkedin_integration_schema.py`.

---

## 2. Modular Specification Index

- [Overview](./linkedin/overview.md)
- [App Setup, Product Separation & Review Tiers](./linkedin/app-setup-and-review.md)
- [OAuth 2.0, OpenID Connect & Partner Refresh Lifecycle](./linkedin/authentication.md)
- [Organizations & Member Identity Discovery](./linkedin/organizations-and-members.md)
- [Multi-Format Publishing & Celery Scheduling](./linkedin/publishing.md)
- [Three-Step Media Uploads (Image, Video, Document)](./linkedin/media-uploads.md)
- [Comments, Reactions & Manual Moderation](./linkedin/comments-and-engagement.md)
- [Organization & Gated Member Analytics](./linkedin/analytics.md)
- [Webhooks (`challengeCode` & `X-LI-Signature`)](./linkedin/webhooks.md)
- [Verified API Limitations & Quotas](./linkedin/api-limitations.md)
