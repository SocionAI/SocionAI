# IMPORTANT — SocionAI Three-Experience Separation & Product Ownership

Establish and strictly maintain the following product boundaries across the entire SocionAI ecosystem.

## 1. Customer Experience
- Customer Web Portal
- Customer Android App
- Customer iOS App

These applications must exclusively serve customers, end users and individual/business customers using SocionAI services.

All pages, navigation, features, dashboards, subscriptions, documentation, notifications and workflows must be customer-oriented.

The only permitted partner-related entry point is a clearly separated **"Partner with us" / "Become a Partner"** page or link, which redirects users to the independent Partner Portal.

Do not embed partner functionality into Customer applications.

## 2. Partner Experience
- Partner Web Portal
- Partner Android App
- Partner iOS App

These applications exclusively serve registered and prospective partners, vendors, service providers and agency partners.

Partner-specific registration, KYC, businesses, staff, bookings, availability, payouts, agency operations and partner dashboards belong here.

## 3. Administration Experience
- Admin Web Portal
- Admin Android App
- Admin iOS App

These applications exclusively serve authorized platform administrators and operations personnel.

Platform governance, global configuration, cross-tenant administration, AI governance, integration management, security, audit, billing administration, monitoring and release management belong here.

## 4. Shared Architecture
All three experiences may use shared backend services, APIs, database infrastructure, common packages and reusable components.

However:
- Enforce strict RBAC and tenant isolation.
- Never expose partner or administrative data to customer users.
- Keep navigation, route protection, permissions and feature entitlements separate.
- Maintain separate product-specific UI experiences and documentation.
- Reuse common components only when appropriate for the intended audience.

## 5. Mandatory Audit Rules
For every future audit or implementation:
1. Identify the intended application and user persona.
2. Verify that every page, module, feature and workflow belongs to that application.
3. Flag cross-product feature leakage.
4. Verify navigation and redirects between portals.
5. Never introduce partner or administrator functionality into Customer applications merely because it exists in the shared backend.
6. Do not modify the other portals when the approved scope is Customer-only.

Preserve this architecture in all future changes. Do not merge the three experiences into one user interface.
