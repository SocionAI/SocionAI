# Google Cloud Configuration for GA4 Integration

## Required APIs
Enable the following APIs in the target Google Cloud Project:
1. **Google Analytics Data API** (`analyticsdata.googleapis.com`)
2. **Google Analytics Admin API** (`analyticsadmin.googleapis.com`)

## OAuth 2.0 Credentials Setup
1. Configure OAuth Consent Screen (External/Internal) and add `https://www.googleapis.com/auth/analytics.readonly` as a non-sensitive/restricted scope per verification review.
2. Create an OAuth 2.0 Web Application Client ID and add SocionAI authorized redirect URIs (`http://localhost:3001/integrations/callback` in dev; HTTPS origin in prod).
3. Supply `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` strictly via environment variables / secret manager (never committed to git).

## Runtime Environment Variables
- `GOOGLE_ANALYTICS_DATA_API_VERSION=v1beta`
- `GOOGLE_ANALYTICS_ADMIN_API_VERSION=v1beta`
- `GOOGLE_ANALYTICS_DATA_BASE_URL=https://analyticsdata.googleapis.com`
- `GOOGLE_ANALYTICS_ADMIN_BASE_URL=https://analyticsadmin.googleapis.com`
- `GOOGLE_ANALYTICS_DEFAULT_SYNC_INTERVAL_SECONDS=3600`
- `GOOGLE_ANALYTICS_SANDBOX_SCENARIO=healthy`
