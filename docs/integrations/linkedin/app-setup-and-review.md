# LinkedIn App Setup, Product Separation & Review

LinkedIn enforces strict separation across developer products inside the LinkedIn Developer Portal:

1. **Sign In with LinkedIn using OpenID Connect (Self-Serve):** Scopes `openid`, `profile`, `email` -> `/v2/userinfo`.
2. **Share on LinkedIn (Self-Serve):** Scope `w_member_social` -> create/delete posts for the authenticated member (`MEMBER_SHARE_OIDC` profile). Write-only; excludes analytics and typically omits refresh tokens.
3. **Community Management API (Gated Partner Product):** Scopes `rw_organization_admin`, `r_organization_social`, `w_organization_social`, `r_member_postAnalytics`.
   - **Development Tier:** Tight daily quotas; must advance to Standard Tier within **12 months** or access is revoked.
   - **Standard Tier:** Production scale after business legal verification, marketing compliance review, and screencast demo approval.
   - LinkedIn commonly requires keeping **Community Management API** in its own dedicated LinkedIn Developer App ID separate from self-serve consumer OIDC apps.
