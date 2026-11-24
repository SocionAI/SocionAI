# Business Operating Hours & Multi-Location Specification

> **Document ID:** `BIZ-LOC-2026-002`  
> **Module Location:** `apps/backend/app/modules/business/`  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Multi-Location Geographic & International Address Model

Every `BusinessLocation` supports international operations across countries and timezones without assuming region-specific address conventions:

- **Optional Regional Fields:** `state` and `postal_code` are nullable, accommodating countries without postal codes or state subdivisions (e.g., UAE, UK/Singapore variations).
- **Geographic Coordinate Constraints:** Database `CHECK` constraints (`ck_location_lat_range`, `ck_location_lon_range`) and Pydantic v2 validators enforce:
  - Latitude: `[-90.0, 90.0]` (`NUMERIC(10, 7)`)
  - Longitude: `[-180.0, 180.0]` (`NUMERIC(10, 7)`)
- **Primary Branch Atomicity:** Creating a first branch defaults `is_primary=True`. Assigning a new primary branch (`PATCH` or `POST .../set-primary`) atomically clears `is_primary` on sibling locations of that business.
- **Branch Search & Discovery:** `GET /api/v1/businesses/{business_id}/locations` supports `search` (name, code, city, address), `country`, `city`, `branch_type`, and `status` filters.

---

## 2. Flexible Weekly Operating Hours

`BusinessOperatingHours` models weekly schedules cleanly per branch:

- **Non-Monolithic Weekdays:** `day_of_week` (`0=Monday .. 6=Sunday`) supports businesses operating any combination of weekdays (e.g., Sunday–Thursday, Tuesday–Sunday).
- **Multiple Opening Periods (Split Shifts):** `period_index` permits multiple intervals per weekday (e.g., `09:00–13:00` and `16:00–22:00`).
- **Overnight & 24-Hour Support:** Supports `is_24_hours=True`, explicit `is_closed=True`, and overnight intervals (`open_time > close_time`).
- **Contradiction Guard:** `OperatingHoursPeriodDTO` rejects contradictory states (`is_closed=True` alongside `is_24_hours=True`, or open periods missing `open_time`/`close_time`).

---

## 3. Special Hours, Holiday Closures & Timezone Resolution

- **Calendar Overrides:** `BusinessSpecialHours` records date-specific closures or adjusted hours (`specific_date`, `holiday_name`, `is_closed`, `open_time`, `close_time`, `notes`).
- **Timezone-Aware Status Resolution:** Every business and branch validates IANA timezone identifiers via `zoneinfo.ZoneInfo` (e.g., `Asia/Tokyo`, `America/New_York`, `Europe/London`, `Asia/Dubai`).
- `get_location_operating_status` converts UTC timestamps into the branch's local IANA timezone (`ref_utc.astimezone(ZoneInfo(location.timezone))`) and evaluates `BusinessSpecialHours` prior to `BusinessOperatingHours`, ready for future Google Business Profile synchronization.
