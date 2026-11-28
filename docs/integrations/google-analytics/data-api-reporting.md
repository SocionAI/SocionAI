# GA4 Data API v1beta Standard Reporting Guide

## Implemented Reporting Endpoints
| Preset | Endpoint | Primary GA4 Metrics |
|---|---|---|
| Overview | `POST /reports/standard` | `activeUsers`, `newUsers`, `sessions`, `screenPageViews`, `engagementRate`, `averageSessionDuration`, `keyEvents` |
| Acquisition | `POST /reports/acquisition` | `sessionDefaultChannelGroup`, `sessionSource`, `sessionMedium`, `sessionCampaignName`, `firstUserSource`, `firstUserMedium` |
| Engagement | `POST /reports/engagement` | `pagePath`, `pageTitle`, `landingPage`, `deviceCategory`, `country`, `city`, `screenPageViews`, `userEngagementDuration` |
| Key Events | `POST /reports/conversions` | `eventName`, `keyEvents`, `eventCount`, `eventValue`, `sessionKeyEventRate` |
| E-Commerce | `POST /reports/ecommerce` | `itemName`, `itemCategory`, `itemsViewed`, `itemsAddedToCart`, `itemsCheckedOut`, `itemsPurchased`, `itemRevenue` |

## Freshness, Thresholding & Currency Honesty
- Processed GA4 reports carry up to **24–48h processing latency**.
- Responses expose `subjectToThresholding`, `samplingMetadatas`, and `dataLossFromOtherRow`.
- Monetary metrics (`purchaseRevenue`, `itemRevenue`, `eventValue`) store and return the property's exact `currency_code` and are never summed across multi-currency properties.
- E-commerce metrics assume purchase/item tagging on the target site and return clean empty/zero rows when unconfigured.
