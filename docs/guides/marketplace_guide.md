# Plugin Marketplace Guide

## Overview
- **Global Catalog:** `plugin_marketplace_items` (`GET/POST /api/v1/ecosystem/marketplace/plugins`) stores verified plugin manifests (`slug`, `category`, `version`, `manifest_json`).
- **Tenant Installations:** `tenant_plugin_installations` (`POST/GET /api/v1/ecosystem/marketplace/installations`) tracks per-tenant installation status and configuration under PostgreSQL RLS.
- **Reviews:** `plugin_reviews` stores tenant-scoped ratings and feedback.
