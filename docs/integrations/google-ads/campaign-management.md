# Campaign Management & Type Compatibility (`google_ads`)

## Eligible Campaign Types (`AdvertisingChannelType`)

| Channel Type | Traditional AdGroup? | Compatible Bidding Strategies | Targeting & Restrictions |
| :--- | :---: | :--- | :--- |
| `SEARCH` | Yes (`SEARCH_STANDARD`, `SEARCH_DYNAMIC_ADS`) | `MANUAL_CPC`, `MAXIMIZE_CLICKS`, `MAXIMIZE_CONVERSIONS`, `MAXIMIZE_CONVERSION_VALUE`, `TARGET_CPA`, `TARGET_ROAS` | Supports RSA, positive keywords (`EXACT`/`PHRASE`/`BROAD`), negative keywords, geo/language/device/audience. Search Partner & Content Network configurable. |
| `DISPLAY` | Yes (`DISPLAY_STANDARD`) | `MANUAL_CPC`, `MANUAL_CPM`, `MAXIMIZE_CLICKS`, `MAXIMIZE_CONVERSIONS`, `TARGET_CPA` | Supports Responsive Display Ads & audience/geo/language/device targeting. Positive Search keyword match lists are disallowed. |
| `SHOPPING` | Yes (`SHOPPING_PRODUCT_ADS`) | `MANUAL_CPC`, `MAXIMIZE_CLICKS`, `TARGET_ROAS`, `MAXIMIZE_CONVERSION_VALUE` | Product feed-linked groups; positive Search text keywords unsupported. |
| `VIDEO` | Yes (`VIDEO_STANDARD`, `VIDEO_RESPONSIVE`, `VIDEO_BUMPER`) | `MANUAL_CPM`, `MAXIMIZE_CONVERSIONS`, `TARGET_CPA` | Video campaigns and placements; Search text keywords prohibited. |
| `PERFORMANCE_MAX` | **No** (`AssetGroup` only) | `MAXIMIZE_CONVERSIONS`, `MAXIMIZE_CONVERSION_VALUE`, `TARGET_CPA`, `TARGET_ROAS` | Traditional `AdGroup` creation and positive keywords are rejected (`422`); automated conversion/value bidding mandatory. |
| `DEMAND_GEN` | Yes (`DEMAND_GEN`) | `MAXIMIZE_CLICKS`, `MAXIMIZE_CONVERSIONS`, `MAXIMIZE_CONVERSION_VALUE`, `TARGET_CPA`, `TARGET_ROAS` | Visual YouTube/Discover/Gmail inventory; `MANUAL_CPC` prohibited. |

## Regulatory Requirement (`contains_eu_political_advertising`)

In Google Ads API `v25`/`v26`, `Campaign` mutations require explicit self-declaration:
- `DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING` (default explicit selection)
- `CONTAINS_EU_POLITICAL_ADVERTISING`

## SocionAI Spend-Safe Approval Workflow

- All newly created Google Ads campaigns default to **`PAUSED`** (`approval_state = "PENDING_APPROVAL"`).
- Transitioning a campaign to **`ENABLED`** (either at creation or activation) strictly requires **both**:
  1. `google_ads:budgets_approve` RBAC permission.
  2. Explicit confirmation (`confirm_spend_action = True` + acknowledgment note).
- Campaigns can link cleanly to SocionAI Business/Branch entities and surface inside SocionAI's shared cross-channel overview (`GET /api/v1/integrations/calendar` & shared reporting endpoints).
