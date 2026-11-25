# Meta App Setup, Business Verification & App Review

Live multi-tenant SaaS access requires formal Meta platform governance:

1. **Standard Access vs Advanced Access:** Under **Standard Access**, API queries return data/webhooks solely for users holding an Admin, Developer, or Tester role on the Meta App. External customer organizations require **Advanced Access** per permission.
2. **Meta Business Verification:** Required in Meta Business Manager before requesting Advanced Access for business-facing publishing and moderation permissions.
3. **App Review Scopes:** Submit video walkthroughs and test credentials verifying each permission's workflow:
   - Facebook Pages: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `pages_manage_engagement`, `pages_manage_metadata`, `read_insights`.
   - Instagram via Facebook Login: `instagram_basic`, `instagram_content_publish`, `instagram_manage_comments`, `instagram_manage_insights`.
   - Instagram via Instagram Login: `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments`, `instagram_business_manage_insights`.
4. **Environment Configuration:** Populate `META_APP_ID`, `META_APP_SECRET`, and `META_WEBHOOK_VERIFY_TOKEN` via environment variables / KMS secrets manager; set `ENABLE_SANDBOX_MODE=true` for local/CI deterministic mocking.
