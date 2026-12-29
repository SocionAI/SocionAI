# LinkedIn Verified API Limitations & Quotas

| Constraint | Enforcement in SocionAI |
| :--- | :--- |
| **No Native `scheduled_at` Parameter** | Rejected with `ValidationException`; SocionAI Celery Beat dispatches `SCHEDULED` rows from `linkedin_posts`. |
| **No Private Member / Corporate InMail API** | Marked `is_supported=False` in `ProviderCapability` (`messaging.private_inmail`). |
| **Member Analytics Restricted** | Blocked unless `r_member_postAnalytics` is explicitly granted (`Share on LinkedIn` is write-only). |
| **Daily Midnight-UTC Application & Member Quotas** | HTTP `429` translates to `LINKEDIN_RATE_LIMIT_EXCEEDED` with `Retry-After` integrated into `ProviderRateLimitState`; default sync cadence kept at `900s` (15m). |
| **Version Sunset Lifecycle** | `LinkedIn-Version: 202611` configurable via `Settings.LINKEDIN_API_VERSION` to track annual deprecation cutoffs. |
| **Conditional Refresh Tokens** | Handles both partner 365-day refresh grants and self-serve 60-day tokens without refresh grants (`REAUTHORIZATION_REQUIRED`). |
