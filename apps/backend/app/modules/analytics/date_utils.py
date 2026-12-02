"""
Timezone-aware date windowing and schedule calculation utilities for Prompt 34 Analytics & BI.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ALLOWED_DATE_PRESETS: tuple[str, ...] = (
    "last_7d",
    "last_14d",
    "last_30d",
    "last_90d",
    "month_to_date",
    "quarter_to_date",
    "year_to_date",
    "custom",
)


@dataclass(frozen=True)
class ResolvedDateWindow:
    preset: str
    timezone_name: str
    start_date: date
    end_date: date
    prev_start_date: date
    prev_end_date: date
    days_count: int
    start_utc: datetime
    end_utc: datetime
    prev_start_utc: datetime
    prev_end_utc: datetime


def validate_timezone(timezone_name: str | None) -> str:
    tz_name = (timezone_name or "UTC").strip() or "UTC"
    try:
        ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unsupported IANA timezone: {tz_name}") from exc
    return tz_name


def resolve_date_window(
    *,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str = "UTC",
    reference_now: datetime | None = None,
) -> ResolvedDateWindow:
    """
    Resolve a local calendar reporting window in `timezone_name` alongside an equal-length
    immediately preceding comparison period and UTC boundaries.
    """
    tz_str = validate_timezone(timezone_name)
    tz = ZoneInfo(tz_str)
    now_local = (reference_now or datetime.now(timezone.utc)).astimezone(tz)
    today_local = now_local.date()

    normalized_preset = (preset or "last_30d").strip().lower()
    if normalized_preset not in ALLOWED_DATE_PRESETS:
        raise ValueError(
            f"Unsupported date preset '{preset}'. Allowed: {', '.join(ALLOWED_DATE_PRESETS)}"
        )

    if start_date is not None and end_date is not None:
        resolved_start = start_date
        resolved_end = end_date
        normalized_preset = "custom"
    elif normalized_preset == "custom":
        resolved_end = end_date or today_local
        resolved_start = start_date or (resolved_end - timedelta(days=29))
    elif normalized_preset == "last_7d":
        resolved_end = today_local
        resolved_start = resolved_end - timedelta(days=6)
    elif normalized_preset == "last_14d":
        resolved_end = today_local
        resolved_start = resolved_end - timedelta(days=13)
    elif normalized_preset == "last_30d":
        resolved_end = today_local
        resolved_start = resolved_end - timedelta(days=29)
    elif normalized_preset == "last_90d":
        resolved_end = today_local
        resolved_start = resolved_end - timedelta(days=89)
    elif normalized_preset == "month_to_date":
        resolved_end = today_local
        resolved_start = resolved_end.replace(day=1)
    elif normalized_preset == "quarter_to_date":
        resolved_end = today_local
        quarter_start_month = ((resolved_end.month - 1) // 3) * 3 + 1
        resolved_start = resolved_end.replace(month=quarter_start_month, day=1)
    else:  # year_to_date
        resolved_end = today_local
        resolved_start = resolved_end.replace(month=1, day=1)

    if resolved_start > resolved_end:
        raise ValueError("start_date cannot be after end_date.")

    days_count = (resolved_end - resolved_start).days + 1
    if days_count > 730:
        raise ValueError("Reporting window cannot exceed 730 days.")

    prev_end = resolved_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days_count - 1)

    start_utc = datetime.combine(resolved_start, time.min, tzinfo=tz).astimezone(timezone.utc)
    end_utc = datetime.combine(resolved_end, time.max, tzinfo=tz).astimezone(timezone.utc)
    prev_start_utc = datetime.combine(prev_start, time.min, tzinfo=tz).astimezone(timezone.utc)
    prev_end_utc = datetime.combine(prev_end, time.max, tzinfo=tz).astimezone(timezone.utc)

    return ResolvedDateWindow(
        preset=normalized_preset,
        timezone_name=tz_str,
        start_date=resolved_start,
        end_date=resolved_end,
        prev_start_date=prev_start,
        prev_end_date=prev_end,
        days_count=days_count,
        start_utc=start_utc,
        end_utc=end_utc,
        prev_start_utc=prev_start_utc,
        prev_end_utc=prev_end_utc,
    )


def compute_next_run_at(
    *,
    frequency: str,
    timezone_name: str = "UTC",
    cron_expression: str | None = None,
    from_dt: datetime | None = None,
) -> datetime:
    """Compute the next scheduled execution timestamp in UTC for recurring BI reports."""
    tz_str = validate_timezone(timezone_name)
    tz = ZoneInfo(tz_str)
    base_local = (from_dt or datetime.now(timezone.utc)).astimezone(tz)
    freq = (frequency or "WEEKLY").strip().upper()

    if freq == "DAILY":
        candidate = (base_local + timedelta(days=1)).replace(
            hour=7, minute=0, second=0, microsecond=0
        )
        return candidate.astimezone(timezone.utc)
    if freq == "WEEKLY":
        days_until_monday = (7 - base_local.weekday()) % 7 or 7
        candidate = (base_local + timedelta(days=days_until_monday)).replace(
            hour=7, minute=0, second=0, microsecond=0
        )
        return candidate.astimezone(timezone.utc)
    if freq == "MONTHLY":
        year = base_local.year + (1 if base_local.month == 12 else 0)
        month = 1 if base_local.month == 12 else base_local.month + 1
        candidate = datetime(year, month, 1, 7, 0, 0, tzinfo=tz)
        return candidate.astimezone(timezone.utc)
    if freq == "CUSTOM":
        if cron_expression:
            parts = cron_expression.strip().split()
            if len(parts) != 5:
                raise ValueError("cron_expression must be a valid 5-field cron string.")
            minute_field, hour_field = parts[0], parts[1]
            minute = (
                int(minute_field) if minute_field.isdigit() and 0 <= int(minute_field) <= 59 else 0
            )
            hour = int(hour_field) if hour_field.isdigit() and 0 <= int(hour_field) <= 23 else 8
            candidate = base_local.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if candidate <= base_local:
                candidate += timedelta(days=1)
            return candidate.astimezone(timezone.utc)
        return (
            (base_local + timedelta(days=1))
            .replace(hour=8, minute=0, second=0, microsecond=0)
            .astimezone(timezone.utc)
        )

    raise ValueError(f"Unsupported schedule frequency '{frequency}'.")
