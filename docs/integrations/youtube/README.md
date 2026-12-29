# YouTube Data API v3 & Analytics API v2 Integration

> **Module Path:** `apps/backend/app/modules/integrations/youtube/`  
> **UI Components:** [`YouTubePanel.tsx`](file:///d:/GitHub/rakshakar/SocionAI/apps/web-customer/src/components/YouTubePanel.tsx), [`ContentCalendarPanel.tsx`](file:///d:/GitHub/rakshakar/SocionAI/apps/web-customer/src/components/ContentCalendarPanel.tsx)  
> **Canonical Provider Keys:** `youtube` (canonical catalogue seed), `youtube_analytics` (`PROVIDER_KEY_ALIASES` -> `youtube`)

---

## Overview

The SocionAI Business Growth & Marketing Automation Platform integrates with **YouTube Data API v3**, **YouTube Resumable Upload API**, **YouTube Analytics API v2**, and **Google WebSub (PubSubHubbub)** using the shared Prompt 17 integration infrastructure (`IntegrationProvider`, `IntegrationConnection`, AES-256-GCM `TokenVaultService`, `ExternalAccount`, `WebhookRoutingIndex`) and Prompt 15 SaaS entitlements (`youtube.channels.max`, `youtube.videos.monthly`, `youtube.storage.mb`, `youtube.analytics.read`).

### Documentation Index

- [`api-capabilities.md`](./api-capabilities.md) — Official verified capabilities, scopes, quota costs, limitations, and unsupported operations.
- [`oauth-setup.md`](./oauth-setup.md) — Google OAuth 2.0 + PKCE + Brand Account `select_account` + separate Google OIDC identity model.
- [`google-cloud-configuration.md`](./google-cloud-configuration.md) — Google Cloud project setup, Data API v3 / Analytics API v2 enablement, consent screen & verification audit impact.
- [`youtube-data-api.md`](./youtube-data-api.md) — Channels, resumable video uploads, metadata management, thumbnails, captions, comments, and playlists.
- [`youtube-analytics-api.md`](./youtube-analytics-api.md) — Channel & video metrics, 48–72h reporting delay, and explicit unavailable metrics (`videoThumbnailImpressions`, CTR).
- [`quota-management.md`](./quota-management.md) — Daily 10,000-unit + 100/day upload bucket tracking and avoidance of `search.list`.
- [`publishing-workflow.md`](./publishing-workflow.md) — Explicit 9-state SocionAI video lifecycle, native `publishAt` vs Celery Beat scheduling, and Shorts classification.
- [`troubleshooting.md`](./troubleshooting.md) — Unverified project `private` lockouts, missing channels, `invalid_grant`, `308` chunk recovery, and WebSub fallbacks.
- [`security-and-compliance.md`](./security-and-compliance.md) — AES-256-GCM vaulting, PostgreSQL RLS, zero AI auto-replies, confirmed deletion, SSRF & XXE defenses.
- [`testing.md`](./testing.md) — Backend unit/integration/RLS, Vitest component, and Playwright E2E coverage.
