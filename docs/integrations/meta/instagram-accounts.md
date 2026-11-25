# Instagram Professional Eligibility & Daily Quotas

- **Eligible Account Types Only:** Meta's Instagram Graph API supports only **Instagram Business (`BUSINESS`)** and **Instagram Creator (`MEDIA_CREATOR`)** accounts.
- **Explicit Personal Account Rejection:** Personal Instagram accounts (`PERSONAL`) are blocked during discovery, mapping, and publishing with clear upgrade instructions.
- **Daily Publishing Ceiling:** Checked via `GET /{ig-user-id}/content_publishing_limit` (`quota_usage` vs `config.quota_total`, typically 50–100 posts per rolling 24h window). Each Carousel counts as **1 post** against the limit. Upstream code `9` / subcode `2207042` translates cleanly into `429 IG_PUBLISHING_QUOTA_EXCEEDED`.
- **Container Creation Cap:** Instagram enforces up to 400 containers per 24h; unpublished containers expire after 24 hours.
