# Troubleshooting Google Ads Integration

| Error Code / Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| `TEST_ACCOUNT_ONLY` / Production account rejected | Google Cloud Project only holds `TEST` access level (post-Sep 2026 project-level tier). | Apply for **Explorer**, **Basic**, or **Standard** access in Google Cloud Console -> Google Ads API Overview. |
| `USER_PERMISSION_DENIED` / `CUSTOMER_NOT_ENABLED` | OAuth user lacks access to child customer or `login-customer-id` is missing/wrong. | Connect with the managing MCC user and verify `login_customer_id` is set to the MCC ID. |
| Refresh token expires every 7 days | Google Cloud OAuth Consent Screen is still in `"Testing"` publishing mode. | Move OAuth Consent Screen to `"In Production"` and complete Google verification for `adwords` scope. |
| `CANNOT_SET_PATH2_WITHOUT_PATH1` | RSA specifies `path2` while `path1` is blank. | Populate `path1` whenever `path2` is provided (both `<=15` chars). |
| `OPERATION_NOT_PERMITTED_FOR_CAMPAIGN_TYPE` | Incompatible bidding (`MANUAL_CPC` on PMax) or keyword ad group created on `PERFORMANCE_MAX`. | Match campaign channel rules in [campaign-management.md](./campaign-management.md). |
| `WHITELIST_CURRENCY_MISMATCH` / Mixed currency error | Aggregating metrics across accounts with different `currency_code` values (`USD` vs `EUR`). | Query reports per customer ID or group totals separately per currency. |
