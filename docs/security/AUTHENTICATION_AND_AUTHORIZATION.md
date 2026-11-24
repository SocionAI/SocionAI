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
