# Budgets, Micros Currency Math & Bidding Strategies

## Exact Micros Representation

Google Ads API represents monetary amounts in **micros**, where `1,000,000 micros = 1 unit` of the account's currency:
- `$25.00 USD = 25,000,000 micros`
- `$0.50 USD = 500,000 micros`

SocionAI stores exact 64-bit `BigInteger` `amount_micros` on `google_ads_budgets` and `cost_micros` on `google_ads_performance_records`, avoiding floating-point rounding drift during aggregation.

> **Important Spend Disclaimer:** SocionAI budget values are target daily **configuration caps** synced to Google Ads (`CampaignBudget`). Depending on Google Ads overdelivery rules (up to 2x daily budget on individual days within a monthly billing limit), actual advertising spend is governed by Google Ads billing systems, not SocionAI local counters.

## Spend-Affecting Confirmation & Ceilings

- Increasing an existing budget (`amount_micros > current_micros`) or activating a `PAUSED` campaign to `ENABLED` requires explicit `confirm_spend_action=True` and `GOOGLE_ADS_BUDGETS_APPROVE` RBAC permission.
- Tenant/global safety guard (`GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS`, optional per-mapping override `max_daily_budget_micros`) blocks runaway budget mutations above configured ceilings.
- All automated tests run exclusively in sandbox mode (`PAUSED` by default; zero real ad spend).

## Supported Bidding Strategies & Channel Validation

- `MAXIMIZE_CLICKS` (`TARGET_SPEND`)
- `MAXIMIZE_CONVERSIONS` (optional `target_cpa_micros`)
- `MAXIMIZE_CONVERSION_VALUE` (optional `target_roas`)
- `TARGET_CPA`
- `TARGET_ROAS`
- `MANUAL_CPC` (blocked on `PERFORMANCE_MAX` and `DEMAND_GEN`)
- `MANUAL_CPM` (restricted to `DISPLAY` / `VIDEO`)
- `COMMISSION` is rejected as deprecated in modern Google Ads API versions.
