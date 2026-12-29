# Tenant Isolation, Authorization & Scoped RBAC Architecture

> **Security Charter:** `AGENTS.md` Sections 1.2, 6, 12, 13  
> **Brand Identity:** SocionAI ("Ensuring Your Success, Always.")  
> **Status:** Active & Implemented (Prompt 14 / Milestone 4)  

---

## 1. Prime Directive: Zero Cross-Tenant Leakage

Cross-tenant data contamination is the most critical threat in a multi-tenant SaaS platform. The architecture enforces tenant isolation through defense-in-depth across three decoupled enforcement layers:

1. **Protocol Layer (JWT & Header Guard):** Extract verified `user_id` from cryptographically signed JWT. Validate `X-Organization-ID` against verified memberships or active agency delegations.
2. **Application Layer (FastAPI `TenantContext` & RBAC Guard):** Derive immutable `TenantContext` on each request. Never trust client-supplied tenant IDs. Enforce fine-grained permission checks via `require_permission(permission)`.
3. **Database Layer (PostgreSQL Row-Level Security):** Inject `app.current_organization_id` into the transaction context (`SET LOCAL app.current_organization_id = :org_id;`). PostgreSQL policies filter tenant data unconditionally.

```mermaid
flowchart TD
    REQ["Inbound Client Request<br/>Authorization: Bearer &lt;JWT&gt;<br/>X-Organization-ID: &lt;UUID&gt;"]
    AUTHN["FastAPI get_current_user<br/>Verify HMAC-SHA256 signature<br/>Validate expiration & active flag"]
    TENANT["FastAPI get_current_tenant_context<br/>Verify direct OrganizationMembership OR<br/>Verify active AgencyEmployeeAssignment"]
    
    DB_SESSION["Database Transaction Session<br/>SET LOCAL app.current_organization_id = :org_id;"]
    
    GUARD["require_permission(permission)<br/>Check role_has_permission() or<br/>delegated_permissions"]
    
    EXEC["Service Layer Execution<br/>Query filtered automatically by RLS"]

    REQ --> AUTHN
    AUTHN --> TENANT
    TENANT -->|Valid Context| DB_SESSION
    DB_SESSION --> GUARD
    GUARD -->|Authorized| EXEC
    
    TENANT -->|Unassociated User| DENY_403["HTTP 403 CROSS_TENANT_ACCESS_DENIED"]
    GUARD -->|Missing Permission| DENY_PERM["HTTP 403 FORBIDDEN"]
```

---

## 2. PostgreSQL Row-Level Security (RLS) Specification

All tenant-scoped tables must enforce PostgreSQL Row-Level Security with the session context variable `app.current_organization_id`:

```sql
-- Enable and force Row-Level Security
ALTER TABLE <tenant_table> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <tenant_table> FORCE ROW LEVEL SECURITY;

-- Create mandatory tenant isolation policy
CREATE POLICY tenant_isolation_policy ON <tenant_table>
    FOR ALL
    USING (organization_id = current_setting('app.current_organization_id', true)::uuid)
    WITH CHECK (organization_id = current_setting('app.current_organization_id', true)::uuid);
```

### Connection Pool Safety (`DISCARD ALL` / `RESET ALL`)
Because database connections are pooled via `asyncpg` and PgBouncer, connection checkout/checkin hooks ensure `SET LOCAL` is scoped strictly to the current transaction. When a transaction completes (`COMMIT` or `ROLLBACK`), the local setting is automatically discarded, preventing dirty tenant variable leakage to subsequent requests.

---

## 3. Scoped Role-Based Access Control (RBAC) Matrix

The system implements 5 hierarchical organization roles. Atomic permissions are defined in `app.core.authorization.Permission`:

| Atomic Permission Code | Action Description | `OWNER` | `ADMIN` | `MEMBER` | `COLLABORATOR` | `VIEWER` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `org:view` | View organization details & settings | Yes | Yes | Yes | Yes | Yes |
| `org:update` | Update organization settings & metadata | Yes | Yes | No | No | No |
| `org:suspend` | Suspend / reinstate organization | Yes | No | No | No | No |
| `org:transfer_ownership` | Transfer primary organization ownership | Yes | No | No | No | No |
| `org:delete` | Soft-delete & archive organization | Yes | No | No | No | No |
| `members:view` | List members and active invitations | Yes | Yes | Yes | No | No |
| `members:invite` | Send organization invitations | Yes | Yes | No | No | No |
| `members:manage` | Change member roles | Yes | Yes | No | No | No |
| `members:remove` | Remove members from organization | Yes | Yes | No | No | No |
| `teams:view` | View teams and team rosters | Yes | Yes | Yes | Yes | No |
| `teams:manage` | Create, update, delete teams & assign | Yes | Yes | No | No | No |
| `agency:request` | Agency submits client access requests | Yes | Yes | No | No | No |
| `agency:manage` | Client approves, rejects, revokes agency | Yes | Yes | No | No | No |
| `agency:assign` | Agency assigns staff to client relationship | Yes | Yes | No | No | No |
| `audit:read` | Inspect organization audit logs | Yes | Yes | No | No | No |
| `posts:view` | View drafts, scheduled, & published posts | Yes | Yes | Yes | Yes | Yes |
| `posts:publish` | Publish posts to connected social channels | Yes | Yes | Yes | Yes | No |
| `analytics:view` | View performance analytics & insights | Yes | Yes | Yes | No | Yes |

---

## 4. Agency Delegation & Scoped Principle of Least Privilege

An agency managing a client organization operates under strict delegated boundaries:
1. **Explicit Request & Approval:** An agency cannot view client data until the client organization explicitly approves an `AgencyAccessRequest`.
2. **Permission Boundary Whitelist:** The client specifies `granted_permissions` (e.g., `["posts:publish", "posts:view"]`). Even if an agency employee is assigned the `ADMIN` role within the agency, their effective permissions in the client context CANNOT exceed the client's `granted_permissions`.
3. **Location Filtering:** Clients can supply `restricted_business_ids` to restrict the agency's visibility to specific retail branches or brands.
4. **Instant Revocation:** The client organization can revoke access at any time via `DELETE /api/v1/organizations/{org_id}/agencies/{agency_org_id}`.

---

## 5. Token Cryptography & Secret Handling

### Password Hashing
- Algorithm: **PBKDF2-HMAC-SHA256** with 600,000 iterations and a unique 16-byte cryptographically random salt per user (`os.urandom(16)`).
- Storage format: `pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`.

### JWT Access Tokens
- Algorithm: **HMAC-SHA256** (`HS256`).
- Payload contains `sub: <user_id>`, `iat`, `exp`, and `jti` (unique UUID per token to facilitate revocation).
- Expiration: Configurable (default 15 minutes for access tokens; 7 days for refresh tokens).

### Invitation Tokens
- Raw Token: Cryptographically secure 32-byte URL-safe string (`secrets.token_urlsafe(32)`).
- Stored Value: **Irreversible SHA-256 hex digest (`hashlib.sha256(raw_token.encode()).hexdigest()`)**.
- Security Property: Even if the database is completely compromised, raw invitation tokens cannot be recovered or used to join organizations.
