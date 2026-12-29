# Google Cloud Project Configuration for YouTube Integration

---

## 1. Required Google Cloud APIs

Inside the Google Cloud Console project configured for SocionAI:

1. **YouTube Data API v3** (`youtube.googleapis.com`) — Enable for channel discovery, resumable video uploads, metadata/thumbnail/caption management, comments, and playlists.
2. **YouTube Analytics API** (`youtubeanalytics.googleapis.com`) — Enable for channel and video time-series reports.

## 2. Environment Variables

Configure via `.env` (never hardcode in source files):

- `YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET` (or fallback `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`)
- `YOUTUBE_WEBHOOK_SECRET` (HMAC signing secret passed as `hub.secret` during Google WebSub subscriptions)
- `YOUTUBE_WEBSUB_CALLBACK_URL` (public HTTPS URL pointing to `/api/v1/integrations/webhooks/youtube`)
- `YOUTUBE_APP_VERIFIED` (`false` in unverified dev projects; `true` only after passing Google API Services Compliance Audit)
- `YOUTUBE_DAILY_QUOTA_UNITS` (default `10000`)
- `YOUTUBE_DAILY_UPLOAD_CALLS` (default `100`)

## 3. Unverified API Project Audit Behavior

For any Google Cloud project created after July 28, 2020 that has **not** passed Google's API Services Compliance Audit:

- Videos uploaded via `videos.insert` are forcibly locked to **`private`** visibility by YouTube regardless of `privacyStatus=public` or `unlisted`.
- Up to 100 unverified-project test users can authorize via Google's Testing consent screen, each encountering an "Unverified app" warning unless `YOUTUBE_APP_VERIFIED=true` (completed audit).
- SocionAI inspects actual returned `status.privacyStatus` after upload and surfaces `requested_privacy_status` vs actual `privacy_status` transparently in both API payloads and UI.
