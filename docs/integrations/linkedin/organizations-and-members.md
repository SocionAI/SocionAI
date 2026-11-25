# Organization Pages & Member Identity Discovery

- **Member Discovery (`GET https://api.linkedin.com/v2/userinfo`):** Replaces deprecated `r_liteprofile` and `/v2/me` for OIDC applications, persisting `urn:li:person:{sub}`, verified profile claims, and capability flags (`can_publish_member_posts`, `can_read_member_analytics`).
- **Organization Discovery (`GET /rest/organizationAcls?q=roleAssignee&state=APPROVED`):**
  - Enriches each organization with `GET /rest/organizations/{id}` and `GET /rest/networkSizes/{organizationUrn}?edgeType=COMPANY_FOLLOWED_BY_MEMBER`.
  - Records granted roles (`ADMINISTRATOR`, `CONTENT_ADMIN`, `DIRECT_SPONSORED_CONTENT_POSTER`, `ANALYST`) into `linkedin_organizations.acl_roles_json`.
  - **Fail-Closed Publishing Guard:** Company Page publishing and comment moderation are rejected (`ValidationException`) unless `acl_state == 'APPROVED'` and an eligible admin/content role is held.
- **Business Mapping:** Customers map Organization Pages or Member Profiles to Prompt 16 `Business` / `BusinessLocation` entities via `linkedin_business_mappings` mirrored into `business_integration_mappings`.
