# White-Label & Multi-Portal Branding Guide

## Portal Separation
- **Admin Portal (`apps/admin-portal`, `:3000`):** Platform governance, tenant approvals, SOC/URL Threat SOAR, White-Label config, and RBAC Role Simulator.
- **Customer Portal (`apps/customer-portal`, `:3001`):** Public marketing/policy site + Customer growth workspace.
- **Partner Portal (`apps/partner-portal`, `:3002`):** Dedicated partner/vendor KYC, Directory NAP sync, Staff Availability, and Payouts.

## Brand Tokens
- Primary accent: `#E32200` (DAMCO / GBS AI Red), dark ink `#100D08`, warm surface `#FAF8F5`.
- Custom domains and tenant brand themes are managed in `AdminEcosystemGovernancePanel.tsx` (`whitelabel` sub-tab) and `packages/ui` tokens.
