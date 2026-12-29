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
| `google_business_profile` | `BUSINESS_LISTING` | `v1` | `OAUTH2_PKCE` | Yes | Yes | `GOOGLE_PUBSUB_OIDC` | `300s` (5 min) | Google GBP API approval required; unverified locations rejected on post/reply; Performance API v1 adds search/maps impressions, calls, website clicks, directions & search keywords (`fetch_performance_metrics`). |
| `facebook` (`meta_facebook`) | `SOCIAL_MEDIA` | `v27.0` | `OAUTH2_PKCE` | Yes | Yes | `HTTP_HMAC` | `300s` (5 min) | Meta App Review & Business Verification required; New Pages Experience & Page Access Tokens only (personal profiles unsupported). |
| `instagram` (`meta_instagram`) | `SOCIAL_MEDIA` | `v27.0` | `OAUTH2_PKCE` | Yes | Yes | `HTTP_HMAC` | `300s` (5 min) | Professional (`BUSINESS`/`MEDIA_CREATOR`) only; 3-step async containers; 50–100 posts/24h; max 10 carousel items in API; `views` metric. |
| `linkedin` | `SOCIAL_MEDIA` | `202611` | `OAUTH2_CONFIDENTIAL` | No | Conditional | `HTTP_HMAC` | `900s` (15 min) | Community Management API approval (Dev -> Standard Tier) for orgs & webhooks (`X-LI-Signature`); OIDC/Share is self-serve; no native `scheduled_at` or InMail API. |
| `x` | `SOCIAL_MEDIA` | `v2` | `OAUTH2_BYOK_OPTIONAL` | Yes | Yes | `HTTP_HMAC` | `1800s` (30 min) | PKCE + AES-GCM Tenant BYOK (`media.write` v2 uploads, threads, 7d recent search, 30d non-public metrics snapshot capture); Activity webhooks gated (`X_WEBHOOKS_ENABLED`). |
| `youtube` | `VIDEO_AND_SOCIAL` | `v3` | `OAUTH2_PKCE` | Yes | Yes | `HTTP_HMAC` | `900s` (15 min) | Google OAuth verification required; 10,000 daily API unit budget. |
| `pinterest` | `SOCIAL_MEDIA` | `v5` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `600s` (10 min) | Pinterest Standard Access review required for multi-tenant writes. |
| `whatsapp_business` | `BUSINESS_MESSAGING` | `v25.0` | `EMBEDDED_SIGNUP_OR_SYSTEM_USER` | No | No | `HTTP_HMAC` | `300s` health + webhooks | Meta Business Verification & App Review (`whatsapp_business_management`, `whatsapp_business_messaging`); 14-day `/register` PIN rule; 24h CSW vs approved templates; July 2025 per-message `pricing_analytics`. |
| `google_ads` | `ADVERTISING` | `v26` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `3600s` (1 hour) | Google Cloud Project access tier (`TEST`/`EXPLORER`/`BASIC`/`STANDARD` post-Sep 2026 dev token sunset); MCC `login-customer-id`; spend-affecting confirmations; GAQL per-currency reporting. |
| `google_analytics` | `ANALYTICS` | `v1beta` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `3600s` (1 hour) | Data & Admin API `v1beta`; least-privilege `analytics.readonly`; 24–48h historical latency; isolated trailing-30m Realtime; `checkCompatibility` custom reports; Google Signals thresholding; `googleAdsLinks` attribution without double counting. |
| `google_search_console` | `SEARCH_ENGINE` | `v3` / `v1` | `OAUTH2_PKCE` | Yes | Yes | `POLLING_ONLY` | `3600s` (1 hour) | Webmasters v3 Search Analytics & Sitemaps + Search Console v1 URL Inspection; least-privilege `webmasters.readonly`; 1,200 QPM / 2,000 URL inspections per site/day. |

---

## 3. Explicitly Unsupported Provider Capabilities (`is_supported = false`)

| Provider | Capability Key | Reason Verified Against Official Docs |
| :--- | :--- | :--- |
| `google_business_profile` | `reviews.delete` | GBP API cannot delete customer reviews (policy flagging only). |
| `facebook` | `posts.create_personal_profile` | Meta deprecated personal profile Graph API publishing in 2018. |
| `instagram` | `stories.link_stickers` | Instagram Graph API excludes native interactive Story link stickers. |
| `linkedin` | `posts.schedule_native` | LinkedIn REST API rejects future native schedule timestamps (handled by SocionAI Celery). |
| `linkedin` | `messaging.private_inmail` | Community Management API excludes private corporate InMail boxes. |
| `x` | `account.update_profile` | Legacy `1.1/account/update_profile` is deprecated and unsupported under OAuth 2.0 API v2. |
| `x` | `search.historical_unrestricted` | Full-archive search restricted to high-cost Pro / Enterprise X tiers. |
| `whatsapp_business` | `messages.send_freeform_outside_24h`, `accounts.personal_consumer`, `messaging.personal_group_broadcast` | Outside 24h customer window, free-form outbound fails (`131047`); consumer personal accounts, unmanaged Business App devices without Coexistence, and group broadcasts are unsupported (`422`). |
| `google_analytics` | `analytics.export_raw_pii`, `analytics.admin.auto_mutate_without_confirmation`, `analytics.universal_analytics_legacy` | Google prohibits raw PII exports (`userId`/`clientId`); automated Admin config mutations require `analytics.edit` + confirmation; Universal Analytics fields (`ga:*`) are sunset. |
| `youtube` | `channels.discover`, `videos.upload`, `videos.schedule`, `videos.update`, `videos.delete`, `thumbnails.set`, `captions.upload`, `comments.read`, `comments.reply`, `comments.moderate`, `playlists.manage`, `websub.subscribe` | Separate Google OIDC identity vs channel (`mine=true`); unverified Google Cloud apps lock uploads to `private`; live streaming, Brand Account managers & dedicated Shorts endpoint unsupported (`422`). |
| `youtube_analytics` | `analytics.channel_read`, `analytics.video_read`, `analytics.compare` | Separate `yt-analytics.readonly` scope (`200`/min, 48–72h latency). Targeted `videoThumbnailImpressions` & CTR unavailable (`unavailable_metrics_json`). |
| `pinterest` | `engagement.comments_and_messaging`, `webhooks.organic_events`, `analytics.native_board_endpoint` | Pinterest API v5 excludes organic comments/DM endpoints, organic push webhooks (Lead Ads only; SocionAI uses 600s polling), native `publish_at` scheduling, and native `/v5/boards/{id}/analytics` (derived rollup across Pins instead); Analytics requires `BUSINESS` account within 90 days. |
| `google_search_console` | `gsc.force_indexing` | Google Indexing API is restricted strictly to `JobPosting` and `BroadcastEvent`; general website URLs cannot be force-indexed via Search Console REST API. |
