# Meta (Facebook & Instagram) Integration Architecture

**Document ID:** `INT-META-001`  
**Classification:** Official Third-Party Channel Specification  
**API Target:** Meta Graph API v21.0 & Instagram Graph API  
**Lifecycle Status:** MVP Core Channel  

---

## 1. Meta Graph API Structure

Integration with Meta covers two primary networks through a unified Graph API:
1. **Facebook Pages API:** Publishing status updates, photos, videos, and monitoring page comments.
2. **Instagram Graph API (Professional Accounts):** Publishing single images, carousels, Reels, and managing Instagram comments and media insights.

---

## 2. Permissions & App Review Requirements

To access production Meta APIs commercially, the application must pass **Meta App Review** for the following permissions:

| Permission Name | Operational Purpose |
| :--- | :--- |
| `pages_show_list` | Discover all Facebook Pages managed by the user. |
| `pages_read_engagement` | Read posts, comments, reactions, and page metrics. |
| `pages_manage_posts` | Create, schedule, and publish posts on behalf of the Page. |
| `instagram_basic` | Retrieve Instagram business account metadata and media. |
| `instagram_content_publish` | Publish single photos, carousel albums, and Reels directly to Instagram. |
| `instagram_manage_comments` | Read and reply to comments on Instagram posts. |
| `instagram_manage_insights` | Ingest reach, impressions, follower demographics, and video view time. |

---

## 3. Publishing Limits & Media Constraints

### Instagram Content Publishing Limitations:
- **Daily Publishing Quota:** Meta enforces a hard ceiling of **50 posts per 24 hours** per connected Instagram Professional account.
- **Image Specifications:** Aspect ratio must be between `4:5` (portrait) and `1.91:1` (landscape). Max file size: 8 MB.
- **Carousel Publishing:** Between 2 and 10 media items (images or video). Requires a 2-step container creation protocol (`POST /{ig-user-id}/media` with `is_carousel_item=true`, followed by container publish).
- **Reels Specifications:** Aspect ratio `9:16`, duration between 3 seconds and 15 minutes, format MP4/MOV.

---

## 4. Confirmed vs Unsupported Capabilities

### Confirmed Capabilities:
- ✅ Publish Facebook Page text, photo, video, and link posts.
- ✅ Publish Instagram feed photos, multi-image carousels, and video Reels.
- ✅ Ingest Facebook and Instagram comments in real time via webhooks.
- ✅ Ingest daily engagement insights and video retention curves.

### Unsupported / Prohibited Capabilities:
- ❌ **Personal Facebook Profiles:** Meta completely deprecated personal profile publishing via API in 2018. Only Facebook Pages and Groups are supported.
- ❌ **Instagram Stories with Interactive Link Stickers:** The Instagram Graph API allows basic Story image/video uploads but does not support adding native interactive sticker links via API.
- ❌ **Post Editing:** Instagram media captions cannot be edited via the API once published.
