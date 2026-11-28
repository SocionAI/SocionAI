# GA4 Supported Dimensions & Metrics Reference (`v1beta`)

## Standard Historical Dimensions
- **Time:** `date`, `yearMonth`
- **Acquisition:** `sessionSource`, `sessionMedium`, `sessionSourceMedium`, `sessionCampaignName`, `sessionCampaignId`, `sessionDefaultChannelGroup`, `sessionGoogleAdsCampaignName`, `sessionGoogleAdsCampaignId`, `firstUserSource`, `firstUserMedium`, `firstUserDefaultChannelGroup`
- **Behavior & Geo:** `deviceCategory`, `operatingSystem`, `browser`, `country`, `countryId`, `region`, `city`, `landingPage`, `landingPagePlusQueryString`, `pagePath`, `pageTitle`, `eventName`
- **E-Commerce Items:** `itemId`, `itemName`, `itemBrand`, `itemCategory` *(requires item metrics such as `itemsPurchased` or `itemRevenue`)*

## Standard Historical Metrics
- **Users & Engagement:** `activeUsers`, `totalUsers`, `newUsers`, `returningUsers`, `sessions`, `engagedSessions`, `engagementRate`, `bounceRate`, `userEngagementDuration`, `averageSessionDuration`, `screenPageViews`, `screenPageViewsPerSession`, `eventCount`, `eventsPerSession`
- **Key Events (GA4):** `keyEvents`, `sessionKeyEventRate`, `userKeyEventRate`, `eventValue`
- **E-Commerce:** `ecommercePurchases`, `purchaseRevenue`, `totalRevenue`, `itemsPurchased`, `itemsAddedToCart`, `itemsCheckedOut`, `itemsViewed`, `itemRevenue`, `addToCarts`, `checkouts`
- **Custom Property Fields:** Dynamically permitted from synced Admin API `customDimensions` & `customMetrics` (`customEvent:*`, `customUser:*`).
