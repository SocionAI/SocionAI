# 08. Call Center, IVR Queues & Voice AI

**Backend:** `apps/backend/app/modules/engagement/` & `apps/backend/app/modules/ecosystem/`

## Key Capabilities
- **IVR & Call Queues:** `IvrQueueConfig` (`/api/v1/engagement/ivr/queues`), `CallQueueConfig`, and `CallbackSchedule` (`/api/v1/ecosystem/callbacks`).
- **Voice AI Consent Guard:** `VoiceAiInteraction` (`/api/v1/ecosystem/voice-ai/interactions`) enforces `recording_consent_granted=true` before storing call transcripts, preventing non-consented voice recording/transcription.
