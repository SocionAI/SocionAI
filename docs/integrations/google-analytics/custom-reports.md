# GA4 Custom Reports & Saved Report Definitions

## Safety & Compatibility Architecture
Frontend applications never submit raw unvalidated Data API JSON ASTs to Google. Every custom report executes in three guarded stages:
1. **Static Schema Guard:** Blocks deprecated Universal Analytics fields (`ga:*`), raw PII (`userId`, `clientId`, `email`), and known incompatible item-vs-session pairs (`itemName` + `bounceRate`).
2. **Official Compatibility Verification:** `POST /api/v1/integrations/google-analytics/reports/custom/validate` invokes `properties/{id}:checkCompatibility`.
3. **Saved Definitions & Execution:** Validated queries can be persisted in `google_analytics_report_definitions` (`POST /reports/definitions`) and exported via `GET /exports/csv` (neutralizing CSV spreadsheet formula payloads starting with `=`, `+`, `-`, `@`).
