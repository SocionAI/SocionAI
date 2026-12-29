# Ads, Creatives, Keywords & Targeting Validation

## Creative & RSA Structural Rules (`AdGroupAd`)

- **Responsive Search Ads (`RESPONSIVE_SEARCH_AD`):**
  - **Headlines:** `3..15` unique texts, each `<= 30` characters (never silently truncated).
  - **Descriptions:** `2..4` unique texts, each `<= 90` characters.
  - **Display Paths:** `path1` and `path2` each `<= 15` characters; `path2` cannot be specified without `path1` (`CANNOT_SET_PATH2_WITHOUT_PATH1`).
  - **Final URLs:** Minimum 1 `https://` URL passing SSRF/private-IP verification.
- **Responsive Display Ads (`RESPONSIVE_DISPLAY_AD`):** Requires marketing headlines (`<=30`), long headline (`<=90`), description (`<=90`), business name (`<=25`), final URL, and valid media asset references.
- **Video Responsive Ads (`VIDEO_RESPONSIVE_AD`):** Requires YouTube video asset ID/URL, headlines, descriptions, call-to-action, and final URL.

> **Policy Honesty:** API acceptance of an ad returns `policy_approval_status = "PENDING_REVIEW"`. SocionAI never marks an ad `APPROVED` solely because Google accepted the mutate payload; real review status (`APPROVED`, `APPROVED_LIMITED`, `DISAPPROVED`) is synchronized asynchronously from Google Ads.

## Keyword & Targeting Guardrails

- **Positive Keywords (`SEARCH` only):** `text` (`<=80` chars, `<=10` words) and `match_type` (`EXACT`, `PHRASE`, `BROAD`). Rejected on `PERFORMANCE_MAX`, `DISPLAY`, `SHOPPING`, and `VIDEO`.
- **Negative Keywords (`campaign_criterion` / `ad_group_criterion`):** Supported across `SEARCH`, `DISPLAY`, `SHOPPING`, and `VIDEO` (account/campaign exclusions).
- **Structured Targeting:** Supports geo locations (`geo_target_constant`), languages (`language_constant`), devices (`MOBILE`, `DESKTOP`, `TABLET`, `CONNECTED_TV`), and audience segments validated per campaign type.
