# YouTube Integration Troubleshooting Guide

---

## 1. Uploaded Videos Locked to `private`

- **Cause:** The Google Cloud project has not completed Google's API Services Compliance Audit (`YOUTUBE_APP_VERIFIED=false`). Google forces all uploads from unverified API clients created after July 28, 2020 to remain `private`.
- **Verification:** Inspect `YouTubeVideo.requested_privacy_status` vs `YouTubeVideo.privacy_status` and `GET /api/v1/integrations/youtube/status` (`app_verified: false`).
- **Resolution:** Complete Google Cloud OAuth/YouTube API compliance verification and set `YOUTUBE_APP_VERIFIED=true`.

## 2. OAuth Succeeds But 0 Channels Discovered (`NO_ELIGIBLE_CHANNEL`)

- **Cause:** The authenticated Google account does not own a YouTube channel or is not signed into the Brand Account profile.
- **Resolution:** Reconnect via `POST /oauth/authorize` (which sets `prompt=consent select_account`) and choose the Brand Account / channel identity in Google's account picker.

## 3. Refresh Token Missing or Revoked (`REAUTHORIZATION_REQUIRED`)

- **Cause:** Google omitted a `refresh_token` on repeat consent or the user revoked SocionAI access in Google Account Security settings (`invalid_grant`).
- **Resolution:** SocionAI transitions `IntegrationConnection.status` to `REAUTHORIZATION_REQUIRED`; trigger a fresh `/oauth/authorize` flow.

## 4. Network Interruptions During Chunked Upload

- **Cause:** Worker restart or transient network error mid-stream.
- **Resolution:** `YouTubeUploadSession` retains the encrypted `resumable_session_uri_encrypted` and `bytes_uploaded`. Trigger `POST /videos/{id}/retry` (or `query_resumable_upload_offset` `308` recovery) to resume without creating a duplicate YouTube video.

## 5. Missing `videoThumbnailImpressions` or `CTR` in Analytics

- **Cause:** YouTube Analytics API v2 targeted queries reject thumbnail impressions metrics with HTTP 400.
- **Resolution:** Expected platform behavior documented in `unavailable_metrics_json`; bulk CSV ingestion via YouTube Reporting API (`channel_reach_basic_a1`) is required if impressions data is needed later.
