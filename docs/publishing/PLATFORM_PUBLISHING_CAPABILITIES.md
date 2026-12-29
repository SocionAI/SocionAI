# Platform Publishing Capabilities & Limitations Matrix

All publishing adapters implement `PublishingChannelAdapterPort` (`apps/backend/app/modules/publishing/ports.py`) inside `apps/backend/app/modules/publishing/channel_adapters.py` by delegating strictly to verified Prompt 18–24 channel modules.

| Platform (`provider_key`) | Supported Formats | Native Scheduling Used? | Hard Limitations Enforced Pre-Flight |
| :--- | :--- | :--- | :--- |
| **`google_business_profile`** | `STANDARD`, `EVENT`, `OFFER` local posts with photo attachments (`<= 1,500` chars) | SocionAI Worker | Verified + non-suspended GBP location required; `EVENT` requires `event_payload`; video localPosts rejected |
| **`facebook`** | Page `TEXT`, `LINK`, `PHOTO`, `MULTI_PHOTO`, `VIDEO`, `REELS` (`<= 63,206` chars) | SocionAI Worker | Personal Facebook profile posting blocked (`422` explicit refusal — Graph API unsupported since 2018) |
| **`instagram`** | Professional `BUSINESS` / `MEDIA_CREATOR` `PHOTO`, `CAROUSEL` (`<= 10`), `REELS` (`<= 2,200` chars) | SocionAI Worker | Personal accounts blocked; requires >=1 image/video; image <= 8 MB; Stories interactive link stickers rejected |
| **`linkedin`** | Company Page & authorized Member `TEXT`, `ARTICLE`, `IMAGE`, `MULTI_IMAGE` (`<= 20`), `VIDEO`, `DOCUMENT` (`<= 3,000` chars) | SocionAI Worker | `use_native_linkedin_scheduling` rejected (unsupported by `/rest/posts`); Member requires `w_member_social` scope; image <= 5 MB |
| **`x`** | Single Post (`280` weighted chars Standard / `25,000` Premium), Multi-tweet `THREAD` (`2..25` segments), up to 4 images or 1 GIF/video | SocionAI Worker | Prohibits mixing video & images; `t.co` URL weighted at 23 chars; BYOK / X API tier limits respected |
| **`youtube`** | Video / Short upload via resumable S3 session (`title <= 100`, `description <= 5,000`, `private` / `unlisted` / `public`) | SocionAI Worker / Processing Poller | Requires at least one staged `VIDEO` asset; standalone images blocked; `UPLOADING` reconciles processing completion |
| **`pinterest`** | Static `image_url` Pin, Carousel, or staged `/v5/media` `VIDEO` Pin (`title <= 100`, `description <= 800`) | SocionAI Worker | Requires selecting an existing `PinterestBoard` (`board_db_id`) & `pins:write` OAuth scope; Trial tier daily caps apply |
| **`whatsapp_business`** | Cloud API `template` dispatch using Meta `APPROVED` templates to `OPTED_IN` contacts | SocionAI Worker | Arbitrary AI or promotional free-form broadcasts outside 24h CSW are strictly rejected pre-flight and server-side |

> **Honesty Statement:** All integration dispatches in automated CI and local Docker run against deterministic channel sandbox adapters unless valid live platform OAuth client credentials and `ENABLE_SANDBOX_MODE=false` are configured per tenant.
