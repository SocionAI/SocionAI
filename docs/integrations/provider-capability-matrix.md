# Provider Capability Matrix

**Document ID:** `INT-CAP-2026-001`  
**Scope:** Verified Capabilities, Scopes, Restrictions & Unsupported Actions Across All 10 Providers

---

## 1. Status Definitions

- `MOCK_SUPPORTED`: Implemented in `SandboxMockIntegrationAdapter` and verified end-to-end offline.
- `LIVE_PENDING_CREDENTIALS`: Live HTTP client execution intentionally withheld pending official app review / developer credentials in Prompt 18+.
- `UNSUPPORTED`: Verified prohibited or nonexistent in official platform API documentation (never surfaced as available).

---

## 2. Initial 10-Provider Registry

| Provider Key | Category | API Version | Auth Flow | PKCE | Refresh | Webhooks | Default Sync Interval | Policy Notes |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `google_business_profile` | `BUSINESS_LISTING` | `v1` | `OAUTH2_PKCE` | Yes | Yes | `GOOGLE_PUBSUB_OIDC` | `300s` (5 min) | Google GBP API approval required; unverified locations rejected on post/reply. |
| `facebook` (`meta_facebook`) | `SOCIAL_MEDIA` | `v27.0` | `OAUTH2_PKCE` | Yes | Yes | `HTTP_HMAC` | `300s` (5 min) | Meta App Review & Business Verification required; New Pages Experience & Page Access Tokens only (personal profiles unsupported). |
| `instagram` (`meta_instagram`) | `SOCIAL_MEDIA` | `v27.0` | `OAUTH2_PKCE` | Yes | Yes | `HTTP_HMAC` | `300s` (5 min) | Professional (`BUSINESS`/`MEDIA_CREATOR`) only; 3-step async containers; 50–100 posts/24h; max 10 carousel items in API; `views` metric. |
| `linkedin` | `SOCIAL_MEDIA` | `202611` | `OAUTH2_CONFIDENTIAL` | No | Conditional | `HTTP_HMAC` | `900s` (15 min) | Community Management API approval (Dev -> Standard Tier) for orgs & webhooks (`X-LI-Signature`); OIDC/Share is self-serve; no native `scheduled_at` or InMail API. |
| `x` | `SOCIAL_MEDIA` | `v2` | `OAUTH2_BYOK_OPTIONAL` | Yes | Yes | `HTTP_HMAC` | `1800s` (30 min) | PKCE + AES-GCM Tenant BYOK (`media.write` v2 uploads, threads, 7d recent search, 30d non-public metrics snapshot capture); Activity webhooks gated (`X_WEBHOOKS_ENABLED`). |
| `youtube` | `VIDEO_AND_SOCIAL` | `v3` | `OAUTH2_PKCE` | Yes | Yes | `HTTP_HMAC` | `900s` (15 min) | Google OAuth verification required; 10,000 daily API unit budget. |
| `pinterest` | `SOCIAL_MEDIA` | `v5` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `600s` (10 min) | Pinterest Standard Access review required for multi-tenant writes. |
| `whatsapp_business` | `BUSINESS_MESSAGING` | `v21.0` | `EMBEDDED_SIGNUP_OR_SYSTEM_USER` | No | No | `HTTP_HMAC` | `300s` health + webhooks | Webhook-first Cloud API; Meta Business Verification required; 24h template-only rule. |
| `google_ads` | `ADVERTISING` | `v18` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `3600s` (1 hour) | MCC Developer Token required (Basic = 15,000 ops/day). |
| `google_analytics` | `ANALYTICS` | `v1beta` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `3600s` (1 hour) | GA4 reports carry 24–48h Google backend processing latency; raw PII export prohibited. |

---

## 3. Explicitly Unsupported Provider Capabilities (`is_supported = false`)

| Provider | Capability Key | Reason Verified Against Official Docs |
| :--- | :--- | :--- |
| `google_business_profile` | `reviews.delete` | GBP API cannot delete customer reviews (policy flagging only). |
| `facebook` | `posts.create_personal_profile` | Meta deprecated personal profile Graph API publishing in 2018. |
| `instagram` | `stories.link_stickers` | Instagram Graph API excludes native interactive Story link stickers. |
| `linkedin` | `posts.schedule_native` | LinkedIn REST API rejects future native schedule timestamps (handled by DAMCO Celery). |
| `linkedin` | `messaging.private_inmail` | Community Management API excludes private corporate InMail boxes. |
| `x` | `account.update_profile` | Legacy `1.1/account/update_profile` is deprecated and unsupported under OAuth 2.0 API v2. |
| `x` | `search.historical_unrestricted` | Full-archive search restricted to high-cost Pro / Enterprise X tiers. |
| `whatsapp_business` | `messages.send_freeform_outside_24h` | Outside 24h customer window, unapproved free-form outbound fails with Meta error `131047`. |
| `google_analytics` | `analytics.export_raw_pii` | Google prohibits exporting de-anonymized user-level PII. |
