# ADR 0004: Native TikTok Integration & Seedance AI Viral Video Pipeline

## Status
Accepted (2026-12-17)

## Context
The user requested full functional parity with n8n Workflow Template #5338 (*"Generate AI viral videos with Seedance & Blotato, upload to TikTok, YouTube & Instagram"*).

## Decision
1. **Native TikTok Integration (`integrations/tiktok/` + `TikTokPublishingAdapter`):** Instead of routing social publishing through a third-party paid middleman (Blotato), SocionAI implements native TikTok Open API v2 OAuth 2.0 PKCE + Content Posting API v2 alongside existing `YouTubePublishingAdapter` and `MetaInstagramPublishingAdapter`.
2. **Fal AI Unified Media Pipeline (`ai_engine/adapters.py` -> `FalAiAdapter`):** Supports ByteDance Seedance (`fal-ai/bytedance/seedance/v1/lite/text-to-video`), Fal AI audio/SFX synthesis (`fal-ai/stable-audio`), and Fal AI FFmpeg composition (`fal-ai/ffmpeg-api/compose`) with deterministic sandbox execution in DEV/testing.
3. **RLS-Protected Run Ledger (`viral_video_runs`):** Replaces external Google Sheets logging with a tenant-isolated PostgreSQL ledger (`organization_id` RLS + `tenant_isolation_policy`), exposed via `/api/v1/automations/viral-videos/*` and `AutomationWorkspacePanel`.

## Consequences
- Zero external Blotato dependency; full tenant OAuth & AES-256-GCM token vault compliance.
- Honest sandbox/testing isolation: external Fal AI and TikTok APIs are never invoked in `development`/`testing`/`sandbox` mode.
