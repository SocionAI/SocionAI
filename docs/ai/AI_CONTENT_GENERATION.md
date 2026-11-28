# AI Content Generation, Refinements, Media Studio & Guardrails

**Document ID:** `AI-GEN-001`  
**Classification:** Creative Workflows, Safety Guardrails & Versioning Specification

---

## 1. Supported Content Modalities & Network Constraints

Enforced via `validators.py` and `guardrails.py`:

| Platform / Mode | Hard Char Cap | Max Hashtags | Guardrails & Structural Output |
| :--- | :--- | :--- | :--- |
| **Instagram** | 2,200 chars | 20 | 125-char hook fold guidance; brand tags |
| **Facebook** | 63,206 chars | 3 | Conversational community CTA |
| **LinkedIn** | 3,000 chars | 5 | Structured line breaks & B2B tone |
| **X (Twitter)** | 280 chars | 2 | Hard trimmed to `<= 280` chars; `<= 2` hashtags |
| **YouTube** | 5,000 chars | 5 | Titles/descriptions, hooks, chapters |
| **Pinterest** | 500 chars | 0 | Keyword pin copy; hashtags stripped cleanly |
| **Google Business Profile** | 1,500 chars | 0 | Explicit local CTA; hashtags stripped cleanly |
| **WhatsApp (`WHATSAPP_DRAFT`)** | 1,024 chars | 0 | **Draft-only disclaimer**: never bypasses Meta template approval |
| **Blog & Articles (`BLOG_ARTICLE`)** | 25,000 chars | 0 | Structured outline, H1/H2/H3 markdown, FAQ, SEO meta tags |
| **SEO / Ads (`SEO_COPY`, `ADVERTISING_COPY`)** | 4,000 chars | 0 | Meta title (`<= 60`), meta description (`<= 155`), ad copy |
| **Video Scripts & Storyboards** | 5,000 chars | 0 | Hook, duration, voiceover script, scene-by-scene breakdown, thumbnail idea |

---

## 2. Refinement Actions & Immutable Version History

All generated copy saves as `status="DRAFT"` (`human_review_required=True`) alongside `AiContentVersion` `v1` (`INITIAL`). Subsequent edits (`POST /api/v1/ai/contents/{id}/refine` or manual `PATCH`) append new immutable versions (`REWRITE`, `IMPROVE_GRAMMAR`, `SHORTEN`, `EXPAND`, `CHANGE_TONE`, `SIMPLIFY`, `MAKE_PROFESSIONAL`, `MAKE_CONVERSATIONAL`, `TRANSLATE`, `ALTERNATIVE`, `ADD_HASHTAGS`, `IMPROVE_SEO`, `STRONGER_HEADLINES`, `IMPROVE_CTA`, `ADAPT_PLATFORM`, `MANUAL_EDIT`, `RESTORE`) without overwriting historical snapshots.

---

## 3. Input/Output Guardrails & Factual Claim Verification

1. **Prompt Injection Defense:** `sanitize_and_screen_user_input()` strips control characters and blocks system-override/SQL/exfiltration patterns (`AI_PROMPT_INJECTION_DETECTED`, HTTP 422).
2. **PII Redaction:** Redacts SSN patterns, 13–16 digit payment numbers, `sk-*` keys, and `AIza*` keys prior to saving drafts.
3. **Restricted Terminology Masking:** Words listed in the customer's `AiBrandVoiceProfile.restricted_terminology_json` or `BusinessBrandProfile.ai_generation_preferences` are masked (`[REVIEW_TERM]`) with explicit warnings.
4. **Factual Claim Extraction:** Unapproved prices (`$99`), discounts (`50% off`), and superlatives (`#1`, `guaranteed`, `certified`) not present in `approved_claims_json` are extracted into `claims_requiring_verification_json` so human editors review accuracy prior to external use.

---

## 4. AI Image Studio & Silo/MinIO S3 Storage

- Supports 6 creative presets (`SQUARE_SOCIAL` 1024x1024, `PORTRAIT_SOCIAL` 896x1120, `LANDSCAPE_SOCIAL` 1344x768, `STORY_REEL_COVER` 768x1344, `YOUTUBE_THUMBNAIL` 1280x720, `PROMOTIONAL_BANNER` 1536x640).
- Binary image files are persisted exclusively in S3/MinIO object storage (`put_and_get_object`), never inside PostgreSQL bytea columns, with short-lived presigned URLs (`build_presigned_media_url`) and SHA-256 C2PA-style provenance metadata (`c2pa_provenance_json`).
- Assets can optionally be registered into `BusinessBrandAsset` (`biz_services.create_brand_asset`) via `save_to_brand_assets=True` or `POST /api/v1/ai/media/{media_id}/save-to-brand-assets`.
