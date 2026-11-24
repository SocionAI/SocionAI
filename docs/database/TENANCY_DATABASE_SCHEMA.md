# Tenancy Database Schema & Entity Dictionary

> **Target Engine:** PostgreSQL 16  
> **ORM Framework:** SQLAlchemy 2.0 (Full Async `asyncpg`)  
> **Migration Revision:** `20261125_0002_multi_tenant_saas_schema`  
> **Status:** Active & Implemented (Prompt 14 / Milestone 4)  

---

## 1. Schema Overview

The tenancy database subsystem consists of 12 tables structured around the core tenant boundary (`organizations`). All primary keys use UUID v4. Timestamps are timezone-aware UTC (`TIMESTAMP WITH TIME ZONE`). Soft-deletion conventions use `is_deleted: BOOLEAN` and `deleted_at: TIMESTAMP WITH TIME ZONE`.

```mermaid
erDiagram
    users ||--o{ organization_memberships : "has"
    users ||--o{ organization_audit_logs : "acts in"
    organizations ||--|| organization_settings : "configures"
    organizations ||--o{ organization_ownership_history : "tracks"
    organizations ||--o{ organization_memberships : "contains"
    organizations ||--o{ organization_invitations : "invites"
    organizations ||--o{ teams : "groups into"
    organizations ||--o| agency_profiles : "registers"
    organizations ||--o{ agency_client_relationships : "grants access"
    organizations ||--o{ organization_audit_logs : "logs"

    teams ||--o{ team_memberships : "contains"
    users ||--o{ team_memberships : "member of"

    agency_client_relationships ||--o{ agency_employee_assignments : "assigns"
    users ||--o{ agency_employee_assignments : "staffs"
```

---

## 2. Table Specifications

### 2.1 `users`
Global identity entity. Independent of any individual tenant organization.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Globally unique identifier (UUID v4) |
| `email` | `VARCHAR(255)` | `NOT NULL, UNIQUE` | Normalized lowercase email address |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Cryptographic password hash (PBKDF2-HMAC-SHA256) |
| `full_name` | `VARCHAR(255)` | `NOT NULL` | User full name |
| `avatar_url` | `VARCHAR(500)` | `NULL` | Profile avatar URL |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Login capability flag |
| `is_verified` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Email verification flag |
| `is_deleted` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Soft-delete flag |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-deletion timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | UTC creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | UTC last update timestamp |

---

### 2.2 `organizations`
Primary multi-tenant boundary.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Globally unique organization ID (UUID v4) |
| `name` | `VARCHAR(255)` | `NOT NULL` | Display name of organization |
| `legal_name` | `VARCHAR(255)` | `NULL` | Registered legal business name |
| `org_type` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'STANDARD'` | `STANDARD`, `ENTERPRISE`, or `AGENCY` |
| `tax_id` | `VARCHAR(100)` | `NULL` | Tax registration / EIN / VAT identifier |
| `website` | `VARCHAR(255)` | `NULL` | Official website URL |
| `primary_email` | `VARCHAR(255)` | `NULL` | Primary organization contact email |
| `primary_phone` | `VARCHAR(50)` | `NULL` | Primary contact phone number |
| `country` | `VARCHAR(2)` | `NOT NULL, DEFAULT 'US'` | ISO 3166-1 alpha-2 country code |
| `timezone` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'UTC'` | Standard IANA timezone string |
| `default_language` | `VARCHAR(10)` | `NOT NULL, DEFAULT 'en'` | Default language locale |
| `currency` | `VARCHAR(3)` | `NOT NULL, DEFAULT 'USD'` | ISO 4217 currency code |
| `address` | `TEXT` | `NULL` | Physical business address |
| `status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'ACTIVE'` | `ACTIVE`, `SUSPENDED`, or `ARCHIVED` |
| `is_verified` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Business verification flag |
| `created_by` | `UUID` | `NOT NULL, FK -> users(id)` | User who registered the organization |
| `is_deleted` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Soft-delete flag |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-deletion timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | UTC creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | UTC last update timestamp |

**Indexes:**
- `ix_organizations_status` on `(status)`
- `ix_organizations_created_by` on `(created_by)`
- `ix_organizations_created_at` on `(created_at DESC)`

---

### 2.3 `organization_settings`
Configurable operational parameters and feature flags.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Settings ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, UNIQUE, FK -> organizations(id) ON DELETE CASCADE` | 1:1 link to organization |
| `settings_data` | `JSONB` | `NOT NULL, DEFAULT '{}'` | Tenant configuration parameters |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | UTC creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | UTC last update timestamp |

---

### 2.4 `organization_ownership_history`
Immutable record of primary ownership transfers.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Transfer record ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Affected organization |
| `previous_owner_id` | `UUID` | `NOT NULL, FK -> users(id)` | Previous owner user ID |
| `new_owner_id` | `UUID` | `NOT NULL, FK -> users(id)` | Promoted owner user ID |
| `transferred_by` | `UUID` | `NOT NULL, FK -> users(id)` | User who initiated the transfer |
| `reason` | `VARCHAR(255)` | `NULL` | Business justification for transfer |
| `transferred_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Timestamp of ownership change |

---

### 2.5 `organization_memberships`
Links users to organizations with scoped roles.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Membership ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Tenant organization |
| `user_id` | `UUID` | `NOT NULL, FK -> users(id) ON DELETE CASCADE` | Member user account |
| `role` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'MEMBER'` | `OWNER`, `ADMIN`, `MEMBER`, `COLLABORATOR`, `VIEWER` |
| `status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'ACTIVE'` | `ACTIVE`, `INVITED`, `SUSPENDED`, `REVOKED` |
| `is_deleted` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Soft-delete flag |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-deletion timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

**Indexes & Constraints:**
- `uq_org_user_membership` on `(organization_id, user_id)`
- `ix_org_memberships_user_id` on `(user_id)`
- `ix_org_memberships_role` on `(role)`

---

### 2.6 `organization_invitations`
Cryptographically secured team and collaborator invitations.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Invitation ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Inviting organization |
| `email` | `VARCHAR(255)` | `NOT NULL` | Lowercase email address of invitee |
| `role` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'MEMBER'` | Assigned role upon acceptance |
| `token_hash` | `VARCHAR(64)` | `NOT NULL, UNIQUE` | Irreversible SHA-256 hex digest of raw token |
| `status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'PENDING'` | `PENDING`, `ACCEPTED`, `REJECTED`, `REVOKED`, `EXPIRED` |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Expiration timestamp |
| `invited_by` | `UUID` | `NOT NULL, FK -> users(id)` | User who dispatched invitation |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

**Indexes:**
- `ix_org_invitations_token_hash` on `(token_hash)`
- `ix_org_invitations_email` on `(email)`
- `ix_org_invitations_org_email_status` on `(organization_id, email, status)`

---

### 2.7 `teams`
Functional departments and groupings within an organization.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Team ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Tenant organization |
| `name` | `VARCHAR(100)` | `NOT NULL` | Team name (unique per organization) |
| `department` | `VARCHAR(100)` | `NOT NULL, DEFAULT 'Marketing'` | Department categorization |
| `description` | `VARCHAR(500)` | `NULL` | Team operational description |
| `team_lead_id` | `UUID` | `NULL, FK -> users(id)` | Optional team lead user |
| `is_deleted` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Soft-delete flag |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Soft-deletion timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

**Indexes & Constraints:**
- `uq_team_org_name` on `(organization_id, name)` (active teams)

---

### 2.8 `team_memberships`
Association between users and organization teams.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Team membership ID (UUID v4) |
| `team_id` | `UUID` | `NOT NULL, FK -> teams(id) ON DELETE CASCADE` | Target team |
| `user_id` | `UUID` | `NOT NULL, FK -> users(id) ON DELETE CASCADE` | Member user |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Assignment timestamp |

**Indexes & Constraints:**
- `uq_team_user_membership` on `(team_id, user_id)`

---

### 2.9 `agency_profiles`
Specialized attributes for organizations registered as agencies.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Agency profile ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, UNIQUE, FK -> organizations(id) ON DELETE CASCADE` | 1:1 link to agency org |
| `specialties` | `JSONB` | `NOT NULL, DEFAULT '[]'` | Marketing specialties array |
| `is_verified` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Platform agency partner verification |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

---

### 2.10 `agency_access_requests`
Requests submitted by agencies to manage client organizations.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Request ID (UUID v4) |
| `agency_org_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Requesting agency organization |
| `client_org_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Target client organization |
| `requested_by` | `UUID` | `NOT NULL, FK -> users(id)` | Agency user who submitted request |
| `requested_permissions`| `JSONB` | `NOT NULL, DEFAULT '[]'` | Requested permission scope |
| `status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'PENDING'` | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED` |
| `rejection_reason` | `VARCHAR(255)` | `NULL` | Reason provided upon rejection |
| `responded_by` | `UUID` | `NULL, FK -> users(id)` | Client user who approved/rejected |
| `responded_at` | `TIMESTAMPTZ` | `NULL` | Response timestamp |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Submission timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

---

### 2.11 `agency_client_relationships`
Authorized, permission-bounded agency access grants.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Relationship ID (UUID v4) |
| `agency_org_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Authorized agency organization |
| `client_org_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Granting client organization |
| `granted_permissions`| `JSONB` | `NOT NULL, DEFAULT '[]'` | Explicitly approved permission array |
| `restricted_business_ids`| `JSONB`| `NOT NULL, DEFAULT '[]'` | Optional business location filters |
| `status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'ACTIVE'` | `ACTIVE`, `PAUSED`, `REVOKED` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

**Indexes & Constraints:**
- `uq_agency_client_rel` on `(agency_org_id, client_org_id)`

---

### 2.12 `agency_employee_assignments`
Maps agency staff members to specific authorized client accounts.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Assignment ID (UUID v4) |
| `relationship_id` | `UUID` | `NOT NULL, FK -> agency_client_relationships(id) ON DELETE CASCADE` | Active client relationship |
| `agency_user_id` | `UUID` | `NOT NULL, FK -> users(id) ON DELETE CASCADE` | Staff member in agency |
| `assigned_role` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'COLLABORATOR'` | Scoped role within client context |
| `assigned_by` | `UUID` | `NOT NULL, FK -> users(id)` | Agency administrator who assigned |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Assignment timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Last update timestamp |

**Indexes & Constraints:**
- `uq_agency_emp_assignment` on `(relationship_id, agency_user_id)`

---

### 2.13 `organization_audit_logs`
Immutable compliance and governance audit ledger.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY` | Audit record ID (UUID v4) |
| `organization_id` | `UUID` | `NOT NULL, FK -> organizations(id) ON DELETE CASCADE` | Scoped organization |
| `actor_user_id` | `UUID` | `NULL, FK -> users(id)` | User who executed the action |
| `action` | `VARCHAR(100)` | `NOT NULL` | Action code (e.g., `membership:role_updated`) |
| `resource_type` | `VARCHAR(50)` | `NOT NULL` | Target entity type (`organization`, `membership`, etc.) |
| `resource_id` | `VARCHAR(100)` | `NULL` | Identifier of affected entity |
| `payload` | `JSONB` | `NULL` | Structured change metadata and parameter diff |
| `ip_address` | `VARCHAR(45)` | `NULL` | Client IP address |
| `user_agent` | `VARCHAR(255)` | `NULL` | Client user agent string |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT now()` | Exact timestamp of audit event |

**Indexes:**
- `ix_org_audit_org_created` on `(organization_id, created_at DESC)`
- `ix_org_audit_actor` on `(actor_user_id)`
