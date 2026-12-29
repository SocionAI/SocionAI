# Business Hierarchy & Ownership Access Model

> **Document ID:** `ARCH-BIZ-2026-001`  
> **Brand Identity:** SocionAI ("Ensuring Your Success, Always.")  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Entity Hierarchy & Boundaries

```text
Platform
  └── Organization (`organizations`)
        └── Business (`businesses`)
              └── Business Location / Branch (`business_locations`)
```

- **Organization ➔ Business:** Every business belongs to exactly one `Organization` via `organization_id`. One organization can own multiple businesses concurrently (subject to subscription `business.count` quotas).
- **Business ➔ Branch:** Every branch (`BusinessLocation`) belongs to one `Business` and carries `organization_id` for direct Row-Level Security enforcement.
- **No Implicit Cross-Organization Sharing:** Businesses belonging to Organization A are completely invisible and unreachable from Organization B's context.

---

## 2. Agency-Client Ownership Separation

1. An `Agency` organization manages client organizations exclusively through `AgencyClientRelationship` (approved explicitly by the client) and `AgencyEmployeeAssignment`.
2. Agency delegation **never** transfers ownership of client businesses or subscriptions to the agency.
3. Optional `restricted_business_ids` on `AgencyClientRelationship` bounds delegated agency staff to specific businesses within the client organization (`TenantContext.allows_business`).
