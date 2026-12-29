# Conversion Tracking Discovery & Prerequisites

## Read-Only Conversion Action Sync

SocionAI queries Google Ads `conversion_action` resources via GAQL (`googleAds:search`):
- `conversion_action.id`, `name`, `category`, `type`, `status`, `counting_type`, `attribution_model_settings.attribution_model`, and lookback windows.
- SocionAI **never** automatically creates or edits website conversion tags, Google Tag Manager containers, or Enhanced Conversions configuration without explicit user-initiated setup.

## External Measurement Dependencies

- **Google Tag (`gtag.js`) / Google Tag Manager (GTM):** Website conversions (`WEBPAGE`) depend on correctly deployed tags on the advertiser's website.
- **Enhanced Conversions & Consent Mode v2:** First-party hashed match rates and EEA Consent Mode signals depend on site-side implementation outside Google Ads API control.
- **Scope Boundary with Google Analytics (Prompt 26):** Google Ads conversions and GA4 attribution remain cleanly separated (`google_ads` vs `google_analytics`), contributing independently to SocionAI's shared reporting layer.
