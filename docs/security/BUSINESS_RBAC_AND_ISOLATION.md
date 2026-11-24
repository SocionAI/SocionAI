# Business & Branch-Level RBAC & Tenant Isolation

> **Security Charter:** `AGENTS.md` Sections 1.2, 6, 12  
> **Module Location:** `apps/backend/app/core/authorization.py`, `apps/backend/app/modules/business/services.py`  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Scoped Business & Branch Authorization

`authorize_business_access` enforces fine-grained backend authorization for every business and location operation:

| Access Layer | Scope Rule |
| :--- | :--- |
| **Tenant Boundary** | `TenantContext.organization.id` must match `business.organization_id` and `location.organization_id`. |
| **PostgreSQL RLS** | Forced RLS policies filter `businesses`, `business_locations`, and `business_audit_logs` via `app.current_organization_id`. |
| **Agency Delegation** | Requires active `AgencyClientRelationship` + `AgencyEmployeeAssignment`, delegated permission, and compliance with `restricted_business_ids`. |
| **Organization Owner / Admin** | Org `OWNER` and `ADMIN` roles retain oversight across businesses within their organization. |
| **Business-Scoped Roles** | `BusinessMemberAssignment` (`location_id = NULL`) grants permissions defined in `BUSINESS_ROLE_PERMISSIONS` (`BUSINESS_OWNER`, `BUSINESS_ADMIN`, `BUSINESS_MANAGER`, `MARKETING_MANAGER`, `CONTENT_CREATOR`, `ANALYST`, `VIEWER`). |
| **Branch-Scoped Roles** | Users assigned strictly to specific branch(es) (`location_id != NULL`, e.g., `BRANCH_MANAGER`) are **explicitly denied (HTTP 403 `FORBIDDEN`)** when accessing any other branch of the same business. |

---

## 2. Plaintext Credential Prohibition

`BusinessIntegrationPlaceholder` and `IntegrationPlaceholderUpsertDTO` enforce recursive inspection (`_assert_no_secret_keys`) forbidding keys such as `access_token`, `refresh_token`, `client_secret`, `api_key`, and `password` inside `config_metadata`. Future OAuth token vaults will store credentials encrypted with AES-256-GCM and unique 96-bit IVs in a dedicated credential module.
