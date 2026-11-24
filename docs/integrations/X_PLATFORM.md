# X (formerly Twitter) Platform Integration Architecture

**Document ID:** `INT-X-001`  
**Classification:** Official Third-Party Channel Specification  
**API Target:** X API v2  
**Lifecycle Status:** MVP Core Channel  

---

## 1. X API v2 Endpoints & Media Protocol

X operates under its modern **API v2** architecture for post management, while utilizing the media upload protocol for attachments:

- **Post Creation:** `POST https://api.twitter.com/2/tweets`
- **Post Deletion:** `DELETE https://api.twitter.com/2/tweets/:id`
- **User Mentions & Timeline:** `GET https://api.twitter.com/2/users/:id/mentions`
- **Media Upload Ingress:** `POST https://upload.twitter.com/1.1/media/upload.json` (Chunked upload for video and GIF).

---

## 2. Commercial Pricing Tiers & Quota Realities

X enforces strict commercial pricing tiers that directly impact multi-tenant SaaS economics:

| Access Tier | Cost / Month | Tweet Write Limit | Read Request Limit | SaaS Suitability |
| :--- | :--- | :--- | :--- | :--- |
| **Free Tier** | Free | 1,500 Tweets / mo | Zero search / mentions | Internal dev testing only. |
| **Basic Tier** | \$100 / mo | 3,000 Tweets / mo (User context) | 50,000 requests / mo | SMB single-tenant or low-volume. |
| **Pro Tier** | \$5,000 / mo | 300,000 Tweets / mo | 1,000,000 requests / mo | Commercial SaaS & Multi-client agencies. |
| **Enterprise** | Custom (\$42k+/mo) | Unlimited / Custom | High-volume streaming firehose | Large enterprise deployments. |

> [!WARNING]
> **FinOps Architectural Rule (`X-QUOTA-001`):**  
> Because X API costs are substantial, the platform implements a pass-through policy: Commercial SaaS tenants on Starter tiers use tenant-provided X API keys (Bring Your Own Key) or pay a premium platform add-on fee to cover pooled Pro tier quotas.

---

## 3. Rate Limits & Publishing Rules

- **Write Concurrency:** 50 Tweet creations per 15-minute window per user token.
- **Character Count:** 280 characters for standard accounts; up to 25,000 characters for verified X Premium accounts.
- **Threaded Posts:** Threaded tweets are published sequentially: Tweet 1 is created ➔ Post ID is captured ➔ Tweet 2 is created with `reply: { in_reply_to_tweet_id: "<id_1>" }`.

---

## 4. Confirmed vs Unsupported Capabilities

### Confirmed Capabilities:
- ✅ Publish single short-form tweets and multi-tweet sequential threads.
- ✅ Attach up to 4 images or 1 video (MP4 up to 140s) per tweet.
- ✅ Ingest public brand mentions and monitor engagement metrics (likes, retweets, replies).
- ✅ Delete published tweets created by the platform.

### Unsupported Capabilities:
- ❌ **Unrestricted Historical Search:** Searching arbitrary past tweets is strictly restricted to high-cost Pro and Enterprise tiers.
- ❌ **Tweet Editing:** The API does not support post-publish editing unless the connected account holds an active X Premium subscription.
