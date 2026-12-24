# 09. Ecosystem Marketplace, Developer Hub, Low-Code & Search

**Backend:** `apps/backend/app/modules/ecosystem/` (Migration `20261225_0039`)  
**UI:** `EcosystemHubPanel.tsx` (`customer-portal`) & `CustomerMobileApp`

## Key Capabilities
- **General Plugin Marketplace:** `PluginMarketplaceItem`, `TenantPluginInstallation`, and `PluginReview` (`/api/v1/ecosystem/marketplace/*`).
- **Developer Portal & SDK Hub:** `DeveloperApp` (`/api/v1/ecosystem/developer/apps`) issues OAuth `client_id` + one-time `client_secret` (stored as SHA-256 hash) and `SdkDistributionSpec` (`/api/v1/ecosystem/developer/sdks`).
- **Low-Code & Visual Workflow Studio:** `LowCodeComponent`, `VisualWorkflowDefinition`, and `VisualWorkflowExecution` (`/api/v1/ecosystem/workflows/*`).
- **Enterprise Global Search & Team Chat:** `EnterpriseSearchDocumentIndex`, `SavedSearch` (`/api/v1/ecosystem/search/*`), `EnterpriseCollaborationTeam`, and `EnterpriseCollaborationMessage` (`/api/v1/ecosystem/collaboration/*`).
