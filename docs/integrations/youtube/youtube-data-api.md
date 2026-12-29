# YouTube Data API v3 Functional Reference

> **Router Prefix:** `/api/v1/integrations/youtube`

---

## 1. Channels & Business Mapping

- `POST /discover` — Queries OIDC userinfo + `channels.list(part=id,snippet,contentDetails,statistics,status,brandingSettings&mine=true)`, persists `YouTubeChannel` & `ExternalAccount`, and registers `WebhookRoutingIndex` (`route_key = channel_id`).
- `GET /channels`, `GET /channels/{id}`, `POST /channels/{id}/sync-metadata`, `GET /channels/{id}/health`, `POST /channels/{id}/disconnect`.
- `POST /mappings`, `GET /mappings`, `DELETE /mappings/{id}` — Maps each channel to a SocionAI `Business` and optional `BusinessLocation` branch via `authorize_business_access`.

## 2. Resumable Video Upload, Metadata, Thumbnails & Captions

- `POST /media/presign` — Validates `video/*` / `application/octet-stream`, `<= 256 GiB`, 256 KB chunk alignment, and issues short-lived S3 PUT URL + opaque `media_ref_token` (`s3_key` never exposed).
- `POST /media/{upload_session_id}/complete` — Verifies object presence in S3 (`head_object`) and transitions session to `MEDIA_READY`.
- Resumable upload initiation (`POST https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status`) stores the Google session `Location` URI encrypted via `TokenVaultService` and streams S3 byte ranges (`get_object_range`) in 256 KB-aligned chunks, recovering offsets from `308 Resume Incomplete` `Range` headers.
- `PATCH /videos/{id}` (`videos.update`, 50 units) always constructs the complete `snippet` (`title`, `description`, `tags`, `categoryId`, `defaultLanguage`) + `status` (`privacyStatus`, `selfDeclaredMadeForKids`) payload because YouTube treats `videos.update` as full-replacement PUT semantics.
- `DELETE /videos/{id}?confirm=true` — Permanent deletion requires explicit `confirm=true`.
- `POST /videos/{id}/thumbnail` (`thumbnails.set`, 50 units) — Validates JPEG/PNG (`<= 50 MB` API cap, warns > 2 MB recommended threshold) and verifies `is_verified_for_custom_thumbnails`.
- `POST /videos/{id}/captions` (`captions.insert`, 400 units) — Uploads BCP-47 caption track (`youtube.force-ssl` required).

## 3. Comments & Manual Engagement

- `POST /comments/sync` (`commentThreads.list`, 1 unit) — Fetches threads and nested replies mapped to channel, video, business, and organization.
- `POST /comments/{id}/ai-suggest` — Stores a review-only reply suggestion in `ai_suggested_reply`. Never calls YouTube to publish.
- `POST /comments/{id}/reply` (`comments.insert`, 50 units) — Requires `manual_confirm=true` and `COMMENTS_MODERATE` permission + `youtube.force-ssl`.
- `POST /comments/{id}/moderate` (`comments.setModerationStatus`, 50 units) — Supports `published`, `heldForReview`, and `rejected` (+ optional `ban_author=true`).

## 4. Playlist Management

- `POST /playlists/sync`, `GET /playlists`, `POST /playlists`, `PATCH /playlists/{id}` — Full playlist metadata CRUD.
- `GET /playlists/{id}/items`, `POST /playlists/{id}/items`, `DELETE /playlists/{id}/items/{item_id}?confirm=true` — Playlist membership management with explicit confirmation for item removal.
