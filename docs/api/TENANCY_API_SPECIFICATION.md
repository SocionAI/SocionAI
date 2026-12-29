# Multi-Tenant Saas API Specification

> **Base URL:** `/api/v1`  
> **Standard Response Envelope:** `{ success: true, data: {...}, meta: {...} }`  
> **Standard Error Envelope:** `{ success: false, error: { code: string, message: string, details?: {...} } }`  
> **Brand Identity:** SocionAI  
> **Status:** Active & Implemented (Prompt 14 / Milestone 4)  

---

## 1. Authentication & Tenant Headers

All authenticated endpoints require:
- `Authorization: Bearer <JWT_ACCESS_TOKEN>`
- `X-Organization-ID: <ORGANIZATION_UUID>` (Optional when listing user organizations; required for tenant-scoped operations).

---

## 2. Organization Management Endpoints

### 2.1 Create Organization
- **Endpoint:** `POST /api/v1/organizations`
- **Permission Required:** Authenticated User
- **Description:** Registers a new organization, assigns creator as `OWNER`, and initializes default settings.
- **Request Body (`OrganizationCreateDTO`):**
  ```json
  {
    "name": "SocionAI Solutions Inc.",
    "legal_name": "SocionAI Solutions LLC",
    "org_type": "STANDARD",
    "country": "US",
    "timezone": "America/New_York",
    "default_language": "en",
    "currency": "USD",
    "website": "https://socionai.com",
    "primary_email": "admin@socionai.com"
  }
  ```
- **Response (201 Created):**
  ```json
  {
    "success": true,
    "data": {
      "id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
      "name": "SocionAI Solutions Inc.",
      "legal_name": "SocionAI Solutions LLC",
      "org_type": "STANDARD",
      "status": "ACTIVE",
      "is_verified": false,
      "created_by": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
      "created_at": "2026-11-25T00:00:00Z"
    }
  }
  ```

### 2.2 List Accessible Organizations
- **Endpoint:** `GET /api/v1/organizations`
- **Permission Required:** Authenticated User
- **Description:** Lists all active organizations where the caller holds an active membership.

### 2.3 Get Organization Details
- **Endpoint:** `GET /api/v1/organizations/{organization_id}`
- **Permission Required:** `org:view`
- **Description:** Returns full organization profile, country, timezone, and operational parameters.

### 2.4 Update Organization Details
- **Endpoint:** `PATCH /api/v1/organizations/{organization_id}`
- **Permission Required:** `org:update`
- **Description:** Modifies organization settings, website, phone, or address.

### 2.5 Transfer Ownership
- **Endpoint:** `POST /api/v1/organizations/{organization_id}/transfer-ownership`
- **Permission Required:** `org:transfer_ownership` (Only `OWNER`)
- **Request Body (`OwnershipTransferDTO`):**
  ```json
  {
    "new_owner_user_id": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
    "reason": "Executive leadership reorganization"
  }
  ```

### 2.6 Soft Delete Organization
- **Endpoint:** `DELETE /api/v1/organizations/{organization_id}`
- **Permission Required:** `org:delete` (Only `OWNER`)
- **Description:** Archives and soft-deletes the organization tenant.

---

## 3. Membership & Invitation Endpoints

### 3.1 List Organization Members
- **Endpoint:** `GET /api/v1/organizations/{organization_id}/members`
- **Permission Required:** `members:view`
- **Response (200 OK):**
  ```json
  {
    "success": true,
    "data": [
      {
        "id": "e5f6a7b8-c9d0-1e2f-3a4b-5c6d7e8f9a0b",
        "organization_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
        "user_id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        "user_email": "jane.doe@socionai.com",
        "user_full_name": "Jane Doe",
        "role": "ADMIN",
        "status": "ACTIVE",
        "created_at": "2026-11-25T00:00:00Z"
      }
    ],
    "meta": { "total": 1 }
  }
  ```

### 3.2 Invite Member to Organization
- **Endpoint:** `POST /api/v1/organizations/{organization_id}/invitations`
- **Permission Required:** `members:invite`
- **Request Body (`InvitationCreateDTO`):**
  ```json
  {
    "email": "sarah.growth@socionai.com",
    "role": "MEMBER",
    "expires_in_days": 7
  }
  ```
- **Response (201 Created):**
  ```json
  {
    "success": true,
    "data": {
      "invitation": {
        "id": "f1e2d3c4-b5a6-7890-1234-56789abcdef0",
        "organization_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
        "email": "sarah.growth@socionai.com",
        "role": "MEMBER",
        "status": "PENDING",
        "expires_at": "2026-12-02T00:00:00Z",
        "invited_by": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d"
      },
      "invitation_token": "fL9_k2a8Qv_m5X9..."
    }
  }
  ```

### 3.3 Accept Invitation
- **Endpoint:** `POST /api/v1/invitations/{token}/accept`
- **Permission Required:** Authenticated User
- **Description:** Verifies SHA-256 token hash, activates membership, and marks token as accepted. Single-use only.

### 3.4 Reject Invitation
- **Endpoint:** `POST /api/v1/invitations/{token}/reject`
- **Permission Required:** Authenticated User
- **Description:** Marks invitation as rejected.

### 3.5 Update Member Role
- **Endpoint:** `PATCH /api/v1/organizations/{organization_id}/members/{user_id}`
- **Permission Required:** `members:manage`
- **Request Body (`MembershipUpdateRoleDTO`):**
  ```json
  {
    "role": "ADMIN"
  }
  ```

### 3.6 Remove Organization Member
- **Endpoint:** `DELETE /api/v1/organizations/{organization_id}/members/{user_id}`
- **Permission Required:** `members:remove`
- **Description:** Revokes organization membership and removes user from all organization teams.

---

## 4. Team & Department Endpoints

### 4.1 Create Team
- **Endpoint:** `POST /api/v1/organizations/{organization_id}/teams`
- **Permission Required:** `teams:manage`
- **Request Body (`TeamCreateDTO`):**
  ```json
  {
    "name": "Performance Marketing Squad",
    "department": "Growth",
    "description": "Paid advertising across Meta, Google Ads, and X"
  }
  ```

### 4.2 List Teams
- **Endpoint:** `GET /api/v1/organizations/{organization_id}/teams`
- **Permission Required:** `teams:view`
- **Description:** Returns teams within organization with active member counts.

### 4.3 Assign Member to Team
- **Endpoint:** `POST /api/v1/organizations/{organization_id}/teams/{team_id}/members`
- **Permission Required:** `teams:manage`
- **Description:** Assigns member to team. Rejects cross-organization users with 422/400.

### 4.4 Remove Member from Team
- **Endpoint:** `DELETE /api/v1/organizations/{organization_id}/teams/{team_id}/members/{user_id}`
- **Permission Required:** `teams:manage`

---

## 5. Agency & Client Relationship Endpoints

### 5.1 Register Agency Profile
- **Endpoint:** `POST /api/v1/agencies`
- **Permission Required:** `org:update`
- **Request Body (`AgencyProfileCreateDTO`):**
  ```json
  {
    "organization_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
    "specialties": ["Omnichannel Marketing", "SEO & Reputation", "Generative AI"]
  }
  ```

### 5.2 Agency Submits Client Access Request
- **Endpoint:** `POST /api/v1/agencies/{agency_org_id}/access-requests`
- **Permission Required:** `agency:request`
- **Request Body (`AgencyAccessRequestCreateDTO`):**
  ```json
  {
    "client_org_id": "9f8e7d6c-5b4a-3210-fedc-ba9876543210",
    "requested_permissions": ["posts:publish", "posts:view", "analytics:view"]
  }
  ```

### 5.3 Client Approves Access Request
- **Endpoint:** `POST /api/v1/organizations/{organization_id}/agency-requests/{request_id}/approve`
- **Permission Required:** `agency:manage`
- **Request Body (`AgencyAccessRequestApproveDTO`):**
  ```json
  {
    "granted_permissions": ["posts:publish", "posts:view"],
    "restricted_business_ids": ["d4e5f6a7-b8c9-0d1e-2f3a-4b5c6d7e8f9a"]
  }
  ```

### 5.4 Client Rejects Access Request
- **Endpoint:** `POST /api/v1/organizations/{organization_id}/agency-requests/{request_id}/reject`
- **Permission Required:** `agency:manage`
- **Request Body (`AgencyAccessRequestRejectDTO`):**
  ```json
  {
    "rejection_reason": "Agency partner already selected."
  }
  ```

### 5.5 Agency Lists Client Accounts
- **Endpoint:** `GET /api/v1/agencies/{agency_org_id}/clients`
- **Permission Required:** `org:view`
- **Description:** Lists all approved, active client relationships for the agency.

### 5.6 Agency Assigns Employee to Client
- **Endpoint:** `POST /api/v1/agencies/{agency_org_id}/clients/{relationship_id}/employees`
- **Permission Required:** `agency:assign`
- **Request Body (`AgencyEmployeeAssignDTO`):**
  ```json
  {
    "agency_user_id": "e1f2a3b4-c5d6-7e8f-9a0b-1c2d3e4f5a6b",
    "assigned_role": "COLLABORATOR"
  }
  ```

### 5.7 Client Revokes Agency Relationship
- **Endpoint:** `DELETE /api/v1/organizations/{organization_id}/agencies/{agency_org_id}`
- **Permission Required:** `agency:manage`
- **Description:** Instantly severs agency access to client organization data.
