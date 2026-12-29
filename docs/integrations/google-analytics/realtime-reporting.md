# GA4 Realtime Reporting Guide (`runRealtimeReport`)

## Operational Semantics
- Endpoint: `POST /api/v1/integrations/google-analytics/reports/realtime`
- Window: Trailing **30 minutes** (60 minutes on Analytics 360 properties).
- Date Ranges: Not supported by `runRealtimeReport`; never passed.
- Quota Separation: Consumes **Realtime** property tokens (`40,000/hr`, `200,000/day`) rather than Core historical tokens.

## Restricted Realtime Schema
- **Dimensions:** `minutesAgo`, `country`, `countryId`, `city`, `deviceCategory`, `unifiedScreenName`, `eventName`, `streamId`, `streamName`, `platform`.
- **Metrics:** `activeUsers`, `screenPageViews`, `eventCount`, `keyEvents`.

SocionAI labels Realtime tables explicitly (`is_realtime=true`) and separates them visually from processed historical reports.
