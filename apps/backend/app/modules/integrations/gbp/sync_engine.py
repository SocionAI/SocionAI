"""
GBP Synchronization & Conflict-Detection Engine.
Translates between SocionAI Business/Location/Hours models and Google Business Profile API schemas,
computes field-level diffs, builds selective PATCH updateMask payloads, and persists synced snapshots.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.business.models import (
    Business,
    BusinessLocation,
    BusinessOperatingHours,
    BusinessSpecialHours,
)
from app.modules.integrations.gbp.client import (
    ALLOWED_LOCATION_UPDATE_FIELDS,
    GBPProviderException,
)
from app.modules.integrations.gbp.models import (
    STAR_RATING_TO_INT,
    GBPPostStatus,
    GBPReviewReplyStatus,
    GBPVerificationStatus,
    GBPVoiceOfMerchantState,
    GoogleBusinessAccount,
    GoogleBusinessLocation,
    GoogleBusinessPost,
    GoogleBusinessReview,
    GoogleBusinessSyncLog,
)

DAY_INT_TO_GOOGLE: dict[int, str] = {
    0: "MONDAY",
    1: "TUESDAY",
    2: "WEDNESDAY",
    3: "THURSDAY",
    4: "FRIDAY",
    5: "SATURDAY",
    6: "SUNDAY",
}
GOOGLE_DAY_TO_INT: dict[str, int] = {v: k for k, v in DAY_INT_TO_GOOGLE.items()}


def parse_google_datetime(raw: Any) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except ValueError:
        return None


def _time_to_google_obj(t: time | None) -> dict[str, int]:
    if t is None:
        return {"hours": 0, "minutes": 0}
    return {"hours": t.hour, "minutes": t.minute}


def _google_obj_to_time(obj: dict[str, Any] | None) -> time | None:
    if not isinstance(obj, dict):
        return None
    hours = int(obj.get("hours", 0))
    minutes = int(obj.get("minutes", 0))
    if hours == 24 and minutes == 0:
        return time(23, 59)
    return time(max(0, min(23, hours)), max(0, min(59, minutes)))


def socionai_hours_to_gbp_regular(hours_rows: list[BusinessOperatingHours]) -> dict[str, Any]:
    """Converts SocionAI BusinessOperatingHours rows into Google Business Info v1 TimePeriods."""
    periods: list[dict[str, Any]] = []
    ordered = sorted(hours_rows, key=lambda r: (r.day_of_week, r.period_index))
    for row in ordered:
        if row.is_closed:
            continue
        day_name = DAY_INT_TO_GOOGLE.get(row.day_of_week)
        if not day_name:
            continue
        if row.is_24_hours:
            periods.append(
                {
                    "openDay": day_name,
                    "openTime": {"hours": 0, "minutes": 0},
                    "closeDay": day_name,
                    "closeTime": {"hours": 24, "minutes": 0},
                }
            )
        elif row.open_time and row.close_time:
            periods.append(
                {
                    "openDay": day_name,
                    "openTime": _time_to_google_obj(row.open_time),
                    "closeDay": day_name,
                    "closeTime": _time_to_google_obj(row.close_time),
                }
            )
    return {"periods": periods}


def gbp_regular_to_socionai_hours(
    location_id: uuid.UUID, regular_hours: dict[str, Any]
) -> list[BusinessOperatingHours]:
    """Converts Google Business Info v1 regularHours.periods into BusinessOperatingHours rows."""
    periods = (regular_hours or {}).get("periods") or []
    grouped: dict[int, list[dict[str, Any]]] = {}
    for p in periods:
        open_day = str(p.get("openDay") or "").upper()
        day_idx = GOOGLE_DAY_TO_INT.get(open_day)
        if day_idx is None:
            continue
        grouped.setdefault(day_idx, []).append(p)

    rows: list[BusinessOperatingHours] = []
    for day_idx, day_periods in sorted(grouped.items()):
        for idx, p in enumerate(day_periods):
            open_obj = p.get("openTime") or {}
            close_obj = p.get("closeTime") or {}
            is_24h = (
                int(open_obj.get("hours", 0)) == 0
                and int(open_obj.get("minutes", 0)) == 0
                and int(close_obj.get("hours", 0)) == 24
            )
            rows.append(
                BusinessOperatingHours(
                    id=uuid.uuid4(),
                    location_id=location_id,
                    day_of_week=day_idx,
                    period_index=idx,
                    open_time=time(0, 0) if is_24h else _google_obj_to_time(open_obj),
                    close_time=time(23, 59) if is_24h else _google_obj_to_time(close_obj),
                    is_closed=False,
                    is_24_hours=is_24h,
                )
            )
    return rows


def socionai_special_hours_to_gbp(special_rows: list[BusinessSpecialHours]) -> dict[str, Any]:
    """Converts SocionAI BusinessSpecialHours rows into Google specialHourPeriods."""
    periods: list[dict[str, Any]] = []
    for row in sorted(special_rows, key=lambda r: r.specific_date):
        g_date = {
            "year": row.specific_date.year,
            "month": row.specific_date.month,
            "day": row.specific_date.day,
        }
        if row.is_closed:
            periods.append({"startDate": g_date, "endDate": g_date, "closed": True})
        else:
            periods.append(
                {
                    "startDate": g_date,
                    "endDate": g_date,
                    "openTime": _time_to_google_obj(row.open_time),
                    "closeTime": _time_to_google_obj(row.close_time),
                    "closed": False,
                }
            )
    return {"specialHourPeriods": periods}


def gbp_special_to_socionai_hours(
    location_id: uuid.UUID, special_hours: dict[str, Any]
) -> list[BusinessSpecialHours]:
    rows: list[BusinessSpecialHours] = []
    for p in (special_hours or {}).get("specialHourPeriods") or []:
        sd = p.get("startDate") or {}
        try:
            spec_date = date(int(sd["year"]), int(sd["month"]), int(sd["day"]))
        except Exception:
            continue
        closed = bool(p.get("closed", False))
        rows.append(
            BusinessSpecialHours(
                id=uuid.uuid4(),
                location_id=location_id,
                specific_date=spec_date,
                is_closed=closed,
                open_time=None if closed else _google_obj_to_time(p.get("openTime")),
                close_time=None if closed else _google_obj_to_time(p.get("closeTime")),
            )
        )
    return rows


def _normalized_gbp_address(loc: GoogleBusinessLocation) -> dict[str, Any]:
    addr = loc.address_payload or {}
    lines = addr.get("addressLines") or []
    return {
        "country": addr.get("regionCode") or "",
        "state": addr.get("administrativeArea") or "",
        "city": addr.get("locality") or "",
        "postal_code": addr.get("postalCode") or "",
        "address_line1": lines[0] if len(lines) > 0 else "",
        "address_line2": lines[1] if len(lines) > 1 else None,
    }


def _normalized_socionai_address(
    business: Business, socionai_loc: BusinessLocation | None
) -> dict[str, Any]:
    if socionai_loc is None:
        return {
            "country": business.country or "",
            "state": "",
            "city": "",
            "postal_code": "",
            "address_line1": "",
            "address_line2": None,
        }
    return {
        "country": socionai_loc.country or "",
        "state": socionai_loc.state or "",
        "city": socionai_loc.city or "",
        "postal_code": socionai_loc.postal_code or "",
        "address_line1": socionai_loc.address_line1 or "",
        "address_line2": socionai_loc.address_line2,
    }


def compute_location_diff(
    gbp_loc: GoogleBusinessLocation,
    business: Business,
    socionai_loc: BusinessLocation | None,
    op_hours: list[BusinessOperatingHours],
    sp_hours: list[BusinessSpecialHours],
) -> tuple[list[dict[str, Any]], int]:
    """Compares normalized SocionAI business/location state with cached GBP location state."""
    socionai_title = socionai_loc.name if socionai_loc else business.name
    socionai_phone = (
        socionai_loc.phone if socionai_loc and socionai_loc.phone else business.phone
    ) or ""
    socionai_website = (
        socionai_loc.website if socionai_loc and socionai_loc.website else business.website
    ) or ""
    socionai_desc = business.long_description or business.short_description or ""
    socionai_addr = _normalized_socionai_address(business, socionai_loc)
    gbp_addr = _normalized_gbp_address(gbp_loc)
    socionai_reg_hours = socionai_hours_to_gbp_regular(op_hours)
    socionai_sp_hours = socionai_special_hours_to_gbp(sp_hours)
    gbp_reg_hours = gbp_loc.regular_hours_payload or {"periods": []}
    gbp_sp_hours = gbp_loc.special_hours_payload or {"specialHourPeriods": []}
    gbp_primary_cat = ((gbp_loc.categories_payload or {}).get("primaryCategory") or {}).get(
        "displayName"
    )

    unverified_note = (
        None
        if gbp_loc.is_verified and not gbp_loc.is_suspended
        else "Location must be Google-verified (and not suspended) before pushing edits to Google."
    )
    special_hours_note = unverified_note
    if special_hours_note is None and not (
        socionai_reg_hours.get("periods") or gbp_reg_hours.get("periods")
    ):
        special_hours_note = "Google API requires regularHours to be populated before specialHours."

    items: list[dict[str, Any]] = [
        {
            "field_key": "title",
            "label": "Business / Location Name",
            "socionai_value": socionai_title,
            "gbp_value": gbp_loc.title,
            "has_conflict": (socionai_title or "").strip() != (gbp_loc.title or "").strip(),
            "is_writable_to_google": gbp_loc.is_verified and not gbp_loc.is_suspended,
            "restriction_note": unverified_note,
        },
        {
            "field_key": "phoneNumbers",
            "label": "Primary Phone",
            "socionai_value": socionai_phone,
            "gbp_value": gbp_loc.primary_phone or "",
            "has_conflict": socionai_phone.strip() != (gbp_loc.primary_phone or "").strip(),
            "is_writable_to_google": gbp_loc.is_verified and not gbp_loc.is_suspended,
            "restriction_note": unverified_note,
        },
        {
            "field_key": "websiteUri",
            "label": "Website URL",
            "socionai_value": socionai_website,
            "gbp_value": gbp_loc.website_uri or "",
            "has_conflict": socionai_website.strip().rstrip("/")
            != (gbp_loc.website_uri or "").strip().rstrip("/"),
            "is_writable_to_google": gbp_loc.is_verified and not gbp_loc.is_suspended,
            "restriction_note": unverified_note,
        },
        {
            "field_key": "profile.description",
            "label": "Business Description",
            "socionai_value": socionai_desc,
            "gbp_value": gbp_loc.profile_description or "",
            "has_conflict": socionai_desc.strip() != (gbp_loc.profile_description or "").strip(),
            "is_writable_to_google": gbp_loc.is_verified and not gbp_loc.is_suspended,
            "restriction_note": unverified_note,
        },
        {
            "field_key": "storefrontAddress",
            "label": "Storefront Address",
            "socionai_value": socionai_addr,
            "gbp_value": gbp_addr,
            "has_conflict": socionai_addr != gbp_addr,
            "is_writable_to_google": gbp_loc.is_verified and not gbp_loc.is_suspended,
            "restriction_note": (
                unverified_note or "Address updates may trigger Google re-verification."
            ),
        },
        {
            "field_key": "regularHours",
            "label": "Regular Operating Hours",
            "socionai_value": socionai_reg_hours,
            "gbp_value": gbp_reg_hours,
            "has_conflict": (socionai_reg_hours.get("periods") or [])
            != (gbp_reg_hours.get("periods") or []),
            "is_writable_to_google": gbp_loc.is_verified and not gbp_loc.is_suspended,
            "restriction_note": unverified_note,
        },
        {
            "field_key": "specialHours",
            "label": "Holiday / Special Hours",
            "socionai_value": socionai_sp_hours,
            "gbp_value": gbp_sp_hours,
            "has_conflict": (socionai_sp_hours.get("specialHourPeriods") or [])
            != (gbp_sp_hours.get("specialHourPeriods") or []),
            "is_writable_to_google": (
                gbp_loc.is_verified
                and not gbp_loc.is_suspended
                and bool(socionai_reg_hours.get("periods") or gbp_reg_hours.get("periods"))
            ),
            "restriction_note": special_hours_note,
        },
        {
            "field_key": "categories",
            "label": "Primary Category (Read/Taxonomy Match)",
            "socionai_value": business.business_type,
            "gbp_value": gbp_primary_cat,
            "has_conflict": False,
            "is_writable_to_google": False,
            "restriction_note": "Categories require Google GCID taxonomy IDs; managed via Google category selector.",
        },
    ]
    conflict_count = sum(1 for item in items if item["has_conflict"])
    return items, conflict_count


def build_google_patch_payload(
    *,
    requested_fields: list[str] | None,
    gbp_loc: GoogleBusinessLocation,
    business: Business,
    socionai_loc: BusinessLocation | None,
    op_hours: list[BusinessOperatingHours],
    sp_hours: list[BusinessSpecialHours],
) -> tuple[dict[str, Any], list[str], list[str]]:
    """
    Builds a selective PATCH payload + updateMask list containing only explicitly allowed fields.
    Returns (payload, update_mask, skipped_fields).
    """
    candidates = requested_fields or [
        "title",
        "phoneNumbers",
        "websiteUri",
        "profile.description",
        "storefrontAddress",
        "regularHours",
    ]
    invalid = [f for f in candidates if f not in ALLOWED_LOCATION_UPDATE_FIELDS]
    if invalid:
        raise GBPProviderException(
            f"Read-only or unsupported fields requested for Google updateMask: {', '.join(invalid)}.",
            code="INVALID_UPDATE_MASK",
            status_code=400,
        )

    payload: dict[str, Any] = {}
    update_mask: list[str] = []
    skipped: list[str] = []

    socionai_reg = socionai_hours_to_gbp_regular(op_hours)
    has_reg_hours = bool(
        socionai_reg.get("periods") or (gbp_loc.regular_hours_payload or {}).get("periods")
    )

    for field in candidates:
        if field == "title":
            val = (socionai_loc.name if socionai_loc else business.name) or ""
            if val:
                payload["title"] = val
                update_mask.append("title")
        elif field == "phoneNumbers":
            phone = (
                socionai_loc.phone if socionai_loc and socionai_loc.phone else business.phone
            ) or ""
            if phone:
                payload["phoneNumbers"] = {"primaryPhone": phone}
                update_mask.append("phoneNumbers")
            else:
                skipped.append("phoneNumbers")
        elif field == "websiteUri":
            site = (
                socionai_loc.website if socionai_loc and socionai_loc.website else business.website
            ) or ""
            if site:
                payload["websiteUri"] = site
                update_mask.append("websiteUri")
            else:
                skipped.append("websiteUri")
        elif field == "profile.description":
            desc = business.long_description or business.short_description or ""
            if desc:
                payload["profile"] = {"description": desc[:750]}
                update_mask.append("profile.description")
            else:
                skipped.append("profile.description")
        elif field == "storefrontAddress":
            if socionai_loc is None:
                skipped.append("storefrontAddress")
                continue
            lines = [socionai_loc.address_line1]
            if socionai_loc.address_line2:
                lines.append(socionai_loc.address_line2)
            payload["storefrontAddress"] = {
                "regionCode": socionai_loc.country,
                "administrativeArea": socionai_loc.state or "",
                "locality": socionai_loc.city,
                "postalCode": socionai_loc.postal_code or "",
                "addressLines": lines,
            }
            update_mask.append("storefrontAddress")
        elif field == "regularHours":
            if socionai_reg.get("periods"):
                payload["regularHours"] = socionai_reg
                update_mask.append("regularHours")
            else:
                skipped.append("regularHours")
        elif field == "specialHours":
            socionai_sp = socionai_special_hours_to_gbp(sp_hours)
            if not has_reg_hours:
                raise GBPProviderException(
                    "Google Business Profile API requires regularHours to exist before setting specialHours.",
                    code="GBP_REGULAR_HOURS_REQUIRED",
                    status_code=400,
                )
            if socionai_sp.get("specialHourPeriods"):
                payload["specialHours"] = socionai_sp
                update_mask.append("specialHours")
            else:
                skipped.append("specialHours")
        else:
            skipped.append(field)

    return payload, update_mask, skipped


async def apply_import_to_socionai(
    db: AsyncSession,
    *,
    requested_fields: list[str] | None,
    gbp_loc: GoogleBusinessLocation,
    business: Business,
    socionai_loc: BusinessLocation | None,
) -> tuple[list[str], list[str]]:
    """Selectively imports verified GBP location fields into SocionAI Business / BusinessLocation."""
    fields = requested_fields or [
        "title",
        "phoneNumbers",
        "websiteUri",
        "profile.description",
        "storefrontAddress",
        "regularHours",
        "specialHours",
    ]
    applied: list[str] = []
    skipped: list[str] = []

    for field in fields:
        if field == "title":
            if socionai_loc is not None:
                socionai_loc.name = gbp_loc.title[:200]
            else:
                business.name = gbp_loc.title[:200]
            applied.append("title")
        elif field == "phoneNumbers":
            if gbp_loc.primary_phone:
                if socionai_loc is not None:
                    socionai_loc.phone = gbp_loc.primary_phone[:50]
                else:
                    business.phone = gbp_loc.primary_phone[:50]
                applied.append("phoneNumbers")
            else:
                skipped.append("phoneNumbers")
        elif field == "websiteUri":
            if gbp_loc.website_uri:
                if socionai_loc is not None:
                    socionai_loc.website = gbp_loc.website_uri[:500]
                else:
                    business.website = gbp_loc.website_uri[:500]
                applied.append("websiteUri")
            else:
                skipped.append("websiteUri")
        elif field == "profile.description":
            if gbp_loc.profile_description:
                business.long_description = gbp_loc.profile_description
                if not business.short_description:
                    business.short_description = gbp_loc.profile_description[:480]
                applied.append("profile.description")
            else:
                skipped.append("profile.description")
        elif field == "storefrontAddress":
            addr = _normalized_gbp_address(gbp_loc)
            if socionai_loc is not None and addr.get("city") and addr.get("address_line1"):
                if addr.get("country"):
                    socionai_loc.country = str(addr["country"])[:2]
                socionai_loc.state = (addr.get("state") or "")[:100] or None
                socionai_loc.city = str(addr["city"])[:100]
                socionai_loc.postal_code = (addr.get("postal_code") or "")[:30] or None
                socionai_loc.address_line1 = str(addr["address_line1"])[:255]
                socionai_loc.address_line2 = (addr.get("address_line2") or "")[:255] or None
                applied.append("storefrontAddress")
            else:
                skipped.append("storefrontAddress")
        elif field == "regularHours":
            if socionai_loc is not None and (gbp_loc.regular_hours_payload or {}).get("periods"):
                await db.execute(
                    delete(BusinessOperatingHours).where(
                        BusinessOperatingHours.location_id == socionai_loc.id
                    )
                )
                for row in gbp_regular_to_socionai_hours(
                    socionai_loc.id, gbp_loc.regular_hours_payload
                ):
                    db.add(row)
                applied.append("regularHours")
            else:
                skipped.append("regularHours")
        elif field == "specialHours":
            if socionai_loc is not None and (gbp_loc.special_hours_payload or {}).get(
                "specialHourPeriods"
            ):
                await db.execute(
                    delete(BusinessSpecialHours).where(
                        BusinessSpecialHours.location_id == socionai_loc.id
                    )
                )
                for row in gbp_special_to_socionai_hours(
                    socionai_loc.id, gbp_loc.special_hours_payload
                ):
                    db.add(row)
                applied.append("specialHours")
            else:
                skipped.append("specialHours")
        else:
            skipped.append(field)

    await db.flush()
    return applied, skipped


async def upsert_gbp_account(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    raw_account: dict[str, Any],
    external_account_id: uuid.UUID | None = None,
) -> GoogleBusinessAccount:
    g_name = str(raw_account.get("name") or "")
    row = (
        await db.execute(
            select(GoogleBusinessAccount).where(
                GoogleBusinessAccount.connection_id == connection_id,
                GoogleBusinessAccount.google_account_name == g_name,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if row is None:
        row = GoogleBusinessAccount(
            id=uuid.uuid4(),
            organization_id=organization_id,
            connection_id=connection_id,
            external_account_id=external_account_id,
            google_account_name=g_name,
            account_number=raw_account.get("accountNumber"),
            account_name=str(raw_account.get("accountName") or g_name),
            account_type=str(raw_account.get("type") or "PERSONAL"),
            role=raw_account.get("role"),
            verification_state=raw_account.get("verificationState"),
            vetted_state=raw_account.get("vettedState"),
            permission_level=raw_account.get("permissionLevel"),
            primary_owner=raw_account.get("primaryOwner"),
            raw_metadata=raw_account,
            last_discovered_at=now,
        )
        db.add(row)
    else:
        row.external_account_id = external_account_id or row.external_account_id
        row.account_number = raw_account.get("accountNumber") or row.account_number
        row.account_name = str(raw_account.get("accountName") or row.account_name)
        row.account_type = str(raw_account.get("type") or row.account_type)
        row.role = raw_account.get("role") or row.role
        row.verification_state = raw_account.get("verificationState") or row.verification_state
        row.vetted_state = raw_account.get("vettedState") or row.vetted_state
        row.permission_level = raw_account.get("permissionLevel") or row.permission_level
        row.raw_metadata = raw_account
        row.last_discovered_at = now
    await db.flush()
    return row


async def upsert_gbp_location(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    gbp_account: GoogleBusinessAccount,
    raw_loc: dict[str, Any],
    external_account_id: uuid.UUID | None = None,
) -> GoogleBusinessLocation:
    g_name = str(raw_loc.get("name") or "")
    meta = raw_loc.get("metadata") or {}
    phones = raw_loc.get("phoneNumbers") or {}
    profile = raw_loc.get("profile") or {}
    ver_status = str(raw_loc.get("verificationStatus") or "").upper()
    vom_state = str(raw_loc.get("voiceOfMerchantState") or "").upper()

    is_verified = bool(
        raw_loc.get("isVerified")
        if "isVerified" in raw_loc
        else (
            meta.get("locationVerified")
            or meta.get("hasVoiceOfMerchant")
            or ver_status == GBPVerificationStatus.VERIFIED.value
        )
    )
    is_suspended = bool(
        ver_status == GBPVerificationStatus.SUSPENDED.value
        or vom_state == GBPVoiceOfMerchantState.SUSPENDED.value
    )
    is_duplicate = bool(
        meta.get("duplicateLocation") or vom_state == GBPVoiceOfMerchantState.DUPLICATE.value
    )
    if not ver_status:
        ver_status = (
            GBPVerificationStatus.SUSPENDED.value
            if is_suspended
            else (
                GBPVerificationStatus.VERIFIED.value
                if is_verified
                else GBPVerificationStatus.UNVERIFIED.value
            )
        )
    if not vom_state:
        vom_state = (
            GBPVoiceOfMerchantState.SUSPENDED.value
            if is_suspended
            else (
                GBPVoiceOfMerchantState.COMPLIANT.value
                if is_verified
                else GBPVoiceOfMerchantState.UNVERIFIED.value
            )
        )

    v4_path = raw_loc.get("v4_path") or f"{gbp_account.google_account_name}/{g_name}"
    can_operate = is_verified and not is_suspended

    row = (
        await db.execute(
            select(GoogleBusinessLocation).where(
                GoogleBusinessLocation.connection_id == connection_id,
                GoogleBusinessLocation.google_location_name == g_name,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if row is None:
        row = GoogleBusinessLocation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            connection_id=connection_id,
            gbp_account_id=gbp_account.id,
            external_account_id=external_account_id,
            google_location_name=g_name,
            google_v4_location_path=v4_path,
            place_id=meta.get("placeId"),
            store_code=raw_loc.get("storeCode"),
            title=str(raw_loc.get("title") or g_name),
            language_code=str(raw_loc.get("languageCode") or "en"),
            primary_phone=phones.get("primaryPhone"),
            additional_phones=list(phones.get("additionalPhones") or []),
            website_uri=raw_loc.get("websiteUri"),
            profile_description=profile.get("description"),
            address_payload=dict(raw_loc.get("storefrontAddress") or {}),
            latlng_payload=dict(raw_loc.get("latlng") or {}),
            regular_hours_payload=dict(raw_loc.get("regularHours") or {}),
            special_hours_payload=dict(raw_loc.get("specialHours") or {}),
            categories_payload=dict(raw_loc.get("categories") or {}),
            service_items_payload=list(raw_loc.get("serviceItems") or []),
            attributes_payload=list(raw_loc.get("attributes") or []),
            maps_uri=meta.get("mapsUri"),
            new_review_uri=meta.get("newReviewUri"),
            verification_status=ver_status,
            voice_of_merchant_state=vom_state,
            is_verified=is_verified,
            is_suspended=is_suspended,
            is_duplicate=is_duplicate,
            can_modify_info=can_operate,
            can_reply_reviews=can_operate,
            can_publish_posts=can_operate,
            has_pending_edits=bool(meta.get("hasPendingEdits", False)),
            last_synced_at=now,
            raw_snapshot=raw_loc,
        )
        db.add(row)
    else:
        row.gbp_account_id = gbp_account.id
        row.external_account_id = external_account_id or row.external_account_id
        row.google_v4_location_path = v4_path
        row.place_id = meta.get("placeId") or row.place_id
        row.store_code = raw_loc.get("storeCode") or row.store_code
        row.title = str(raw_loc.get("title") or row.title)
        row.language_code = str(raw_loc.get("languageCode") or row.language_code)
        row.primary_phone = phones.get("primaryPhone")
        row.additional_phones = list(phones.get("additionalPhones") or [])
        row.website_uri = raw_loc.get("websiteUri")
        row.profile_description = profile.get("description")
        row.address_payload = dict(raw_loc.get("storefrontAddress") or {})
        row.latlng_payload = dict(raw_loc.get("latlng") or {})
        row.regular_hours_payload = dict(raw_loc.get("regularHours") or {})
        row.special_hours_payload = dict(raw_loc.get("specialHours") or {})
        row.categories_payload = dict(raw_loc.get("categories") or {})
        row.service_items_payload = list(raw_loc.get("serviceItems") or [])
        row.maps_uri = meta.get("mapsUri") or row.maps_uri
        row.new_review_uri = meta.get("newReviewUri") or row.new_review_uri
        row.verification_status = ver_status
        row.voice_of_merchant_state = vom_state
        row.is_verified = is_verified
        row.is_suspended = is_suspended
        row.is_duplicate = is_duplicate
        row.can_modify_info = can_operate
        row.can_reply_reviews = can_operate
        row.can_publish_posts = can_operate
        row.last_synced_at = now
        row.raw_snapshot = raw_loc
    await db.flush()
    return row


async def upsert_gbp_review(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    gbp_location: GoogleBusinessLocation,
    raw_review: dict[str, Any],
) -> GoogleBusinessReview:
    review_id = str(raw_review.get("reviewId") or str(raw_review.get("name", "")).split("/")[-1])
    review_name = str(
        raw_review.get("name") or f"{gbp_location.google_v4_location_path}/reviews/{review_id}"
    )
    reviewer = raw_review.get("reviewer") or {}
    star = str(raw_review.get("starRating") or "FIVE").upper()
    num_rating = STAR_RATING_TO_INT.get(star, 5)
    reply_obj = raw_review.get("reviewReply") or {}
    reply_text = reply_obj.get("comment")
    has_reply = bool(reply_text)
    reply_status = (
        GBPReviewReplyStatus.REPLIED.value if has_reply else GBPReviewReplyStatus.UNREPLIED.value
    )

    row = (
        await db.execute(
            select(GoogleBusinessReview).where(
                GoogleBusinessReview.gbp_location_id == gbp_location.id,
                GoogleBusinessReview.review_id == review_id,
            )
        )
    ).scalar_one_or_none()

    if row is None:
        row = GoogleBusinessReview(
            id=uuid.uuid4(),
            organization_id=organization_id,
            gbp_location_id=gbp_location.id,
            google_review_name=review_name,
            review_id=review_id,
            reviewer_display_name=reviewer.get("displayName"),
            reviewer_profile_photo_url=reviewer.get("profilePhotoUrl"),
            is_anonymous=bool(reviewer.get("isAnonymous", False)),
            star_rating=star,
            numeric_rating=num_rating,
            comment=raw_review.get("comment"),
            review_created_at=parse_google_datetime(raw_review.get("createTime")),
            review_updated_at=parse_google_datetime(raw_review.get("updateTime")),
            reply_comment=reply_text,
            reply_updated_at=parse_google_datetime(reply_obj.get("updateTime")),
            has_reply=has_reply,
            reply_status=reply_status,
            raw_payload=raw_review,
        )
        db.add(row)
    else:
        row.google_review_name = review_name
        row.reviewer_display_name = reviewer.get("displayName") or row.reviewer_display_name
        row.reviewer_profile_photo_url = reviewer.get("profilePhotoUrl")
        row.is_anonymous = bool(reviewer.get("isAnonymous", False))
        row.star_rating = star
        row.numeric_rating = num_rating
        row.comment = raw_review.get("comment")
        row.review_updated_at = parse_google_datetime(raw_review.get("updateTime"))
        row.reply_comment = reply_text
        row.reply_updated_at = parse_google_datetime(reply_obj.get("updateTime"))
        row.has_reply = has_reply
        row.reply_status = reply_status
        row.raw_payload = raw_review
    await db.flush()
    return row


async def upsert_remote_gbp_post(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    gbp_location: GoogleBusinessLocation,
    raw_post: dict[str, Any],
) -> GoogleBusinessPost:
    post_name = str(raw_post.get("name") or "")
    remote_id = post_name.split("/")[-1] if post_name else None
    row = (
        await db.execute(
            select(GoogleBusinessPost).where(
                GoogleBusinessPost.gbp_location_id == gbp_location.id,
                GoogleBusinessPost.local_post_name == post_name,
            )
        )
    ).scalar_one_or_none()

    pub_at = parse_google_datetime(raw_post.get("createTime"))
    if row is None:
        row = GoogleBusinessPost(
            id=uuid.uuid4(),
            organization_id=organization_id,
            gbp_location_id=gbp_location.id,
            local_post_name=post_name,
            remote_post_id=remote_id,
            topic_type=str(raw_post.get("topicType") or "STANDARD"),
            summary=raw_post.get("summary"),
            language_code=str(raw_post.get("languageCode") or "en"),
            call_to_action=raw_post.get("callToAction"),
            event_payload=raw_post.get("event"),
            offer_payload=raw_post.get("offer"),
            media_items=list(raw_post.get("media") or []),
            published_at=pub_at,
            search_url=raw_post.get("searchUrl"),
            state=raw_post.get("state") or "LIVE",
            status=GBPPostStatus.PUBLISHED.value,
            raw_payload=raw_post,
        )
        db.add(row)
    else:
        row.topic_type = str(raw_post.get("topicType") or row.topic_type)
        row.summary = raw_post.get("summary")
        row.call_to_action = raw_post.get("callToAction")
        row.event_payload = raw_post.get("event")
        row.offer_payload = raw_post.get("offer")
        row.media_items = list(raw_post.get("media") or [])
        row.search_url = raw_post.get("searchUrl") or row.search_url
        row.state = raw_post.get("state") or row.state
        row.status = GBPPostStatus.PUBLISHED.value
        row.raw_payload = raw_post
    await db.flush()
    return row


def create_gbp_sync_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    sync_type: str,
    status_val: str,
    gbp_location_id: uuid.UUID | None = None,
    sync_job_id: uuid.UUID | None = None,
    items_discovered: int = 0,
    items_updated: int = 0,
    conflicts_detected: int = 0,
    error_code: str | None = None,
    sanitized_error: str | None = None,
    details: dict[str, Any] | None = None,
) -> GoogleBusinessSyncLog:
    log_row = GoogleBusinessSyncLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        gbp_location_id=gbp_location_id,
        sync_job_id=sync_job_id,
        sync_type=sync_type,
        status=status_val,
        items_discovered=items_discovered,
        items_updated=items_updated,
        conflicts_detected=conflicts_detected,
        error_code=error_code,
        sanitized_error=sanitized_error,
        details=details or {},
    )
    db.add(log_row)
    return log_row
