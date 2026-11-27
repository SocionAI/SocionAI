# X (Twitter) API v2 Verified Limitations Matrix

| Operation | Status | Technical Constraint |
| :--- | :---: | :--- |
| OAuth 2.0 PKCE + `offline.access` | Supported | Access tokens expire every 2 hours (`7200s`). |
| Native v2 Media Upload | Supported | Requires `media.write`; max 4 images (`<=5MB`), 1 GIF (`<=15MB`), chunked MP4/MOV video (`<=5MB` chunks). |
| Multi-Tweet Threads | Supported | Sequential reply chaining (`POST /2/tweets`); partial failure resumes without duplication. |
| Scoped Search (`search/recent`) | Tier-Gated | Strictly bounded to last 7 days & FinOps `daily_read_budget`. |
| Non-Public Tweet Metrics | Partial (30d) | Author-owned `non_public_metrics` expire at X after 30 days. |
| Activity Webhooks | Tier-Gated | Requires Pay-Per-Use event delivery or Enterprise webhook tier (`X_WEBHOOKS_ENABLED`). |
| Post Editing / Profile Mutations / 2006+ Archive | Unsupported | Rejected with `422 UNSUPPORTED_PROVIDER_OPERATION` (`search.historical_unrestricted`, `account.update_profile`, `posts.edit`). |
