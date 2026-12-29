# Google Business Profile — Accounts, Locations & Mapping Model

---

## 1. Discovery Flow

1. `POST /api/v1/integrations/google-business-profile/accounts/discover` calls Account Management API v1 (`GET /v1/accounts`) with `pageToken` pagination.
2. Each Google account (`PERSONAL` or `LOCATION_GROUP`) is persisted in `google_business_accounts` (`google_account_name = "accounts/{id}"`).
3. For each account, Business Information API v1 (`GET /v1/{account_name}/locations`) retrieves locations using explicit `readMask` and stores normalized snapshots inside `google_business_locations`, including `google_v4_location_path` (`accounts/{acctId}/locations/{locId}`) for v4 operations.

## 2. Verification & Operational Eligibility Flags

SocionAI inspects Google's `metadata` and verification state to compute explicit safety flags:
- `is_verified`, `verification_status`, `voice_of_merchant_state`, `is_suspended`, `is_duplicate`.
- Write eligibility booleans (`can_modify_info`, `can_reply_reviews`, `can_publish_posts`) are only `true` when `is_verified=true` and `is_suspended=false`.

## 3. Mapping Hierarchy & Multi-Tenant Safety

```text
Organization (RLS Boundary)
 └── SocionAI Business
      └── Optional SocionAI BusinessLocation (Branch)
           ▲
           │ GoogleBusinessLocationMapping (1 active mapping per GBP Location)
           │  + linked BusinessIntegrationMapping (Prompt 17)
           ▼
      GoogleBusinessLocation  ◀──  GoogleBusinessAccount  ◀──  IntegrationConnection
```

- Agency delegates with `restricted_business_ids` can only discover/inspect GBP locations mapped to authorized client businesses via `authorize_business_access()` and Prompt 17 mapping checks.
