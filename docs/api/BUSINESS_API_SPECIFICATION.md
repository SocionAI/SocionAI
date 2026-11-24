# Business Profiles, Locations & Operations API Specification

> **Base URL:** `/api/v1`  
> **Response Envelope:** `StandardResponseEnvelope[T]` / RFC 7807 `StandardErrorEnvelope`  
> **Source Module:** `apps/backend/app/modules/business/router.py`  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Taxonomy Endpoints

| Method | Endpoint | Description | Permission Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/businesses/categories` | List business categories (`parent_id`, `active_only`) | Public / Auth |
| `POST` | `/api/v1/businesses/categories` | Create custom category or subcategory | `business:manage` |
| `PATCH` | `/api/v1/businesses/categories/{category_id}` | Update or activate/deactivate category | `business:manage` |
| `GET` | `/api/v1/businesses/industries` | List industry classifications | Public / Auth |
| `POST` | `/api/v1/businesses/industries` | Create industry classification | `business:manage` |
| `PATCH` | `/api/v1/businesses/industries/{industry_id}` | Update or activate/deactivate industry | `business:manage` |
| `POST` | `/api/v1/businesses/taxonomy/seed` | Seed default categories and industries | `business:manage` |

---

## 2. Business Profile Lifecycle Endpoints

| Method | Endpoint | Description | Permission Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/businesses` | Create business profile (quota & lock enforced) | `business:create` |
| `GET` | `/api/v1/businesses` | List, search & filter accessible businesses | `business:view` |
| `GET` | `/api/v1/businesses/{business_id}` | Get business details | `business:view` |
| `PATCH` | `/api/v1/businesses/{business_id}` | Update business profile & settings | `business:update` |
| `POST` | `/api/v1/businesses/{business_id}/activate` | Set business status to `ACTIVE` | `business:manage` |
| `POST` | `/api/v1/businesses/{business_id}/deactivate` | Set business status to `INACTIVE` | `business:manage` |
| `POST` | `/api/v1/businesses/{business_id}/archive` | Soft-delete & release business quota slot | `business:delete` |
| `POST` | `/api/v1/businesses/{business_id}/restore` | Restore archived business (quota re-checked) | `business:manage` |

---

## 3. Branch, Operating Hours & Special Closures

| Method | Endpoint | Description | Permission Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/businesses/{business_id}/locations` | Create branch/location (quota & geo validated) | `branch:create` |
| `GET` | `/api/v1/businesses/{business_id}/locations` | List & search branches (`search`, `city`, `country`) | `branch:view` |
| `GET` | `/api/v1/businesses/{business_id}/locations/{location_id}` | Get branch details (branch-scoped auth) | `branch:view` |
| `PATCH` | `/api/v1/businesses/{business_id}/locations/{location_id}` | Update branch details & primary flag | `branch:update` |
| `POST` | `/api/v1/businesses/{business_id}/locations/{location_id}/set-primary` | Designate branch as primary location | `branch:manage` |
| `POST` | `/api/v1/businesses/{business_id}/locations/{location_id}/archive` | Archive branch & release quota slot | `branch:delete` |
| `GET` | `/api/v1/businesses/{business_id}/hours` | Get primary branch operating hours | `branch:view` |
| `PUT` | `/api/v1/businesses/{business_id}/locations/{location_id}/hours` | Replace weekly hours (split shifts, 24h) | `branch:manage` |
| `GET` | `/api/v1/businesses/{business_id}/locations/{location_id}/hours` | Get branch weekly hours | `branch:view` |
| `GET` | `/api/v1/businesses/{business_id}/locations/{location_id}/hours/status` | Evaluate local timezone open/closed status | `branch:view` |
| `POST` | `/api/v1/businesses/{business_id}/locations/{location_id}/special-hours` | Add holiday closure or custom date hours | `branch:manage` |
| `GET` | `/api/v1/businesses/{business_id}/locations/{location_id}/special-hours` | List branch holiday/special hours | `branch:view` |

---

## 4. Products, Services, Brand, Members, Verification & Readiness

| Method | Endpoint | Description | Permission Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/businesses/{business_id}/product-categories` | Create catalogue category | `catalogue:manage` |
| `GET` | `/api/v1/businesses/{business_id}/product-categories` | List catalogue categories | `catalogue:view` |
| `POST` | `/api/v1/businesses/{business_id}/products` | Create product or service item | `catalogue:manage` |
| `GET` | `/api/v1/businesses/{business_id}/products` | List catalogue items | `catalogue:view` |
| `POST` | `/api/v1/businesses/{business_id}/services` | Create service item (`item_type=SERVICE`) | `catalogue:manage` |
| `GET` | `/api/v1/businesses/{business_id}/services` | List business services | `catalogue:view` |
| `GET` | `/api/v1/businesses/{business_id}/products/{product_id}` | Get catalogue item by ID | `catalogue:view` |
| `PATCH` | `/api/v1/businesses/{business_id}/products/{product_id}` | Update catalogue item | `catalogue:manage` |
| `DELETE` | `/api/v1/businesses/{business_id}/products/{product_id}` | Soft-delete catalogue item | `catalogue:manage` |
| `PUT` | `/api/v1/businesses/{business_id}/locations/{location_id}/products/{product_id}/override` | Set branch price/availability override | `catalogue:manage` |
| `GET` | `/api/v1/businesses/{business_id}/locations/{location_id}/products` | List resolved branch catalogue | `catalogue:view` |
| `GET` | `/api/v1/businesses/{business_id}/brand` | Get customer business brand profile | `brand:view` |
| `PUT` | `/api/v1/businesses/{business_id}/brand` | Update customer business brand profile | `brand:manage` |
| `POST` | `/api/v1/businesses/{business_id}/brand/assets` | Register brand asset | `brand:manage` |
| `GET` | `/api/v1/businesses/{business_id}/brand/assets` | List business brand assets | `brand:view` |
| `DELETE` | `/api/v1/businesses/{business_id}/brand/assets/{asset_id}` | Delete brand asset | `brand:manage` |
| `POST` | `/api/v1/businesses/{business_id}/members` | Assign user to business or specific branch | `business:manage` |
| `GET` | `/api/v1/businesses/{business_id}/members` | List business & branch assignments | `business:view` |
| `DELETE` | `/api/v1/businesses/{business_id}/members/{assignment_id}` | Deactivate member assignment | `business:manage` |
| `POST` | `/api/v1/businesses/{business_id}/verification` | Submit internal verification request | `verification:submit` |
| `POST` | `/api/v1/businesses/{business_id}/verification/review` | Admin review (`VERIFIED` / `REJECTED` / etc.) | `verification:review` |
| `GET` | `/api/v1/businesses/{business_id}/verification/history` | List verification transition history | `business:view` |
| `PUT` | `/api/v1/businesses/{business_id}/integrations` | Register external integration placeholder | `business:manage` |
| `GET` | `/api/v1/businesses/{business_id}/integrations` | List external integration metadata | `business:view` |
| `GET` | `/api/v1/businesses/{business_id}/audit-logs` | List business audit events | `audit:read` |
