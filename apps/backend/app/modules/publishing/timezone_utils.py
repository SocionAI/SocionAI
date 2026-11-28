"""
Timezone & Daylight-Saving-Aware Scheduling Utilities for the Omnichannel Publishing Scheduler.
Always persists canonical UTC datetimes while resolving Business/Location defaults (including Asia/Kolkata),
detecting nonexistent spring-forward DST wall times, and disambiguating fall-back DST folds.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.exceptions import ValidationException


@dataclass(frozen=True, slots=True)
class ResolvedScheduleTimestamp:
    """Validated UTC & localized schedule representation."""

    timezone_name: str
    scheduled_at_utc: datetime
    scheduled_local_iso: str
    is_dst_ambiguous: bool
    fold_used: int
    warnings: list[str]


def validate_timezone_name(tz_name: str | None) -> str:
    """Validates an IANA timezone name cleanly using standard-library ZoneInfo."""
    clean = (tz_name or "").strip() or "UTC"
    try:
        ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValidationException(
            f"Invalid IANA timezone identifier '{clean}'. Use standard names like 'Asia/Kolkata', 'America/New_York', or 'UTC'.",
            details={"timezone": clean},
        ) from exc
    return clean


def resolve_default_timezone(
    *,
    requested_timezone: str | None = None,
    location_timezone: str | None = None,
    business_timezone: str | None = None,
    organization_timezone: str | None = None,
) -> str:
    """Resolves scheduling timezone from explicit input, branch location, business, or org defaults."""
    for candidate in (
        requested_timezone,
        location_timezone,
        business_timezone,
        organization_timezone,
        "UTC",
    ):
        if candidate and candidate.strip():
            return validate_timezone_name(candidate)
    return "UTC"


def _is_nonexistent_dst_wall_time(naive_dt: datetime, tz: ZoneInfo) -> bool:
    """Detects DST spring-forward skipped local times via UTC round-trip equivalence."""
    dt0 = naive_dt.replace(tzinfo=tz, fold=0)
    dt1 = naive_dt.replace(tzinfo=tz, fold=1)
    rt0 = dt0.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
    rt1 = dt1.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
    return rt0 != naive_dt and rt1 != naive_dt


def _is_ambiguous_dst_wall_time(naive_dt: datetime, tz: ZoneInfo) -> bool:
    """Detects DST fall-back repeated wall times where fold=0 and fold=1 yield different UTC times."""
    u0 = naive_dt.replace(tzinfo=tz, fold=0).astimezone(timezone.utc)
    u1 = naive_dt.replace(tzinfo=tz, fold=1).astimezone(timezone.utc)
    return u0 != u1


def resolve_schedule_datetime(
    scheduled_at_input: datetime | str,
    *,
    timezone_name: str = "UTC",
    dst_fold: int = 0,
    min_lead_seconds: int = 60,
    allow_past_for_immediate: bool = False,
) -> ResolvedScheduleTimestamp:
    """
    Converts an ISO string or datetime into canonical UTC + validated local ISO timestamp.
    Rejects nonexistent spring-forward DST gaps and surfaces fall-back ambiguity warnings.
    """
    tz_clean = validate_timezone_name(timezone_name)
    tz = ZoneInfo(tz_clean)
    fold_val = 1 if dst_fold == 1 else 0
    warnings: list[str] = []

    if isinstance(scheduled_at_input, str):
        raw = scheduled_at_input.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise ValidationException(
                f"Invalid ISO-8601 schedule datetime format '{scheduled_at_input}'.",
                details={"scheduled_at": scheduled_at_input},
            ) from exc
    else:
        parsed = scheduled_at_input

    ambiguous = False
    if parsed.tzinfo is None:
        if _is_nonexistent_dst_wall_time(parsed, tz):
            raise ValidationException(
                f"Scheduled local time '{parsed.isoformat()}' does not exist in timezone '{tz_clean}' "
                "due to a Daylight Saving Time spring-forward transition.",
                details={"timezone": tz_clean, "local_time": parsed.isoformat(), "dst_gap": True},
            )
        ambiguous = _is_ambiguous_dst_wall_time(parsed, tz)
        if ambiguous:
            warnings.append(
                f"Local time '{parsed.isoformat()}' occurs twice in '{tz_clean}' (DST fall-back); "
                f"disambiguated using fold={fold_val}."
            )
        local_dt = parsed.replace(tzinfo=tz, fold=fold_val)
        utc_dt = local_dt.astimezone(timezone.utc)
    else:
        utc_dt = parsed.astimezone(timezone.utc)
        local_dt = utc_dt.astimezone(tz)

    now_utc = datetime.now(timezone.utc)
    if not allow_past_for_immediate and utc_dt < now_utc + timedelta(seconds=min_lead_seconds):
        raise ValidationException(
            f"Scheduled time must be at least {min_lead_seconds} seconds in the future (UTC: {now_utc.isoformat()}).",
            details={
                "scheduled_at_utc": utc_dt.isoformat(),
                "min_lead_seconds": min_lead_seconds,
            },
        )

    return ResolvedScheduleTimestamp(
        timezone_name=tz_clean,
        scheduled_at_utc=utc_dt,
        scheduled_local_iso=local_dt.isoformat(),
        is_dst_ambiguous=ambiguous,
        fold_used=fold_val,
        warnings=warnings,
    )


def format_utc_in_timezone(dt_utc: datetime | None, timezone_name: str) -> str | None:
    """Formats a stored UTC timestamp in the selected user or business timezone."""
    if dt_utc is None:
        return None
    tz_clean = validate_timezone_name(timezone_name)
    aware = (
        dt_utc.replace(tzinfo=timezone.utc)
        if dt_utc.tzinfo is None
        else dt_utc.astimezone(timezone.utc)
    )
    return aware.astimezone(ZoneInfo(tz_clean)).isoformat()


def build_calendar_range_bounds(
    *,
    view_mode: str = "month",
    anchor_date: date | None = None,
    timezone_name: str = "UTC",
) -> tuple[datetime, datetime]:
    """Computes inclusive UTC start/end query bounds aligned cleanly to the display timezone."""
    tz = ZoneInfo(validate_timezone_name(timezone_name))
    ref_day = anchor_date or datetime.now(tz).date()
    mode = (view_mode or "month").lower().strip()

    if mode == "day":
        start_local = datetime.combine(ref_day, time.min, tzinfo=tz)
        end_local = start_local + timedelta(days=1) - timedelta(microseconds=1)
    elif mode == "week":
        monday = ref_day - timedelta(days=ref_day.weekday())
        start_local = datetime.combine(monday, time.min, tzinfo=tz)
        end_local = start_local + timedelta(days=7) - timedelta(microseconds=1)
    else:
        first_day = ref_day.replace(day=1)
        if first_day.month == 12:
            next_month = first_day.replace(year=first_day.year + 1, month=1, day=1)
        else:
            next_month = first_day.replace(month=first_day.month + 1, day=1)
        # Pad 6 days before & after for full monthly grid cells
        start_local = datetime.combine(first_day - timedelta(days=6), time.min, tzinfo=tz)
        end_local = datetime.combine(next_month + timedelta(days=6), time.max, tzinfo=tz)

    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)
