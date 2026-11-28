# GA4 Integration Troubleshooting Guide

| Error / Symptom | Likely Cause | Resolution |
|---|---|---|
| `GA4_INSUFFICIENT_PERMISSIONS` (`403`) | Connected Google account lacks Viewer/Analyst role on that property | Grant Viewer/Analyst access inside GA4 Admin or reconnect with authorized user. |
| `GA4_QUOTA_EXHAUSTED` (`429`) | Exceeded `40,000`/hr or `14,000`/project/hr Core Data API tokens | Reduce query frequency, widen sync interval, or rely on cached `google_analytics_metric_records`. |
| `subjectToThresholding: true` | Google Signals or demographics enabled on low-volume segments | Surface thresholding banner; broaden date range or drop high-cardinality dimensions. |
| Empty E-Commerce Revenue | Target GA4 stream lacks `purchase` / `items` e-commerce events | Verify `gtag.js` / GTM purchase implementation; check `ecommerce_enabled` property flag. |
| `GA4_DEPRECATED_UA_FIELD` (`422`) | Query used Universal Analytics metric (`ga:sessions`, legacy goals) | Replace with GA4 schema metric (`sessions`, `keyEvents`, `screenPageViews`). |
