# Call Center & Callback Operations Guide

## Architecture
- **IVR Queues:** `ivr_queue_configs` (`POST/GET /api/v1/engagement/ivr/queues`)
- **Call Queues:** `call_queue_configs` (max wait SLA and active status, RLS-enforced)
- **Callback Scheduling:** `callback_schedules` (`POST/GET /api/v1/ecosystem/callbacks`) stores masked caller phone numbers and scheduled UTC callback timestamps.

## Compliance Rules
- Always mask caller phone numbers (`+1-555-***-0144`) in operational logs and UI lists.
- Require explicit recording consent (`require_recording_consent=true`) before enabling Voice AI transcription.
