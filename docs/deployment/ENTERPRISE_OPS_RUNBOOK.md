# Enterprise Operations, Monitoring, Incident & Support Runbook

**Document ID:** `ENG-OPS-038`  
**Control Plane:** Admin Control Center (`apps/web-admin`) & `enterprise.ps1`

## 1. Monitoring & Logging Architecture
- **Service Discovery (`GET /api/v1/platform/monitoring/services`):** Probes `backend-api`, `postgresql`, `redis`, `object-storage`, `web-admin`, `web-customer`, `celery-worker`, `celery-beat`, and `email-service` using rate-guarded intervals (`monitoring.health_check_interval_seconds`, default `30s`). Unconfigured components (`nginx`) report `UNAVAILABLE`.
- **APM (`GET /api/v1/platform/monitoring/apm`):** Aggregates endpoint latency, volume, error rate, slow endpoints, and sanitized frontend errors (`POST /api/v1/platform/telemetry/frontend-errors`) without storing credentials or request bodies.
- **Centralized Logs (`GET /api/v1/platform/logs`, `GET /api/v1/platform/logs/export`):** Applies regex and key-based redaction (`Bearer`, JWTs, API keys, DB DSNs, `password`/`secret`/`token` fields) and groups recurring errors via `error_group_key`.

## 2. Incident Response Runbook
1. **Detection & Triage:** Alerts deduplicate within `cooldown_seconds`; declare or link incidents via `POST /api/v1/platform/incidents` (`dedup_key` prevents duplicate open incidents).
2. **Lifecycle:** `DETECTED` → `ACKNOWLEDGED` → `INVESTIGATING` → `IDENTIFIED` → `MITIGATING` → `RESOLVED` → `CLOSED`.
3. **Customer Communication:** Only enable `is_customer_visible=true` with a sanitized `customer_summary` to publish to the customer-facing Status Page (`/status` / `GET /api/v1/platform/status`). Never expose internal IPs, customer PII, or security details.
4. **Post-Incident Review:** Record `root_cause_analysis`, `resolution_notes`, and `post_incident_report` via `PATCH /api/v1/platform/incidents/{id}`.

## 3. Security Operations (SOC) Runbook
- Review high/critical anomalies in **Security & Audit** (`GET /api/v1/platform/security/events`).
- Escalate events to incidents (`POST /api/v1/platform/security/events/{id}/incident`).
- Execute audited containment actions (each increments `users.token_version` to invalidate active JWTs immediately):
  - Revoke sessions: `POST /api/v1/platform/security/users/{id}/revoke-sessions`
  - Disable account: `POST /api/v1/platform/security/users/{id}/disable`
  - Force password reset: `POST /api/v1/platform/security/users/{id}/force-password-reset`
  - Revoke integration connection: `POST /api/v1/platform/security/integrations/{org_id}/{conn_id}/revoke`

## 4. Support & SLA Operations
- Customers submit/reply via `/api/v1/support/tickets*`; `is_internal=True` notes are strictly hidden from tenant responses.
- Configure priority SLAs (`PUT /api/v1/platform/support/sla-policies`) with IANA timezones and holiday lists. Missing timestamps or invalid calendars are reported honestly as unmeasured rather than falsely marked met.

## 5. `enterprise.ps1` CLI Reference (Windows PS 5.1 & PS 7+)
- **Lifecycle:** `-Action start | stop | restart | status | health | logs | infra | clean`
- **Database:** `-Action migrate | seed | backup | restore -BackupFile backups/<file>.sql` (`restore` is local DEV-only; QA/PROD remain fail-closed blocked)
- **Quality & Validation:** `-Action test | backend-test | frontend-test | integration-test | e2e | ui-test | validate | env-validate | build`
- **Reporting & Governance:** `-Action audit | report | release-report | deploy (blocked) | rollback (blocked)`
