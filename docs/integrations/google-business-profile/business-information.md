# Google Business Profile — Business Information Sync & Conflict Detection

---

## 1. Field Diff Inspection (`GET /locations/{gbp_location_id}/diff`)

SocionAI computes deterministic field-by-field comparison between mapped SocionAI `Business` / `BusinessLocation` / `BusinessOperatingHours` / `BusinessSpecialHours` records and cached GBP snapshots:
- `title` (`BusinessLocation.name` / `Business.name` ↔ `location.title`)
- `phoneNumbers` (`primaryPhone`)
- `websiteUri`
- `profile.description` (`750`-character cap)
- `storefrontAddress` (`regionCode`, `administrativeArea`, `locality`, `postalCode`, `addressLines`)
- `regularHours` (Day-of-week `0..6` ↔ `MONDAY..SUNDAY` periods, including split shifts & 24h)
- `specialHours` (`BusinessSpecialHours` ↔ `specialHourPeriods`)
- `categories` (marked read-only in automated diff; requires Google GCID category matching)

## 2. Selective Synchronization (`POST /locations/{gbp_location_id}/sync-info`)

### Import Mode (`mode: "import_to_socionai"`)
Updates selected SocionAI `BusinessLocation` / `Business` fields and operating/special hours directly inside SocionAI Postgres without mutating Google.

### Push Mode (`mode: "push_to_google"`)
1. Requires Google-verified, non-suspended location (`LOCATION_NOT_VERIFIED` otherwise).
2. Builds `PATCH https://mybusinessbusinessinformation.googleapis.com/v1/{location_name}` with explicit `updateMask` restricted to verified writable fields (`ALLOWED_LOCATION_UPDATE_FIELDS`).
3. Supports Google's `validateOnly=true` dry-run mode prior to live commit.
4. Enforces Google's ordering rule: rejects pushing `specialHours` when neither SocionAI nor Google has `regularHours` (`GBP_REGULAR_HOURS_REQUIRED`).
5. Sets `has_pending_edits=true` when edits are pushed because Google may hold edits in moderation review before live Search/Maps display.
