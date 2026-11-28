# YouTube Integration Automated Testing Strategy

---

## 1. Test Suites Covering Prompt 22

1. **`apps/backend/tests/test_youtube_adapter_and_client.py`**
   - Provider registration (`youtube` + `youtube_analytics` alias) and capability matrix assertions.
   - Google OAuth URL (`prompt=consent select_account`, PKCE `S256`, `access_type=offline`).
   - Separated Google OIDC vs YouTube channel identity and empty channel (`no_channel`) handling.
   - Resumable upload chunk alignment, `308 Resume Incomplete` Range offset recovery, XXE rejection & WebSub HMAC signature verification, unverified project `private` forcing, and `videos.update` PUT payload checks.
   - Explicit `422 UNSUPPORTED_PROVIDER_OPERATION` for live streaming, Brand Account manager discovery, and dedicated Shorts endpoint.
2. **`apps/backend/tests/test_youtube_publishing_comments_playlists_analytics.py`**
   - Full API integration lifecycle via FastAPI `AsyncClient`: S3 pre-sign without exposing `s3_key`, idempotent video creation, Shorts auto-flagging (`9:16` <= 180s), Draft -> Pending Approval -> Approved -> Scheduled -> Uploading -> Processing -> Published transitions, confirmed deletion guard (`confirm=true`), comments sync + AI draft (zero auto-send) + manual reply (`manual_confirm=true`) + moderation, playlists CRUD, Analytics API v2 reports + unavailable impressions classification + multi-video comparison, WebSub verification & ingestion, and unified `/api/v1/integrations/calendar`.
3. **`apps/backend/tests/test_youtube_rls_and_tenant_isolation.py`**
   - Verifies cross-organization PostgreSQL/SQLAlchemy isolation across all YouTube tables (`YouTubeChannel`, `YouTubeBusinessMapping`, `YouTubeUploadSession`, `YouTubeVideo`, `YouTubePlaylist`, `YouTubePlaylistItem`, `YouTubeComment`, `YouTubeAnalyticsRecord`, `YouTubeSyncCheckpoint`, `YouTubeSyncLog`), verifying cross-tenant GET/PATCH/DELETE denial.
4. **`apps/backend/tests/e2e/test_e2e_infra_and_worker.py`** & **`test_e2e_youtube_integration.py`**
   - Verifies live PostgreSQL RLS enforcement (`ENABLE` + `FORCE`) on all 10 tables plus full E2E worker & webhook execution.
5. **`apps/web-customer/src/__tests__/customer.test.tsx`** & **`tests/e2e/playwright/customer-portal.spec.ts`**
   - Component tests for `YouTubePanel` and `ContentCalendarPanel` plus end-to-end Playwright flow verification (`0` live external API calls).
