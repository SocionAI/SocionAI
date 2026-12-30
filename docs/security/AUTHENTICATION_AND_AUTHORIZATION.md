# Authentication & Authorization Architecture

**Document ID:** `SEC-AUTH-001`  
**Classification:** Identity, Credential & Access Governance  
**Standards:** OAuth 2.0, OpenID Connect (OIDC), JWT (RFC 7519), RBAC  

---

## 1. Authentication Lifecycle & Token Mechanics

```mermaid
sequenceDiagram
    autonumber
    actor User as Client Application (Web / Mobile)
    participant Auth as FastAPI Auth Module
    participant DB as PostgreSQL (users)
    participant Redis as Redis (Token Blocklist)

    User->>Auth: POST /api/v1/auth/login (email, password)
    Auth->>DB: Query user by email & verify Argon2id hash
    DB-->>Auth: User verified (ID, TenantID, Role)
    Auth->>Auth: Generate Access Token (15 min) & Refresh Token (7 days)
    Auth-->>User: Return tokens in response envelope
    
    Note over User,Auth: Subsequent Authenticated Requests
    User->>Auth: GET /api/v1/publishing/posts (Header: Bearer <AccessToken>)
    Auth->>Redis: Check if AccessToken JTI is blocklisted
    alt Token Blocklisted or Expired
        Auth-->>User: HTTP 401 Unauthorized
    else Token Valid
        Auth->>Auth: Inject tenant_id into DB session (RLS)
        Auth-->>User: HTTP 200 OK (Data Payload)
    end
```

---

## 2. Role-Based Access Control (RBAC) Permission Matrix

The platform implements fine-grained, hierarchy-aware RBAC:

| Permission Name | Super Admin | Agency Owner | Brand Manager | Content Creator | Reviewer |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `tenants:manage` | ✅ | ❌ | ❌ | ❌ | ❌ |
| `agency:clients:manage` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `channels:connect` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `posts:create_draft` | ✅ | ✅ | ✅ | ✅ | ❌ |
| `posts:approve_publish` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `reviews:view` | ✅ | ✅ | ✅ | ✅ | ✅ |
| `reviews:reply_publish` | ✅ | ✅ | ✅ | ❌ | ✅ |
| `billing:manage` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `audit_logs:read` | ✅ | ✅ | ❌ | ❌ | ❌ |


## Platform role assignment and initial access

Platform access requires both the administrator flag and a recognized explicit
role. Only a Super Admin can change another user's platform role. An
administrator cannot change their own role. Missing and unknown roles fail
closed.

The initial bootstrap endpoint requires the operator to configure
`BOOTSTRAP_ADMIN_TOKEN` and supply it in the `X-Bootstrap-Token` header.
It is disabled when the token is empty. A PostgreSQL transaction advisory
lock serializes the existence check and account creation. Remove the token
from the environment after provisioning. Use a securely generated secret and
HTTPS. Migration `20261230_0050` makes the previously effective Super Admin
role explicit for legacy administrator accounts with a null role. Review
those accounts before deployment.

## Browser session persistence

Web portals store credentials only in HttpOnly cookies. Local storage retains
only the selected organization ID and never access or refresh tokens. Session
restoration uses the existing /auth/me and /auth/refresh endpoints; request guards
and query keys use verified user identity. Native mobile continues to use
SecureStore. Same-page cookie refresh and logout operations are ordered, and
confirmed logout clears cached user data. See
[ADR-0016](../adr/0016-browser-cookie-session-persistence.md).


## Authorized organization session lifetime

After membership, delegation or other explicit authority checks, the backend binds
the verified organization UUID to its owned database session. Each new transaction
reapplies a transaction-local database setting. Session close, reset and invalidate
clear the authorized scope, while connection reset and role guards remain active.
Generic audit logging cannot choose a tenant. Registration binds its server-created
organization and commits account, organization and audit atomically. See
[ADR-0018](../adr/0018-trusted-organization-tenant-context.md) and
[ADR-0019](../adr/0019-authorized-organization-session-context.md).

Verified provider webhooks bind persistent session scope only after signature,
replay-window and database routing checks. The organization UUID comes from the
routing record, rather than an unchecked payload. Temporary local context for
signing-secret lookup does not establish remembered authorization.
