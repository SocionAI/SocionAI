# GA4 & Google Ads Attribution Relationship Guide

## Verified Linkage & Separation Rules
- **Separate Providers:** `google_analytics` (Prompt 26) and `google_ads` (Prompt 25) keep independent OAuth grants, scopes, models, and schedules.
- **Link Discovery:** Admin API v1beta `properties/{id}/googleAdsLinks` discovers linked Google Ads customer IDs.
- **Attribution Provenance (`GET /reports/google-ads-attribution`):**
  - Displays GA4 paid campaign sessions, engaged sessions, landing page views, `keyEvents`, and `advertiserAdClicks`/`advertiserAdCost` alongside matched SocionAI `GoogleAdsCampaign` metadata.
  - **No Double Counting:** GA4 uses cross-channel data-driven web session attribution, whereas Google Ads uses ad-click conversion attribution. SocionAI never sums GA4 Key Events and Google Ads Conversions into a combined figure.
