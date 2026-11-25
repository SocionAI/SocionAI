# LinkedIn Organization & Scoped Member Analytics

- **Organization Analytics (Community Management API + `rw_organization_admin`):**
  - `GET /rest/organizationalEntityShareStatistics` (`SHARE_STATS`): Organic impressions, unique impressions, clicks, likes, comments, shares, engagement rate on a **rolling 12-month window**.
  - `GET /rest/organizationalEntityFollowerStatistics` (`FOLLOWER_STATS`): Total/gained followers and professional demographic facets (industry, function, country).
  - `GET /rest/organizationPageStatistics` (`PAGE_STATS`): Total page views and unique visitors across desktop and mobile.
- **Scoped Member Analytics (`MEMBER_POST_STATS`):**
  - `GET /rest/memberCreatorPostAnalytics` is executed **only** when the restricted `r_member_postAnalytics` scope is present in `linkedin_member_profiles.granted_scopes_json`.
  - Requests for member analytics on self-serve `Share on LinkedIn` tokens (`w_member_social` only) are explicitly rejected with `ValidationException`.
