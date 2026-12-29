# Business Management Architecture

> **Document ID:** `BIZ-ARCH-2026-001`  
> **Brand Identity:** SocionAI ("Ensuring Your Success, Always.")  
> **Module Location:** `apps/backend/app/modules/business/`  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Four-Tier Business Hierarchy

The platform organizes commercial entities under a strict four-tier tenant model:

```text
Platform
  └── Organization (Primary Tenant Boundary, Subscriptions & Billing Ledger)
        └── Business (Brand Profile, Taxonomy, Marketing Voice, Product Catalogue)
              └── BusinessLocation / Branch (Physical / Virtual Locations, Geo, Hours)
```

```mermaid
flowchart TD
    ORG["Organization (Tenant Boundary)"] --> BIZ["Business Profile<br/>Category, Industry, Marketing Metadata"]
    BIZ --> BRAND["BusinessBrandProfile & Assets<br/>(Customer Brand - Strictly Isolated from SocionAI)"]
    BIZ --> CAT["Products & Services Catalogue<br/>(BusinessProductService)"]
    BIZ --> LOC["BusinessLocation / Branch<br/>(Geo Coordinates, IANA Timezone)"]
    LOC --> HOURS["Operating Hours & Special Closures"]
    LOC --> OV["BranchProductOverride<br/>(Local Pricing & Availability)"]
    CAT --> OV
    BIZ --> MEM["BusinessMemberAssignment<br/>(Business- & Branch-Scoped Roles)"]
    BIZ --> VER["Internal Verification Lifecycle"]
    BIZ --> INT["External Platform Readiness<br/>(Integration Placeholders - Zero Tokens)"]
```

---

## 2. Organization Ownership & Agency-Client Access

1. **Organization Ownership:** Every `Business` and `BusinessLocation` stores `organization_id: UUID` referencing `organizations.id`. An organization may own multiple independent businesses within its subscription capacity.
2. **Agency Delegation Without Ownership Transfer:** Agencies never own client businesses. An agency user can access a client organization's businesses **only** when:
   - An active `AgencyClientRelationship` links `agency_org_id` to `client_org_id`.
   - The caller holds an explicit `AgencyEmployeeAssignment` under that relationship.
   - If `AgencyClientRelationship.restricted_business_ids` is non-empty, access is restricted exclusively to those listed business IDs (`TenantContext.allows_business`).
3. **Business Brand Separation:** SocionAI branding (`.agents/skills/brand-guidelines/SKILL.md`) applies strictly to SocionAI platform UI and official communications. Customer businesses manage their own independent logos, color palettes, typography, tone, and visual styles via `BusinessBrandProfile` and `BusinessBrandAsset`.

---

## 3. Products & Services Catalogue (Pre-Campaign Foundation)

- Supports `PRODUCT` and `SERVICE` items organized into `BusinessProductCategory` groups with `NUMERIC(12, 2)` pricing, ISO currency codes, SKU codes, display order, and active/availability status.
- Supports localized branch adjustments via `BranchProductOverride` (`price_override`, `is_available_override`), resolved cleanly by `GET /api/v1/businesses/{business_id}/locations/{location_id}/products`.
- Deliberately excludes shopping carts, checkout flows, and inventory stock decrements, keeping the catalogue cleanly reusable for upcoming AI content generation, SEO, and marketing workflows.

---

## 4. Subscription Entitlement & Concurrency-Safe Quota Enforcement

Business and branch creation/restoration integrate directly with Prompt 15's Entitlement Engine (`apps/backend/app/core/entitlements.py`):

1. **Row-Level Serialization Lock:** Before checking or allocating capacity, `create_business`, `restore_business`, and `create_location` execute `SELECT ... FROM organizations WHERE id = :org_id FOR UPDATE` to serialize concurrent creations per tenant.
2. **Centralized Decision Verification:** `check_entitlement` evaluates active/trialing subscription status (or dunning/suspended blocks), administrative `SubscriptionEntitlementOverride` records, `PlanFeature` allowances (`business.count`, `branch.count`), and consumed usage.
3. **Active Gauge Verification & Usage Sync:** `_enforce_and_record_capacity` verifies live non-archived entity counts against plan allowances and updates `UsageAggregate` and `UsageRecord` (`+1` on create/restore, `-1` clamped at `>= 0` on archival).
