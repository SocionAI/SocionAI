# ADR 0034 — Automated URL Phishing & Threat Analysis SOAR (NixGuard AI / Hybrid)

- **Status:** Accepted
- **Date:** 2026-12-17
- **Context:** Security Operations Center (SOC) teams need automated Tier-1 triage for suspicious URLs reported manually, via email gateways, or from SIEM/SOAR webhooks (mirroring n8n workflow #5937 *Automated URL phishing & threat analysis with NixGuard AI*). Manual inspection slows incident response and increases alert fatigue.

## Decision

1. **Hybrid Threat Analysis Engine (`url_threat_service.py`):**
   - Validate all submitted URLs and redirect hops through `app.core.ssrf.validate_external_url` to prevent SSRF against RFC 1918, loopback, or cloud metadata endpoints.
   - Extract IOCs (domains, resolved IPs, redirect chain) and compute deterministic phishing/typosquatting/brand-impersonation/IDN-homograph heuristics.
   - Support optional **NixGuard AI** enrichment (`NIXGUARD_API_URL` + `NIXGUARD_API_KEY`) with automatic fallback to **Native SocionAI** threat synthesis so the pipeline works with zero external dependencies.
2. **PostgreSQL RLS & Auditability (`url_threat_analyses`):**
   - Persist scan results, redirect chains, IOCs, AI summaries, and routed notification channels in `url_threat_analyses` with `ENABLE` + `FORCE ROW LEVEL SECURITY` scoped by `organization_id` (and platform-admin SOC visibility when `app.current_tenant_id` is unset).
3. **SOAR Severity Routing & Signed Webhooks:**
   - `HIGH` and `CRITICAL` verdicts automatically record a `PlatformSecurityEvent`, deduplicate/escalate to a `PlatformIncident`, and dispatch alerts to configured **Slack Incoming Webhooks** (`SOC_SLACK_WEBHOOK_URL`) and **Email** (`SOC_ALERT_EMAILS` via `EmailService`).
   - Inbound `/api/v1/platform/security/url-threats/webhook` enforces HMAC-SHA256 signature verification (`X-Threat-Signature`) and 5-minute replay-window checks (`X-Threat-Timestamp`), with optional async Celery execution on the `webhooks` queue.

## Consequences

- **Positive:** Eliminates manual link-checking bottlenecks, works out of the box in `DEV`/`QA`/`PROD`, and enforces SSRF, RLS, and HMAC security boundaries.
- **Negative / Trade-offs:** External NixGuard AI and Slack notifications require environment secrets when enabled; `testing` environment disables outbound network probes and external webhooks by design.
