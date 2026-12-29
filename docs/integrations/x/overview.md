# X (Twitter) API v2 Overview & Architecture

SocionAI integrates X API v2 (`https://api.x.com/2`) directly inside the FastAPI modular monolith (`apps/backend/app/modules/integrations/x/`) reusing Prompt 17 OAuth 2.0 PKCE, AES-256-GCM Token Vault, `WebhookRoutingIndex`, `WebhookEvent`, `ProviderRateLimitState`, and Celery distributed queues (`publishing`, `sync`).
