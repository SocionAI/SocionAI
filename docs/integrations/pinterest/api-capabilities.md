# Verified Pinterest API v5 Capabilities, Scopes & Restrictions

> **Verification Basis:** Official Pinterest Developers API v5 specifications (`https://developers.pinterest.com/docs/api/v5/`), Pinterest OAuth 2.0 specification (`continuous_refresh`), Pinterest API Services Terms, and Trial vs Standard Access policies.

---

## 1. Capability Verification Matrix

| Capability | Provider Identifier | API Endpoint / Mechanism | Supported | Rate Limit / Tier | Notes & Verified Restrictions |
| :--- | :--- | :--- | :---: | :--- | :--- |
| OAuth 2.0 + PKCE + Rotating Refresh Tokens | `pinterest` | `www.pinterest.com/oauth/`, `POST /v5/oauth/token`, `POST /v5/oauth/token/revoke` | YES | Public OAuth | Comma-separated `scope` parameter (unlike space-delimited Google/Meta). Token exchange/revocation uses HTTP Basic Auth (`client_id:client_secret`). Continuous refresh (`continuous_refresh=true` / `refresh_on=true`) rotates `refresh_token` on every refresh; must persist immediately. |
| Account Profile Discovery | `pinterest` | `GET /v5/user_account` | YES | `org_read_rpm: 1000` | Returns `username`, `account_type` (`BUSINESS` or `PINNER`), `business_name`, `profile_image`, `website_url`, follower/board/pin counts, and `monthly_views` (where eligible). Cannot read another user's private profile. |
| Board Listing & Metadata | `pinterest` | `GET /v5/boards`, `GET /v5/boards/{board_id}`, `GET /v5/boards/{board_id}/pins` | YES | `org_read_rpm: 1000` | Cursor pagination (`bookmark`, max `page_size=250`). Secret boards require `boards:read_secret` and `pins:read_secret`. |
| Board Creation & Update | `pinterest` | `POST /v5/boards`, `PATCH /v5/boards/{board_id}` | YES | `org_write_rpm: 100` (Trial ~300/day) | Name <= 180 chars, description <= 500 chars, privacy `PUBLIC`, `PROTECTED`, or `SECRET` (`boards:write_secret`). Trial Access restricts writes to creator/sandbox boards until Standard Access approval. |
| Pin Creation & Publishing (Image URL & Base64) | `pinterest` | `POST /v5/pins` (`image_url`, `image_base64`) | YES | `org_write_rpm: 100` | Title <= 100 chars, description <= 800 chars, alt text <= 500 chars, destination URL <= 2048 chars (SSRF-validated). Trial apps are marked `is_trial_restricted=true`. |
| Carousel Pins | `pinterest` | `POST /v5/pins` (`media_source.source_type=multiple_image_urls`) | YES | `org_write_rpm: 100` | Requires strictly `2..5` items (`url` + optional `title`, `description`, `link`). |
| Video Media Upload & Video Pins | `pinterest` | 3-step `POST /v5/media` → S3 multipart POST → `GET /v5/media/{media_id}` → `POST /v5/pins` (`video_id`) | YES | `org_write_rpm: 100` | Supports MP4/MOV/M4V up to 2 GB (JPEG/PNG up to 20 MB for images; GIF upload unsupported). Step 2 AWS S3 multipart form POST **must NOT forward** Pinterest Bearer tokens. |
| Pin Listing, Update & Confirmed Delete | `pinterest` | `GET /v5/pins`, `GET /v5/pins/{id}?pin_metrics=true`, `PATCH /v5/pins/{id}`, `DELETE /v5/pins/{id}` | YES | Read/Write | Metadata PATCH edits text/destination/board only (binary media cannot be replaced). DELETE requires explicit human `confirm=true` on published Pins. |
| Pin Scheduling | `pinterest` | SocionAI Celery Beat (`SCHEDULED` → worker `POST /v5/pins`) | WORKER | Celery 60s sweep | Official Pinterest API v5 has **no native `publish_at` parameter**. Scheduling is executed cleanly by SocionAI Celery workers at the configured UTC time. |
| Business Account & Pin Analytics | `pinterest` | `GET /v5/user_account/analytics`, `GET /v5/pins/{pin_id}/analytics` | RESTRICTED | `org_analytics_rpm: 60` | Strictly requires `account_type == "BUSINESS"` (`PINNER` rejected with 422). Maximum reporting span & lookback = **90 days**. `TOTAL_COMMENTS` & `AUDIENCE_DEMOGRAPHICS` surfaced separately in `unavailable_metrics_json`. |
| Board-Level Analytics | `pinterest` | SocionAI Derived Rollup (aggregates Pin-level analytics across up to 20 synced Pins on a Board) | DERIVED | `org_analytics_rpm: 60` | Native `/v5/boards/{board_id}/analytics` does **not exist** in standard v5 API; direct calls rejected with `422 UNSUPPORTED_PROVIDER_OPERATION`. |
| Comments & Direct Messaging | `pinterest` | N/A | NO | N/A | Official Pinterest API v5 provides **no organic comment read/reply/moderation or DM endpoints** (only aggregate `TOTAL_COMMENTS` lifetime metric). Rejected with `422 UNSUPPORTED_PROVIDER_OPERATION`. |
| Organic Push Webhooks | `pinterest` | N/A | NO | N/A | Pinterest v5 webhooks cover Lead Ads only (`/v5/ad_accounts/{id}/leads/subscriptions`). Organic Pin/Board webhooks do not exist; SocionAI executes **600s bookmark-cursor polling**. |

---

## 2. OAuth 2.0 Scopes Matrix (Least Privilege)

| Scope | Category | Permission Level | Usage |
| :--- | :--- | :--- | :--- |
| `user_accounts:read` | Required Default | Read | `GET /v5/user_account` & `GET /v5/user_account/analytics` (with Business account). |
| `boards:read` | Required Default | Read | `GET /v5/boards`, `GET /v5/boards/{id}`, `GET /v5/boards/{id}/pins`. |
| `pins:read` | Required Default | Read | `GET /v5/pins`, `GET /v5/pins/{id}`, `GET /v5/pins/{id}/analytics`. |
| `pins:write` | Required Default | Write | `POST /v5/media`, `POST /v5/pins`, `PATCH /v5/pins/{id}`, `DELETE /v5/pins/{id}`. |
| `boards:write` | Optional Default | Write | `POST /v5/boards`, `PATCH /v5/boards/{id}`. |
| `boards:read_secret` | Optional Secret | Read | Inspect Secret Boards when explicitly opted-in. |
| `boards:write_secret` | Optional Secret | Write | Create/update `SECRET` privacy boards (`validate_board_payload` checks scope). |
| `pins:read_secret` | Optional Secret | Read | Read Pins placed on Secret Boards. |
| `pins:write_secret` | Optional Secret | Write | Publish Pins into Secret Boards. |

---

## 3. Trial Access vs Standard Access Prerequisites

1. **Trial Access (`PINTEREST_ACCESS_TIER=TRIAL`):**
   - Granted immediately upon app registration in Pinterest Developer Portal.
   - Restricted to creator/sandbox boards and capped (~1,000 reads/day, ~300 writes/day).
   - Pins created under Trial Access are annotated with `is_trial_restricted=True` in SocionAI so operators clearly see Trial sandbox status.
2. **Standard Access (`PINTEREST_ACCESS_TIER=STANDARD`):**
   - Requires formal Pinterest App Review (including recorded video demonstration of OAuth flow, board selection, and pin publishing).
   - Unlocks production multi-tenant writes and full org-level API quotas (`100` req/s/user, `1,000` read RPM, `100` write RPM, `60` analytics RPM).
3. **Business Account Prerequisite for Analytics:**
   - Personal `PINNER` accounts return HTTP 422 / API errors on `/v5/user_account/analytics` and `/v5/pins/{id}/analytics`; SocionAI validates `account_type == "BUSINESS"` pre-flight.
