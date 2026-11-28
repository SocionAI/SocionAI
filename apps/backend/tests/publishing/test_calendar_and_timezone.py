"""
Unit Tests: Timezone & DST Resolution, Calendar Bounds & Publishing Lifecycle State Machine.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.core.exceptions import ValidationException
from app.modules.publishing.state_machine import (
    CANCELLED,
    DRAFT,
    FAILED,
    PARTIALLY_PUBLISHED,
    PAUSED,
    PUBLISHED,
    PUBLISHING,
    QUEUED,
    REQUIRES_ATTENTION,
    SCHEDULED,
    UPLOADING,
    compute_aggregate_schedule_status,
    validate_target_transition,
)
from app.modules.publishing.timezone_utils import (
    build_calendar_range_bounds,
    format_utc_in_timezone,
    resolve_default_timezone,
    resolve_schedule_datetime,
    validate_timezone_name,
)


def test_timezone_validation_and_hierarchy() -> None:
    assert validate_timezone_name("Asia/Kolkata") == "Asia/Kolkata"
    assert validate_timezone_name(None) == "UTC"
    with pytest.raises(ValidationException):
        validate_timezone_name("Mars/Olympus_Mons")

    assert (
        resolve_default_timezone(
            requested_timezone=None,
            location_timezone="Asia/Kolkata",
            business_timezone="America/New_York",
        )
        == "Asia/Kolkata"
    )
    assert (
        resolve_default_timezone(
            requested_timezone="Europe/London",
            location_timezone="Asia/Kolkata",
            business_timezone="America/New_York",
        )
        == "Europe/London"
    )


def test_asia_kolkata_converts_accurately_to_utc() -> None:
    # IST (+05:30): 2030-05-10 14:30:00 IST -> 2030-05-10 09:00:00 UTC
    res = resolve_schedule_datetime(
        "2030-05-10T14:30:00",
        timezone_name="Asia/Kolkata",
        min_lead_seconds=60,
    )
    assert res.timezone_name == "Asia/Kolkata"
    assert res.scheduled_at_utc == datetime(2030, 5, 10, 9, 0, tzinfo=timezone.utc)
    assert res.scheduled_local_iso.endswith("+05:30")
    assert (
        format_utc_in_timezone(res.scheduled_at_utc, "Asia/Kolkata") == "2030-05-10T14:30:00+05:30"
    )


def test_dst_spring_forward_gap_is_rejected() -> None:
    # America/New_York skips 02:00..02:59 on 2027-03-14
    with pytest.raises(ValidationException) as exc:
        resolve_schedule_datetime(
            "2027-03-14T02:30:00",
            timezone_name="America/New_York",
            allow_past_for_immediate=True,
        )
    assert "Daylight Saving Time" in exc.value.message


def test_dst_fall_back_ambiguity_disambiguated_by_fold() -> None:
    # America/New_York repeats 01:00..01:59 on 2027-11-07
    res0 = resolve_schedule_datetime(
        "2027-11-07T01:30:00",
        timezone_name="America/New_York",
        dst_fold=0,
        allow_past_for_immediate=True,
    )
    res1 = resolve_schedule_datetime(
        "2027-11-07T01:30:00",
        timezone_name="America/New_York",
        dst_fold=1,
        allow_past_for_immediate=True,
    )
    assert res0.is_dst_ambiguous is True
    assert res1.is_dst_ambiguous is True
    assert res0.fold_used == 0
    assert res1.fold_used == 1
    assert (res1.scheduled_at_utc - res0.scheduled_at_utc).total_seconds() == 3600
    assert len(res0.warnings) == 1


def test_past_schedule_rejected_unless_immediate() -> None:
    with pytest.raises(ValidationException):
        resolve_schedule_datetime("2020-01-01T10:00:00", timezone_name="UTC")

    ok = resolve_schedule_datetime(
        "2020-01-01T10:00:00", timezone_name="UTC", allow_past_for_immediate=True
    )
    assert ok.scheduled_at_utc.year == 2020


def test_calendar_range_bounds_alignment() -> None:
    d_start, d_end = build_calendar_range_bounds(
        view_mode="day", anchor_date=date(2030, 5, 10), timezone_name="Asia/Kolkata"
    )
    # 2030-05-10 00:00 IST == 2030-05-09 18:30 UTC
    assert d_start == datetime(2030, 5, 9, 18, 30, tzinfo=timezone.utc)
    assert d_end > d_start

    w_start, w_end = build_calendar_range_bounds(
        view_mode="week", anchor_date=date(2030, 5, 10), timezone_name="UTC"
    )
    assert (w_end - w_start).days == 6

    m_start, m_end = build_calendar_range_bounds(
        view_mode="month", anchor_date=date(2030, 5, 10), timezone_name="UTC"
    )
    assert (m_end - m_start).days >= 40


def test_state_machine_transitions_and_partial_aggregate_rollup() -> None:
    assert validate_target_transition(DRAFT, SCHEDULED) == SCHEDULED
    assert validate_target_transition(SCHEDULED, QUEUED) == QUEUED
    assert validate_target_transition(QUEUED, PUBLISHING) == PUBLISHING
    assert validate_target_transition(PUBLISHING, UPLOADING) == UPLOADING
    assert validate_target_transition(UPLOADING, PUBLISHED) == PUBLISHED
    assert validate_target_transition(FAILED, QUEUED) == QUEUED
    assert validate_target_transition(PAUSED, SCHEDULED) == SCHEDULED

    with pytest.raises(ValidationException):
        validate_target_transition(PUBLISHED, CANCELLED)
    with pytest.raises(ValidationException):
        validate_target_transition(CANCELLED, SCHEDULED)

    assert compute_aggregate_schedule_status([PUBLISHED, PUBLISHED]) == PUBLISHED
    assert compute_aggregate_schedule_status([PUBLISHED, FAILED]) == PARTIALLY_PUBLISHED
    assert compute_aggregate_schedule_status([PUBLISHED, CANCELLED]) == PARTIALLY_PUBLISHED
    assert compute_aggregate_schedule_status([CANCELLED, CANCELLED]) == CANCELLED
    assert compute_aggregate_schedule_status([FAILED, FAILED]) == FAILED
    assert compute_aggregate_schedule_status([SCHEDULED, REQUIRES_ATTENTION]) == REQUIRES_ATTENTION
    assert compute_aggregate_schedule_status([PAUSED, PAUSED]) == PAUSED
