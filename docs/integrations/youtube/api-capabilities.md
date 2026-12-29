# Verified YouTube API Capabilities, Scopes & Restrictions

> **Verification Basis:** Official Google Developers YouTube Data API v3 & YouTube Analytics API v2 specifications, Google OAuth 2.0 policies, and YouTube API Services Terms of Service / Developer Policies.

---

## 1. Capability Verification Matrix

| Capability | Provider Identifier | API Endpoint / Mechanism | Supported | Quota Cost | Notes & Verified Restrictions |
| :--- | :--- | :--- | :---: | :--- | :--- |
| OAuth 2.0 + PKCE + Brand Account Selection | `youtube` | `accounts.google.com/o/oauth2/v2/auth`, `oauth2.googleapis.com/token` | YES | 0 | Uses `access_type=offline`, `include_granted_scopes=true`, `prompt=consent select_account`. Google OIDC identity fetched separately from `openidconnect.googleapis.com/v1/userinfo`. |
| Channel Discovery (`mine=true`) | `youtube` | `GET /youtube/v3/channels?part=id,snippet,contentDetails,statistics,status,brandingSettings&mine=true` | YES | 1 unit | Google accounts without a channel return `items: []`. SocionAI handles empty discovery cleanly without fabricating a channel. |
| Brand Account Manager Roster Discovery | `youtube` | N/A | NO | N/A | Not exposed by official YouTube Data API v3 (`managedByMe=true` is CMS Content Owner partner-only). Rejected cleanly with `422 UNSUPPORTED_PROVIDER_OPERATION`. |
| Resumable Video Upload | `youtube` | `POST /upload/youtube/v3/videos?uploadType=resumable&part=snippet,status` + `PUT` chunks | YES | 1 unit (dedicated `100/day` upload bucket) | Enforces 256 KB-aligned chunks, `308 Resume Incomplete` offset recovery, max 256 GB, and `video/*` or `application/octet-stream`. |
| Unverified API Project Visibility Rule | `youtube` | `videos.list` status inspection | PARTIAL | 1 unit | Unverified Google Cloud projects (without compliance audit) have uploads forced to `private` by YouTube regardless of requested privacy. |
| Processing & Publication Verification | `youtube` | `GET /youtube/v3/videos?part=snippet,status,processingDetails,statistics` | YES | 1 unit | SocionAI never marks a video `PUBLISHED` on upload acceptance alone; waits for `processingDetails.processingStatus == 'succeeded'` and checks actual `privacyStatus`. |
| Native Scheduled Publication (`publishAt`) | `youtube` | `status.publishAt` on `videos.insert` / `videos.update` | PARTIAL | Included | Only accepted when initial `privacyStatus == 'private'` and `publishAt` is future UTC transitioning to `public`. SocionAI Celery Beat handles `unlisted` releases or un-uploaded drafts. |
| Video Metadata Update | `youtube` | `PUT /youtube/v3/videos?part=snippet,status` | YES | 50 units | Full-replacement PUT semantics: SocionAI always sends merged `title`, `description`, `tags`, `categoryId`, `privacyStatus`, `selfDeclaredMadeForKids`. |
| Video Deletion | `youtube` | `DELETE /youtube/v3/videos?id={id}` | YES | 50 units | Requires explicit human confirmation (`confirm=true`) and `POSTS_PUBLISH` permission. |
| Custom Thumbnails | `youtube` | `POST /upload/youtube/v3/thumbnails/set?videoId={id}` | YES | 50 units | Requires verified channel features (`intermediate`/`phone` verified); JPEG/PNG <= 50 MB API (<= 2 MB recommended). |
| Captions / Subtitles Upload | `youtube` | `POST /upload/youtube/v3/captions?part=snippet` | YES | 400 units (`captions.insert`) | Requires `youtube.force-ssl`. Supports `.srt`, `.vtt`, `.sbv`, `.ttml`. |
| Dedicated YouTube Shorts API | `youtube` | N/A | NO | N/A | No dedicated Shorts endpoint exists. Shorts use standard `videos.insert` with vertical `9:16` / square `1:1` video `<= 180s`; auto-flagged `is_short_candidate=True`. |
| Live Streaming (`liveBroadcasts` / `liveStreams`) | `youtube` | N/A | NO | N/A | Explicitly out of scope; rejected with `422 UNSUPPORTED_PROVIDER_OPERATION`. |
| Comments Sync & Manual Replies | `youtube` | `commentThreads.list`, `comments.list`, `comments.insert` | YES | 1 read / 50 reply | AI auto-publishing is strictly prohibited (`manual_confirm=true` required); AI suggestions save review-only drafts. |
| Comment Moderation | `youtube` | `POST /youtube/v3/comments/setModerationStatus` | YES | 50 units | Supports `published`, `heldForReview`, `rejected` (optional `banAuthor=true` on `rejected`). Requires channel owner authorization + `youtube.force-ssl`. |
| Playlist Management | `youtube` | `playlists.list/insert/update`, `playlistItems.list/insert/delete` | YES | 1 read / 50 write | Explicit confirmation required to remove items (`confirm=true`). |
| Channel & Video Analytics | `youtube_analytics` | `GET /v2/reports?ids=channel==MINE` | YES | 0 Data units (Analytics quota) | Requires distinct `yt-analytics.readonly` scope. 48–72h processing latency vs real-time Data API stats. |
| Impressions & Click-Through Rate (`CTR`) in Analytics v2 | `youtube_analytics` | Targeted `v2/reports` | NO | N/A | Unavailable in targeted Analytics API v2 queries (returns HTTP 400); only available via bulk Reporting API CSV (`channel_reach_basic_a1`). Explicitly classified in `unavailable_metrics_json`. |
| Real-time Video Feed Notifications | `youtube` | `pubsubhubbub.appspot.com/subscribe` Atom XML + `X-Hub-Signature` | YES | 0 | Push events cover new video uploads and title/description edits only (not comments or processing state). |

---

## 2. OAuth Scopes Matrix

| Scope URI | Permission Level | Required For |
| :--- | :--- | :--- |
| `openid`, `userinfo.email`, `userinfo.profile` | Identity only | Separate Google OIDC account tracking (`google_account_sub`, `google_email`, `google_name`) |
| `https://www.googleapis.com/auth/youtube.readonly` | Data API Read | Channel discovery (`channels.list`), video status, comments read, playlists read |
| `https://www.googleapis.com/auth/youtube.upload` | Data API Upload | Resumable uploads (`videos.insert`), thumbnails (`thumbnails.set`) |
| `https://www.googleapis.com/auth/youtube.force-ssl` | Data API Write / Moderate | Video metadata update/delete, captions, comment replies & moderation, playlists write |
| `https://www.googleapis.com/auth/yt-analytics.readonly` | Analytics API Read | Channel & video performance trends via YouTube Analytics API v2 (`youtube_analytics`) |
