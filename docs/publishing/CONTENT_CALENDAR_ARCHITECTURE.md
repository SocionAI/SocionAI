# Content Calendar Architecture

## 1. Supported Views
Implemented in `apps/web-customer/src/components/ContentCalendarPanel.tsx` and served via `GET /api/v1/publishing/calendar`:
1. **Month View (`month`):** 42-cell calendar grid anchored to the selected timezone with up to 3 post badges per day cell plus overflow counter.
2. **Week View (`week`):** 7-day Monday–Sunday column layout localized to the viewer timezone.
3. **Day View (`day`):** Daily timeline card list for the anchor date.
4. **Agenda / List View (`agenda`):** Chronological table of omnichannel items with full status badges, destination labels, and action triggers.
5. **Publishing Queue (`queue`) & History (`history`):** Integrated sub-tabs alongside Calendar Views inside `ContentCalendarPanel`.

---

## 2. Multi-Axis Filtering
`GET /api/v1/publishing/calendar` supports composable filtering scoped under strict PostgreSQL RLS (`organization_id`) and agency-client business delegation:
- `business_id` & `location_id` (Branch)
- `provider_key` (`google_business_profile`, `facebook`, `instagram`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp_business`)
- `external_account_ref_id` (specific connected social/listing account)
- `content_type` (`SOCIAL_POST`, `EVENT_POST`, `OFFER_POST`, `ARTICLE`, `VIDEO`, `SHORT_VIDEO`, `PIN`, `THREAD`, `WHATSAPP_TEMPLATE`)
- `status` (`DRAFT`, `SCHEDULED`, `QUEUED`, `PROCESSING`, `UPLOADING`, `PUBLISHING`, `PUBLISHED`, `PARTIALLY_PUBLISHED`, `FAILED`, `CANCELLED`, `PAUSED`, `REQUIRES_ATTENTION`)
- `assigned_user_id`
- `content_category` & `campaign_label`
- `view_mode`, `anchor_date`, `timezone`
- `search` (case-insensitive substring match against `title` and `base_body`)

---

## 3. Canonical UTC Persistence & Timezone / DST Handling (`timezone_utils.py`)
- **Timezone Default Hierarchy:** Explicit Request Timezone -> Branch `BusinessLocation.timezone` -> `Business.timezone` -> `UTC`.
- **Canonical Storage:** Every timestamp persisted to `content_schedules.scheduled_at_utc` and `publishing_targets.scheduled_at_utc` is converted via stdlib `zoneinfo.ZoneInfo` to UTC (`DateTime(timezone=True)`), while storing `timezone` and `scheduled_local_iso`.
- **Spring-Forward Gaps:** Nonexistent wall times (e.g., `2027-03-14T02:30:00` in `America/New_York`) are detected via round-trip equivalence and rejected with `422 ValidationException`.
- **Fall-Back Folds:** Ambiguous repeated hours (e.g., `2027-11-07T01:30:00` in `America/New_York`) are disambiguated deterministically via `dst_fold` (`0` default or `1`) and surface explicit warning metadata.

---

## 4. Unified Channel Merge Without Duplication
`get_calendar_view()` aggregates both native `content_schedules` / `publishing_targets` records and legacy channel records returned by `int_services.list_unified_content_calendar()`, filtering out any `downstream_entity_id` already tracked by a `PublishingTarget` so omnichannel items are never double-counted.
