# Omnichannel Publishing Scheduler & Media Pipeline Design

## 1. Master Schedule vs. Independent Target Architecture
A single scheduling submission (`POST /api/v1/publishing/schedules`) creates:
1. **`ContentSchedule` (`content_schedules`):** Holds canonical base copy (`title`, `base_body`, `link_url`, `hashtags_json`), master `timezone`, `scheduled_at_utc`, optional AI Creative Studio link (`ai_content_id`), optional `assigned_user_id`, category/campaign tags, and computed `aggregate_status`.
2. **N Independent `PublishingTarget` Rows (`publishing_targets`):** One independent execution unit per selected destination account (`provider_key` + `external_account_ref_id`), storing per-channel `platform_variant_payload_json`, `media_asset_ids_json`, individual `status`, `attempt_count`, `external_post_id`, `external_post_url`, `downstream_entity_id`, and `last_error_message`.

```mermaid
flowchart LR
    CS["ContentSchedule<br/>(Canonical Copy & UTC Time)"] --> T1["PublishingTarget #1<br/>Facebook Page -> PUBLISHED"]
    CS --> T2["PublishingTarget #2<br/>Instagram -> FAILED (Rate Limited)"]
    CS --> T3["PublishingTarget #3<br/>LinkedIn Org -> PUBLISHED"]
    T1 & T2 & T3 --> AGG["Aggregate Rollup:<br/>PARTIALLY_PUBLISHED"]
```

**Partial Failure Isolation Law:** A rate limit or permission failure on Target #2 NEVER blocks or rolls back Target #1 or Target #3. Parent status computes cleanly to `PARTIALLY_PUBLISHED`, preserving every succeeded post link while enabling isolated per-target retry.

---

## 2. Pre-Flight Validation & AI Creative Studio Reuse
- **Pre-Flight Check (`POST /api/v1/publishing/validate`):** Verifies URL SSRF safety (`validate_external_url_sync`), connected account active/verified status, OAuth scopes, weighted character limits (including X `t.co` URL weighting and Premium `25,000` vs Standard `280`), media MIME/byte caps, Pinterest Board selection, and WhatsApp `APPROVED` template + `OPTED_IN` contact gating.
- **AI Creative Studio Reuse (`ai_engine`):** Public helpers `ai_service.get_content_for_publishing()` and `ai_service.get_media_asset_for_publishing()` preserve modular monolith boundaries. Imported AI visuals stage into `publishing_media_assets` via `POST /api/v1/publishing/media/import-ai` while reserving & confirming `publishing.media.mb` quota.

---

## 3. S3 / MinIO Media Staging Flow
1. `POST /api/v1/publishing/media/presign`: Validates media descriptor (`IMAGE <= 20 MB`, `VIDEO <= 2 GB`, `DOCUMENT <= 100 MB`), reserves `publishing.media.mb` quota, and returns a short-lived S3 `PUT` URL.
2. Direct Browser-to-S3/MinIO Upload (zero binary streaming through FastAPI).
3. `POST /api/v1/publishing/media/{id}/complete`: Verifies S3 object metadata via `head_object` (in live mode) and transitions `upload_state` to `READY`.
4. Channel Adapters bridge staged S3 keys transparently to native upload workflows (`youtube_service.stage_upload_session_from_s3`, `pinterest_service.stage_media_upload_from_s3`, `x_service.register_x_media_asset`, or HTTPS/sandbox CDN media resolution).
