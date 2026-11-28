# GA4 Security, Multi-Tenancy & Compliance

## Controls Enforced
1. **PostgreSQL Row-Level Security (RLS):** All 8 `google_analytics_*` tables in migration `20261125_0016` enforce `ENABLE + FORCE ROW LEVEL SECURITY` using `app.current_organization_id`.
2. **AES-256-GCM Vault:** OAuth tokens are encrypted at rest with unique 12-byte IVs and org/connection AAD binding and never returned in DTOs.
3. **Scoped RBAC:** Dedicated permissions (`google_analytics:view`, `google_analytics:reports_run`, `google_analytics:custom_reports_manage`, `google_analytics:admin_read`, `google_analytics:exports_read`) restrict viewers/collaborators from exporting CSVs or saving scheduled reports.
4. **PII & SSRF Protection:** Blocks `userId`/`clientId`/`email` queries pre-flight (`422`) and SSRF-validates mapped `website_url` destinations.
5. **CSV Formula Neutralization:** Escapes leading `=`, `+`, `-`, `@` characters in exported cells.
