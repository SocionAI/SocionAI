# AI Provider Management, Failover Gateway & Security

**Document ID:** `AI-PROV-001`  
**Classification:** Multi-Provider AI Resilience & Secret Governance  
**Adapters:** `GeminiAiAdapter`, `OpenAiAdapter`, `AnthropicAiAdapter`, `StabilityAiAdapter`, `ReplicateAiAdapter`, `SandboxDeterministicAiAdapter`

---

## 1. Unified Vendor-Independent Port (`AiProviderAdapterPort`)

All vendor HTTP clients live in `apps/backend/app/modules/ai_engine/adapters.py` and implement `AiProviderAdapterPort` (`ports.py`):

- `generate_text(req, *, api_key, base_url=None) -> AiGenerationResponse`
- `generate_image(req, *, api_key, base_url=None) -> AiImageGenerationResponse`
- `generate_video(req, *, api_key, base_url=None) -> AiVideoGenerationResponse`
- `check_health(*, api_key, base_url=None) -> AiHealthCheckResult`

---

## 2. Failover, Retries, Timeouts & Circuit Breaker (`gateway.py`)

```mermaid
flowchart TD
    REQ["AI Request"] --> PRI["Primary Provider<br/>Text: Gemini | Image: Stability"]
    PRI -- "Success" --> OK["Confirm Usage & Return"]
    PRI -- "429 / 5xx / Timeout" --> RETRY["Exponential Retry (up to max_retries)"]
    RETRY -- "Still Failing" --> SEC["Fallback Provider<br/>Text: OpenAI -> Anthropic | Image: OpenAI -> Replicate"]
    SEC -- "All Failed" --> ERR["Release Reservation & Return 503 / Normalized Error"]
```

- **Configurable Per Organization (`ai_provider_configurations`):** Owners/Admins (`ai:providers_manage`) can override fallback priority, timeout (`2s–120s`), max retries (`0–5`), per-minute rate limit, preferred model, and custom HTTPS gateway URL (validated with SSRF DNS/IP blocking via `validate_external_url_sync`).
- **Redis Circuit Breaker:** Five consecutive failures open `socionai:ai:circuit:{provider_key}` for 120 seconds outside sandbox mode so unhealthy upstreams do not exhaust worker threads.
- **Deterministic Sandbox Mode:** When `ENABLE_SANDBOX_MODE=True` or `ENVIRONMENT` is `development`/`testing`/`sandbox` and no live vendor key is configured, `SandboxDeterministicAiAdapter` handles text and PNG image generation deterministically for repeatable testing and local development without external API charges.
- **Strict Honest Video Capability Gate:** Sandbox and non-video providers **never fake or simulate live video files**. `POST /api/v1/ai/generate/video` rejects cleanly with HTTP `422` (`AI_VIDEO_CAPABILITY_UNAVAILABLE`) unless an explicitly enabled video-capable provider + credential (e.g., licensed Replicate token) is active.

---

## 3. Cryptographic Secret Protection & RBAC

- **AES-256-GCM Storage:** Tenant API keys submitted via `PUT /api/v1/ai/providers/{provider_key}` are encrypted using `encrypt_aes_256_gcm` with fresh 12-byte random IVs and AAD binding (`"{organization_id}:{provider_key}"`).
- **Platform Admin Vault Keys (`PUT /api/v1/ai/admin/providers/{provider_key}`):** Platform administrators holding `platform:ai_admin_manage` can configure platform-wide fallback keys (`ai_providers.platform_api_key_encrypted`), fallback priorities, timeouts, RPM caps, and active default models (`PUT /api/v1/ai/admin/models/{model_id}`). Key resolution precedence: Tenant Organization Vault Key -> Platform Admin Encrypted Key -> Environment Variable fallback.
- **Zero Raw Key Exposure:** Raw credentials are never logged or returned in API responses or Admin overviews. Masked suffixes (`AIza...9999`) are visible exclusively to authorized administrators (`ai:providers_manage` for org admins; `platform:ai_admin_manage` for platform admins).
- **Platform Environment Fallback:** Platform env vars (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `STABILITY_API_KEY`, `REPLICATE_API_TOKEN`) are ignored if blank or placeholder values (`your_*`, `mock_*`).
