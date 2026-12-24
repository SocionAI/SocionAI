# Voice AI Interaction & Consent Guide

## Overview
`VoiceAiInteraction` (`POST/GET /api/v1/ecosystem/voice-ai/interactions`) logs consent-gated voice call transcripts and sentiment analysis linked to `ivr_queue_configs`.

## Mandatory Consent Guard
- `recording_consent_granted` must be `true` before any non-empty `transcript` is accepted.
- Requests with `recording_consent_granted=false` and a non-empty `transcript` are rejected with a `ValidationException` (`400`/`422`).
- All rows are tenant-isolated via PostgreSQL `FORCE ROW LEVEL SECURITY`.
