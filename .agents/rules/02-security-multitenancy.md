---
name: security-multitenancy-rules
description: Security, multi-tenant isolation, RLS enforcement, and secrets management rules.
---

# Security & Multi-Tenancy Rules

## 1. Multi-Tenant Row-Level Security (RLS)
- Every database table belonging to a tenant (e.g. organizations, posts, reviews, analytics, campaigns) MUST have a `tenant_id: UUID` column with a foreign key and index.
- PostgreSQL Row-Level Security (RLS) policies must be enabled on all tenant tables.
- FastAPI middleware must extract the authenticated tenant from the JWT/API key and set:
  ```sql
  SET LOCAL app.current_tenant_id = '<tenant_uuid>';
  ```
- No query may bypass tenant scoping.

## 2. Secrets & Credential Management
- Never hardcode API keys, client secrets, passwords, or tokens in source code.
- All third-party OAuth access tokens (Meta, LinkedIn, Google, X, etc.) must be stored encrypted at rest using AES-256-GCM.
- Secrets must be loaded exclusively through Pydantic v2 `BaseSettings` reading environment variables.

## 3. Accidental Data Loss Prevention
- Permanent prohibition against `DROP TABLE`, `TRUNCATE`, or unconstrained `DELETE` statements.
- Any operation altering database schemas or destroying records requires explicit verification and automated backup verification.
