# GA4 Account, Property & Multi-Website Mapping Setup

## Discovery Pipeline
On OAuth callback or `POST /api/v1/integrations/google-analytics/discover`, SocionAI queries `accountSummaries.list` (paginated) and inspects per-property metadata. Properties where the authenticated Google account lacks Viewer/Analyst roles are flagged cleanly (`has_insufficient_permissions=true`, `access_status=INSUFFICIENT_PERMISSIONS`) rather than crashing the sync.

## Business, Branch & Website Mapping
`POST /api/v1/integrations/google-analytics/mappings` links a `GoogleAnalyticsProperty` to:
- `business_id` (verified via `authorize_business_access`)
- `location_id` (optional SocionAI Branch)
- `website_url` (SSRF-validated HTTPS URL)
- `app_identifier` (optional iOS/Android app bundle ID)

Multiple properties may be mapped per Business up to subscription plan allowance (`ga4.properties.max`).
