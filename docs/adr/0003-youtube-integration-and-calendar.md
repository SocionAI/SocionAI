# ADR-0003: YouTube Data API v3, Analytics API v2 & Unified Cross-Platform Content Calendar

- **Status:** Accepted (Prompt 22)
- **Date:** 2026-11-27
- **Deciders:** SocionAI Platform Architecture Team

---

## Context

Prompt 22 requires full production integration for Google YouTube Data API v3, YouTube Resumable Uploads, YouTube Analytics API v2, Google WebSub (PubSubHubbub), and cross-platform content calendar synchronization while preserving the canonical 10-provider catalogue invariant (`INITIAL_PROVIDER_CATALOGUE`), strict AES-256-GCM vaulting, and PostgreSQL RLS tenant isolation.

## Decisions

1. **Canonical Provider Entry + Alias:** Keep `youtube` as the canonical seeded row in `INITIAL_PROVIDER_CATALOGUE` and resolve `youtube_analytics` via `PROVIDER_KEY_ALIASES["youtube_analytics"] = "youtube"` while maintaining strict runtime OAuth scope separation (`youtube.*` vs `yt-analytics.readonly`).
2. **Separated Identity Model:** Store Google OIDC account identity (`google_account_sub`, `google_email`, `google_name`) distinctly from discovered YouTube channels (`channel_id`, `custom_url`, `uploads_playlist_id`), allowing graceful empty-channel handling (`NO_ELIGIBLE_CHANNEL`) without fabricating synthetic channels.
3. **256 KB-Aligned S3-to-YouTube Resumable Upload & Explicit 9-State Lifecycle:** Use pre-signed S3 storage (`s3_key` never exposed in API DTOs) and vault-encrypted resumable session URIs (`resumable_session_uri_encrypted`). Never mark videos `PUBLISHED` upon chunk completion; verify `processingDetails.processingStatus` and actual `privacyStatus` (surfacing YouTube's unverified-app `private` enforcement).
4. **Unified Cross-Platform Calendar Read Model:** Implement `GET /api/v1/integrations/calendar` aggregating `YouTubeVideo`, `XPost`, `LinkedInPost`, `MetaSocialPost`, and `GoogleBusinessPost` under one filterable chronological feed for `ContentCalendarPanel`.
5. **Quota & WebSub Strategy:** Avoid `search.list` for owned channel polling; rely on `channels.list` + `uploads` `playlistItems.list` + batched `videos.list` alongside XXE-safe Atom XML WebSub ingestion (`GET` challenge + `POST` `X-Hub-Signature`).

## Consequences

- Existing integration tests asserting canonical provider count remain backward-compatible.
- Adding future networks (Pinterest, TikTok, etc.) slots directly into `list_unified_content_calendar`.
- `apps/mobile/` remains deferred pending mobile shell scaffolding; REST and `@socion/ts-types` contracts are already available.
