# White-Label & Multi-Portal Branding Guide

## Portal Separation
- **Customer Portal (`apps/customer-portal`, `:3000`):** Public marketing/policy site + Customer growth workspace.
- **Partner Portal (`apps/partner-portal`, `:3001`):** Dedicated partner/vendor KYC, Directory NAP sync, Staff Availability, and Payouts.
- **Admin Portal (`apps/admin-portal`, `:3002`):** Platform governance, tenant approvals, SOC/URL Threat SOAR, White-Label config, and RBAC Role Simulator.

## Brand Tokens
- Primary accent: `#E32200` (SocionAI / SocionAI Red), dark ink `#100D08`, warm surface `#FAF8F5`.
- Custom domains and tenant brand themes are managed in `AdminEcosystemGovernancePanel.tsx` (`whitelabel` sub-tab) and `packages/ui` tokens.
