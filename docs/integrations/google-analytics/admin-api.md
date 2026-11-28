# GA4 Admin API v1beta Metadata & Safety Guard

## Read-Only Admin Endpoints
- `GET /api/v1/integrations/google-analytics/properties/{property_db_id}/streams` — Lists discovered `WEB_DATA_STREAM` (`G-...`), `IOS_APP_DATA_STREAM`, and `ANDROID_APP_DATA_STREAM` streams.
- `GET /api/v1/integrations/google-analytics/properties/{property_db_id}/admin-metadata` — Returns custom dimensions, custom metrics, designated key events, `googleAdsLinks`, and `dataRetentionSettings`.

## Configuration Mutation Protection
- Default OAuth consent requests `analytics.readonly` only.
- `POST /api/v1/integrations/google-analytics/properties/{property_db_id}/admin-mutate` enforces two gates:
  1. `confirm_admin_change=true` (`422 GA4_ADMIN_CONFIRMATION_REQUIRED`)
  2. `https://www.googleapis.com/auth/analytics.edit` present in connection scopes (`403 GA4_EDIT_SCOPE_REQUIRED`).
