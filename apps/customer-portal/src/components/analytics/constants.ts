export type AnalyticsSubView =
  | "unified"
  | "platforms"
  | "campaigns"
  | "content"
  | "agency"
  | "reports";

export const ANALYTICS_PLATFORMS: Array<{ key: string; label: string }> = [
  { key: "gbp", label: "Google Business" },
  { key: "facebook", label: "Facebook" },
  { key: "instagram", label: "Instagram" },
  { key: "linkedin", label: "LinkedIn" },
  { key: "x", label: "X (Twitter)" },
  { key: "youtube", label: "YouTube" },
  { key: "pinterest", label: "Pinterest" },
  { key: "whatsapp", label: "WhatsApp" },
  { key: "google_ads", label: "Google Ads" },
  { key: "google_analytics", label: "Google Analytics 4" },
];

export const ANALYTICS_TIMEZONES = [
  "UTC",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Europe/London",
  "Asia/Kolkata",
];

export const REPORT_METRICS = [
  "impressions",
  "reach",
  "engagement",
  "engagement_rate",
  "followers",
  "followers_gained",
  "profile_views",
  "website_clicks",
  "clicks",
  "calls",
  "direction_requests",
  "reviews_count",
  "average_review_rating",
  "sessions",
  "users",
  "leads",
  "conversions",
  "spend",
  "cpc",
  "cpl",
  "roas",
];
