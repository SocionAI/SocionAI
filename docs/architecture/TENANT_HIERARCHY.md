# Tenant Hierarchy & Multi-Tenancy Architecture

> **Target Systems:** Enterprise AI Business Growth & Marketing Automation Platform  
> **Brand Identity:** SocionAI ("Ensuring Your Success, Always.")  
> **Architecture Model:** Polyglot Monorepo & In-Process Modular Monolith  
> **Tenancy Model:** Multi-Tenancy Architecture — Dual Internal Enterprise + Commercial Multi-Tenant SaaS + Sandbox Mode  
> **Status:** Active & Implemented (Prompt 14 / Milestone 4)  

---

## 1. Architectural Overview & Prime Boundary

In this platform, an **Organization (`Organization`)** is the primary, non-negotiable **Tenant Boundary**:
- Every customer entity (corporate enterprise, small business, franchise headquarters, or marketing agency) operates as an independent Organization.
- All core business entities (locations, campaigns, posts, review threads, team structures, audit trails, and subscription ledgers) are partitioned by `organization_id: UUID`.
- Cross-tenant data leaks are permanently prohibited at both the application tier (via `TenantContext` resolution) and the database tier (via PostgreSQL Row-Level Security `app.current_organization_id`).

```mermaid
flowchart TD
    subgraph Platform["Enterprise Multi-Tenant SaaS Platform (Multi-Tenancy Architecture)"]
        ORG_STD["Standard Client Organization<br/>(Primary Tenant Boundary)"]
        ORG_ENT["Enterprise Organization<br/>(Dedicated Schema / SAML SSO)"]
        ORG_AGY["Agency Organization<br/>(org_type = 'AGENCY')"]
    end

    subgraph InternalOrg["Organization Internal Hierarchy"]
        SETTINGS["Organization Settings & Metadata"]
        TEAMS["Teams & Functional Departments<br/>(Growth, Creative, Support)"]
        MEMBERS["User Memberships & Scoped Roles<br/>(OWNER, ADMIN, MEMBER, COLLABORATOR, VIEWER)"]
        AUDIT["Immutable Audit Trail<br/>(Actor, Action, Resource, Diff)"]
    end

    subgraph Delegation["Explicit Agency-Client Delegation Layer"]
        REL["AgencyClientRelationship<br/>(status = 'ACTIVE')<br/>granted_permissions: [...]<br/>restricted_business_ids: [...]"]
        ASSIGN["AgencyEmployeeAssignment<br/>(agency_user_id ➔ client relationship)<br/>assigned_role: 'COLLABORATOR'"]
    end

    ORG_STD --> InternalOrg
    ORG_AGY --> Delegation
    Delegation -.->|"Permission-Bounded Access"| ORG_STD
```

---

## 2. Five-Tier Structural Hierarchy

The platform implements a structured 5-tier entity hierarchy:

```text
Tier 1: Global Identity Tier (User)
  └── Tier 2: Organization / Tenant Tier (Organization, OrganizationSettings)
        ├── Tier 3: Internal Organization Structure (Teams, TeamMemberships)
        ├── Tier 4: Scoped Membership & Access Control (OrganizationMembership, Invitations)
        └── Tier 5: External Relationship Delegation (AgencyProfile, AgencyClientRelationship, AgencyEmployeeAssignment)
```

### Tier 1: Global Identity Tier (`User`)
- A single physical user account identified by a global `id: UUID` and validated `email`.
- Users can authenticate once (via password, OAuth, or enterprise SAML/Okta SSO) and belong to multiple independent organizations with distinct roles in each.

### Tier 2: Organization Tenant Tier (`Organization`)
- Represents the legal entity and tenant boundary.
- Stores operational parameters: `country`, `timezone`, `default_language`, `currency`, verification status, and lifecycle state (`ACTIVE`, `SUSPENDED`, `ARCHIVED`).
- Holds organizational settings (`OrganizationSettings`) for branding, domain allowlists, and governance policies.

### Tier 3: Teams & Departments Tier (`Team`, `TeamMembership`)
- Allows organizations to group members into functional units (e.g., "Performance Marketing", "Content Studio", "Customer Care").
- **Strict Boundary Rule:** A user CANNOT be assigned to an organization team unless they hold an active `OrganizationMembership` within that exact organization. Cross-organization team assignment is strictly blocked.

### Tier 4: Memberships & Invitations Tier (`OrganizationMembership`, `OrganizationInvitation`)
- Decouples user identity from tenant roles.
- Supports 5 scoped roles: `OWNER`, `ADMIN`, `MEMBER`, `COLLABORATOR`, `VIEWER`.
- Invitation lifecycle: Invitations store irreversible SHA-256 token hashes (`token_hash`), expire automatically (default: 7 days), and transition through `PENDING ➔ ACCEPTED / REJECTED / REVOKED / EXPIRED`. Raw tokens are never persisted.

### Tier 5: Agency & External Client Delegation Tier
- Agencies register dedicated profiles (`AgencyProfile`) under their own organization (`org_type = 'AGENCY'`).
- **Isolation Law:** Agencies and their client organizations NEVER automatically share tenant data. Agency access is established exclusively through an explicit, permission-controlled, and revocable `AgencyClientRelationship`.
- Client organizations approve access requests, specifying:
  1. `granted_permissions`: Scoped list of allowed actions (e.g., `["posts:publish", "posts:view"]`).
  2. `restricted_business_ids`: Optional boundaries restricting access to specific sub-locations or businesses.
- Agency operators work on client accounts through explicit staff assignments (`AgencyEmployeeAssignment`), preventing unmonitored employee sprawl.

---

## 3. Comparison of Tenant Models

| Model Aspect | Standard Organization | Enterprise Organization | Agency Partner |
| :--- | :--- | :--- | :--- |
| **`org_type`** | `STANDARD` | `ENTERPRISE` | `AGENCY` |
| **Isolation Tier** | Shared PostgreSQL DB + Row-Level Security (RLS) | Dedicated DB / Dedicated Schema option | Shared DB with explicit client delegation |
| **SSO / Auth** | Email/Password, Magic Link, Google OAuth | SAML 2.0 / Okta / Azure AD SSO | Email/Password + Multi-Tenant Switcher |
| **Client Management** | Cannot manage other orgs | Can oversee corporate branch orgs | Manages multiple client relationships via delegation |
| **Audit Requirement** | Standard tenant audit logs | Immutable compliance audit export | Dual audit logging (logged in both Agency and Client orgs) |

---

## 4. Tenant Context Resolution Lifecycle

1. Client request arrives with `Authorization: Bearer <JWT>` and `X-Organization-ID: <UUID>`.
2. `get_current_user` validates JWT signature, expiration, and user account status.
3. `get_current_tenant_context`:
   - Checks if user is an active direct member of target organization:
     - IF YES: assigns `role = membership.role`, `is_agency_delegate = False`.
   - ELSE checks if caller is an agency employee assigned to an active client relationship:
     - IF YES: assigns `role = assignment.assigned_role`, `is_agency_delegate = True`, `delegated_permissions = relationship.granted_permissions`.
   - ELSE: raises HTTP 403 `CROSS_TENANT_ACCESS_DENIED`.
4. Injects tenant identifier into transaction:
   ```sql
   SET LOCAL app.current_organization_id = '<target_org_id>';
   ```
5. Endpoint permission guard `require_permission(permission)` verifies caller holds required scoped privilege before executing business logic.
