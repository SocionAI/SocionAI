# X (Twitter) API v2 Integration Specification

**Document ID:** `INT-X-2026-002`  
**Provider Key:** `x`  
**Auth Mechanism:** `OAUTH2_BYOK_OPTIONAL` (OAuth 2.0 PKCE `S256` + Encrypted Tenant BYOK Support)  
**Target API Version:** `v2` (`https://api.x.com/2`)  
**Default Adaptive Sync Interval:** `1800s` (30 Minutes; `300s` gated to Pro / Enterprise / BYOK)  
**Implementation Status:** Implemented across Backend, Celery Workers, Customer Portal, Tests & E2E  

---

## 1. Verified Official Endpoints & Scopes (`docs.x.com`)

| Endpoint / Protocol | Official X API v2 URI | Purpose |
| :--- | :--- | :--- |
| **OAuth 2.0 PKCE Authorize** | `https://x.com/i/oauth2/authorize` | Authorization Code Flow with PKCE (`S256`) |
| **OAuth Token / Refresh** | `POST https://api.x.com/2/oauth2/token` | Exchanges code (`2h` access token) & rotates refresh token (`offline.access`) |
| **OAuth Token Revoke** | `POST https://api.x.com/2/oauth2/revoke` | Revokes user access or refresh tokens on disconnect |
| **Authenticated User** | `GET https://api.x.com/2/users/me` | Discovers verified handle, `verified_type`, and public counts |
| **Native v2 Media Upload** | `POST /2/media/upload/initialize` -> `/{id}/append` -> `/{id}/finalize` + `GET /2/media/upload?command=STATUS` | Replaces deprecated v1.1 `upload.twitter.com/1.1/media/upload.json`; requires **`media.write`** + `tweet.write` |
| **Publish / Delete Post** | `POST /2/tweets`, `DELETE /2/tweets/:id` | Single posts, media posts, replies, quote tweets & chained sequential threads |
| **Mentions & Timeline** | `GET /2/users/:id/mentions`, `GET /2/users/:id/tweets` | Incremental sync via `since_id` capturing mentions & 30-day author metrics |
| **Recent Search (7-Day)** | `GET /2/tweets/search/recent` | Rolling 7-day public search subject to daily FinOps read caps |
| **Manual Engagement** | `POST`/`DELETE /2/users/:id/likes`, `/2/users/:id/retweets` | Operator-triggered like/unlike & repost/unrepost only |
| **Activity Webhooks** | `GET /webhooks?crc_token=...`, `POST /webhooks` (`X-Twitter-Webhooks-Signature`) | Pay-Per-Use event / Enterprise tier HMAC-SHA256 webhook verification |

- **Required OAuth 2.0 Scopes:** `tweet.read`, `tweet.write`, `users.read`, `offline.access`, `media.write`
- **Optional OAuth 2.0 Scopes:** `like.read`, `like.write`, `follows.read`

---

## 2. Pricing, Tenant BYOK & Quota Controls

- X's API platform operates on **Pay-Per-Use Credits** (`$0.005`/read, `$0.001`/owned read, `$0.015`/post, `$0.20`/link post) alongside legacy Free / Basic / Pro (`$5,000`/mo) / Enterprise tiers.
- **FinOps Rule `X-QUOTA-001`:** Tenants on Starter plans (where `integration.x.platform_credentials` is disabled) **must** supply Bring-Your-Own-Key (`byok_client_id` + `byok_client_secret`). BYOK secrets are encrypted with AES-256-GCM (unique 12-byte IV, AAD `org:{org_id}|conn:{conn_id}|byok`) and never returned in API payloads.
- **Adaptive Sync Floor:** Default sync cadence is **`1800s` (30 minutes)** — never fixed 5-minute polling — to protect read credits; Pro/Enterprise or active BYOK accounts can configure intervals down to `300s`.

---

## 3. Media, Character & Analytics Constraints

- **Text Length:** `280` weighted characters (URLs `http(s)://...` count as `23` chars) on standard accounts; `25,000` characters on X Premium (`is_premium = true`).
- **Media Upload Limits (Native v2):**
  - Images (`tweet_image`): up to **4** images (`JPEG`, `PNG`, `WebP`, static `GIF`), `<= 5 MB` each.
  - Animated GIF (`tweet_gif`): max **1** GIF, `<= 15 MB` (cannot mix with images or video).
  - Video (`tweet_video`): `MP4` or `MOV`, uploaded in `<= 5 MB` `/append` chunks, polled asynchronously via `GET /2/media/upload?command=STATUS`.
- **Analytics 30-Day Upstream Constraint:** `public_metrics` persist beyond 30 days, while author-owned `non_public_metrics` and `organic_metrics` (impressions, `url_link_clicks`, `user_profile_clicks`) expire at X after **30 days** — SocionAI persists `x_analytics_snapshots` proactively before expiration.

---

## 4. Explicitly Unsupported & Rejected Actions

| Action / Feature | Enforcement | Reason Verified in X API v2 Docs |
| :--- | :--- | :--- |
| **Deprecated v1.1 Media Upload** | Never used (`422` if attempted) | `upload.twitter.com/1.1/media/upload.json` superseded by `/2/media/upload/*`. |
| **Profile Bio/Avatar Updates** | Rejected (`422 UNSUPPORTED_PROVIDER_OPERATION`) | `1.1/account/update_profile.json` is unsupported under OAuth 2.0 v2 PKCE. |
| **Editing Published Tweets** | Rejected (`422 UNSUPPORTED_PROVIDER_OPERATION`) | Standard X API v2 does not offer arbitrary tweet mutation; use Delete & Republish. |
| **Unrestricted Archive Search** | Rejected (`422` & `is_supported=False`) | Historical search (>7 days) is Pro (`$5,000/mo`) or Enterprise only. |
| **Automated Bots / Auto-Reply** | Excluded by design | All replies, likes, and reposts require explicit human operator invocation. |

---

## 5. Sub-Documentation Index

- [Overview & Architecture](x/overview.md)
- [App Setup & Tenant BYOK](x/app-setup-and-byok.md)
- [OAuth 2.0 PKCE Authentication](x/authentication.md)
- [Accounts, Discovery & Mapping](x/accounts-and-mapping.md)
- [Publishing & Sequential Threads](x/publishing-and-threads.md)
- [Native API v2 Media Uploads](x/media-uploads.md)
- [Mentions & Manual Engagement](x/mentions-and-engagement.md)
- [7-Day Search & 30-Day Analytics](x/search-and-analytics.md)
- [Webhooks & Adaptive Sync](x/webhooks-and-sync.md)
- [API Limitations Matrix](x/api-limitations.md)
