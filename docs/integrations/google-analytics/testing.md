# GA4 Testing & Offline Sandbox Matrix

## Deterministic Sandbox Scenarios (`GOOGLE_ANALYTICS_SANDBOX_SCENARIO` or token prefix)
- `healthy` (default): 1 Enterprise GA account, 2 GA4 properties (`USD` Web+iOS with e-commerce + Google Ads link `5556667778`; `EUR` EMEA non-ecommerce with Google Signals), Web & App streams, Custom Dimensions/Metrics, Key Events, Historical + Realtime datasets.
- `quota_exhausted`: Simulates `429 GA4_QUOTA_EXHAUSTED` (`retry_after_seconds=3600`).
- `insufficient_permissions`: Simulates `403 GA4_INSUFFICIENT_PERMISSIONS`.
- `thresholded`: Forces `subjectToThresholding=true` and `dataLossFromOtherRow=true`.
- `ecommerce_disabled`: Forces `ecommerceEnabled=false` and `0` purchase counts cleanly.
- `no_properties`: Simulates authenticated Google user without GA4 property access.
- `revoked`: Simulates `401 OAUTH_REVOKED` transitioning connection to `REAUTHORIZATION_REQUIRED`.

## Automated Test Suites
- Backend Unit & RLS: `uv run pytest apps/backend/tests/integrations/google_analytics -v`
- Customer Portal Component Tests: `pnpm --filter web-customer test`
- Live Full-Stack & Chromium E2E: `.\enterprise.ps1 -Action e2e -NoBrowser`
