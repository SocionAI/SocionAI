# Verified Meta API Limitations & Exclusions

| Category | Item | Enforcement |
| :--- | :--- | :--- |
| **Unsupported in Official Meta API** | Posting to personal Facebook user timelines (deprecated 2018) | Blocked in schema/validator & marked `UNSUPPORTED` in registry |
| **Unsupported in Official Meta API** | Connecting `PERSONAL` Instagram accounts | Blocked during discovery, mapping & publishing (`BUSINESS`/`MEDIA_CREATOR` required) |
| **Unsupported in Official Meta API** | Editing captions of already-published Instagram posts | Blocked in `PATCH /api/v1/integrations/meta/posts/{post_id}` when an IG target is `PUBLISHED` |
| **Unsupported in Official Meta API** | Interactive link stickers / polls on Instagram Stories | Blocked in destination validator & marked `UNSUPPORTED` |
| **Unsupported in Official Meta API** | Carousel items exceeding 10 via IG Graph API (mobile allows 20) | Enforced `2 <= len(items) <= 10` on `CAROUSEL` |
| **Excluded by Scope in Prompt 19** | AI caption/image generation & automatic comment replies | Strictly excluded |
| **Excluded by Scope in Prompt 19** | WhatsApp Business messaging endpoints & webhooks | Excluded (managed separately under `whatsapp_business`) |
| **Requires Meta Governance Approval** | Multi-tenant customer data access (`Advanced Access`, `App Review`, `Business Verification`) | Surfaced explicitly in `/status`, capability metadata & UI notices |
