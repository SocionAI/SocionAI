"""
Unit Tests for Prompt 34 Analytics Date/Timezone Windowing, Metric Catalog, Pure-Python
PDF/XLSX/CSV Exporters, Derived Ratio Safety & GBP Performance Adapter.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.modules.analytics.aggregator import _deduplicate_points
from app.modules.analytics.catalog import (
    METRIC_SPEC_BY_KEY,
    PLATFORM_CAPABILITY_MATRIX,
    SUPPORTED_PLATFORMS,
    SYSTEM_REPORT_TEMPLATES,
)
from app.modules.analytics.date_utils import compute_next_run_at, resolve_date_window
from app.modules.analytics.exporters import (
    generate_report_export,
    render_csv_bytes,
    sanitize_cell,
)
from app.modules.analytics.providers import NormalizedRollupPoint
from app.modules.analytics.schemas import MetricAvailabilityStatus
from app.modules.analytics.service import _compute_derived_ratios
from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter


def test_date_window_timezone_and_previous_period() -> None:
    ref = datetime(2026, 6, 15, 2, 30, tzinfo=timezone.utc)
    # In America/New_York (UTC-4), 2026-06-15 02:30 UTC is 2026-06-14 22:30 EDT!
    win_ny = resolve_date_window(
        preset="last_7d", timezone_name="America/New_York", reference_now=ref
    )
    assert win_ny.end_date == date(2026, 6, 14)
    assert win_ny.start_date == date(2026, 6, 8)
    assert win_ny.days_count == 7
    assert win_ny.prev_end_date == date(2026, 6, 7)
    assert win_ny.prev_start_date == date(2026, 6, 1)

    win_custom = resolve_date_window(
        preset="custom",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 10),
        timezone_name="Asia/Kolkata",
    )
    assert win_custom.days_count == 10
    assert win_custom.prev_start_date == date(2026, 4, 21)
    assert win_custom.prev_end_date == date(2026, 4, 30)

    with pytest.raises(ValueError):
        resolve_date_window(
            start_date=date(2026, 5, 10),
            end_date=date(2026, 5, 1),
        )

    with pytest.raises(ValueError):
        resolve_date_window(timezone_name="Invalid/Zone")


def test_compute_next_run_schedules() -> None:
    base = datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc)
    nxt_daily = compute_next_run_at(frequency="DAILY", timezone_name="UTC", from_dt=base)
    assert nxt_daily > base
    nxt_weekly = compute_next_run_at(frequency="WEEKLY", timezone_name="UTC", from_dt=base)
    assert nxt_weekly > base
    nxt_monthly = compute_next_run_at(frequency="MONTHLY", timezone_name="UTC", from_dt=base)
    assert nxt_monthly.month == 7


def test_catalog_covers_all_ten_platforms_and_eight_templates() -> None:
    assert len(SUPPORTED_PLATFORMS) == 10
    for pkey in SUPPORTED_PLATFORMS:
        assert pkey in PLATFORM_CAPABILITY_MATRIX
        assert len(PLATFORM_CAPABILITY_MATRIX[pkey]["supported_metrics"]) >= 4
    assert len(SYSTEM_REPORT_TEMPLATES) == 18
    template_keys = {t["template_key"] for t in SYSTEM_REPORT_TEMPLATES}
    assert "monthly_marketing_performance" in template_keys
    assert "website_seo_audit" in template_keys
    assert METRIC_SPEC_BY_KEY["spend"].is_financial is True
    assert METRIC_SPEC_BY_KEY["roas"].is_advertising is True


def test_exporters_pdf_xlsx_csv_and_formula_injection_defense() -> None:
    assert sanitize_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert sanitize_cell("+SUM(1,2)") == "'+SUM(1,2)"
    assert sanitize_cell("@evil") == "'@evil"

    headers = ["Platform", "Impressions", "Formula Test"]
    rows = [
        ["Google Business", 1250, '=HYPERLINK("http://evil")'],
        ["Google Ads", 4800, "Normal Note"],
    ]

    csv_bytes = render_csv_bytes(
        title="Executive Report",
        subtitle="Period: 2026-06-01 to 2026-06-14",
        headers=headers,
        rows=rows,
    )
    csv_text = csv_bytes.decode("utf-8")
    assert "'=HYPERLINK" in csv_text
    assert "Google Business" in csv_text

    xlsx_bytes, xlsx_mime, xlsx_ext, xlsx_sha = generate_report_export(
        export_format="XLSX",
        title="Executive Report",
        subtitle="Period: 2026-06-01 to 2026-06-14",
        headers=headers,
        rows=rows,
    )
    assert xlsx_ext == "xlsx"
    assert "spreadsheetml" in xlsx_mime
    assert len(xlsx_sha) == 64
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "xl/workbook.xml" in names
        assert "xl/worksheets/sheet1.xml" in names
        assert b"'=HYPERLINK" in zf.read("xl/sharedStrings.xml")

    pdf_bytes, pdf_mime, pdf_ext, _ = generate_report_export(
        export_format="PDF",
        title="Executive Report",
        subtitle="Period: 2026-06-01 to 2026-06-14",
        headers=headers,
        rows=rows,
    )
    assert pdf_ext == "pdf"
    assert pdf_mime == "application/pdf"
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_bytes


def test_aggregator_deduplication_and_derived_ratios_safety() -> None:
    d = date(2026, 6, 10)
    pts = [
        NormalizedRollupPoint("gbp", "impressions", d, Decimal("100"), scope_key="gbp:loc1"),
        NormalizedRollupPoint("gbp", "impressions", d, Decimal("120"), scope_key="gbp:loc1"),
        NormalizedRollupPoint("meta", "impressions", d, Decimal("50"), scope_key="meta:pg1"),
    ]
    deduped = _deduplicate_points(pts)
    assert len(deduped) == 2
    assert sum(p.metric_value for p in deduped) == Decimal("170")

    cur = {
        "impressions": 1000.0,
        "engagement": 50.0,
        "clicks": 100.0,
        "leads": 10.0,
        "conversions": 5.0,
        "spend": 200.0,
        "conversion_value": 0.0,
    }
    prv = {
        "impressions": 500.0,
        "engagement": 20.0,
        "clicks": 50.0,
        "leads": 5.0,
        "conversions": 2.0,
        "spend": 100.0,
        "conversion_value": 0.0,
    }
    statuses = {k: (MetricAvailabilityStatus.AVAILABLE, None, "USD") for k in cur}
    _compute_derived_ratios(
        computed_cur=cur,
        computed_prev=prv,
        card_statuses=statuses,
        can_view_ads=True,
        can_view_financial=True,
        mixed_currencies=False,
        primary_currency="USD",
    )
    assert cur["engagement_rate"] == 5.0
    assert cur["cpc"] == 2.0
    assert cur["cpl"] == 20.0
    # Strictly None when conversion_value == 0 (never fabricate ROAS)
    assert cur["roas"] is None
    assert statuses["roas"][0] == MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER


@pytest.mark.asyncio
async def test_gbp_performance_metrics_sandbox_deterministic() -> None:
    adapter = GoogleBusinessProfileAdapter()
    res = await adapter.fetch_performance_metrics(
        access_token="sandbox_mock_token",
        location_name="locations/mock-1",
        start_date="2026-06-01",
        end_date="2026-06-05",
    )
    assert res["data_source"] == "GBP_PERFORMANCE_API_V1_SANDBOX"
    assert len(res["daily_series"]) == 5
    assert len(res["search_keywords"]) == 3
