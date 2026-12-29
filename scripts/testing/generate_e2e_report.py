#!/usr/bin/env python3
"""
Generate a comprehensive, standalone SocionAI-branded HTML E2E evidence report.

Combines verifiable evidence from:
  1. Backend Pytest E2E Evidence JSON (`reports/e2e/evidence/backend_evidence.json`)
  2. Backend Pytest JUnit XML (`reports/e2e/evidence/backend-e2e-junit.xml`, optional unit JUnit)
  3. Frontend Playwright E2E JSON (`reports/playwright-results.json`)
  4. Captured Viewport Screenshots (`reports/e2e/evidence/screenshots/*.png`, embedded inline)

Usage:
  python scripts/testing/generate_e2e_report.py
Output:
  reports/e2e/e2e_report.html
"""

from __future__ import annotations

import base64
import html
import json
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
EVIDENCE_DIR = ROOT / "reports" / "e2e" / "evidence"
BACKEND_EVIDENCE = EVIDENCE_DIR / "backend_evidence.json"
BACKEND_E2E_JUNIT = EVIDENCE_DIR / "backend-e2e-junit.xml"
BACKEND_UNIT_JUNIT = EVIDENCE_DIR / "backend-unit-junit.xml"
PLAYWRIGHT_JSON = ROOT / "reports" / "playwright-results.json"
SCREENSHOTS_DIR = EVIDENCE_DIR / "screenshots"
OUT_DIR = ROOT / "reports" / "e2e"
OUT_FILE = OUT_DIR / "e2e_report.html"

BRAND_RED = "#E32200"
BRAND_BLACK = "#100D08"
BRAND_CREAM = "#FBEEDB"
BRAND_BURGUNDY = "#94122C"
BRAND_ORANGE = "#CA3F16"
BRAND_YELLOW = "#FF9408"
BRAND_PLUM = "#330033"
BRAND_WHITE = "#FFFFFF"


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def load_json(path: Path) -> dict[str, Any] | list[Any] | None:
    if not path.exists():
        print(f"[WARN] Evidence file not found: {path}", file=sys.stderr)
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 — diagnostic utility must remain resilient
        print(f"[WARN] Cannot parse {path}: {exc}", file=sys.stderr)
        return None


def load_junit_summary(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        tree = ET.parse(path)
        root = tree.getroot()
        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
        failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
        errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
        skipped = sum(int(s.attrib.get("skipped", 0)) for s in suites)
        duration = sum(float(s.attrib.get("time", 0.0)) for s in suites)
        cases: list[dict[str, Any]] = []
        for s in suites:
            for tc in s.findall("testcase"):
                fail_el = tc.find("failure")
                err_el = tc.find("error")
                skip_el = tc.find("skipped")
                if fail_el is not None:
                    st = "FAILED"
                    msg = fail_el.attrib.get("message", "") or (fail_el.text or "")
                elif err_el is not None:
                    st = "ERROR"
                    msg = err_el.attrib.get("message", "") or (err_el.text or "")
                elif skip_el is not None:
                    st = "SKIPPED"
                    msg = skip_el.attrib.get("message", "")
                else:
                    st = "PASSED"
                    msg = ""
                cases.append(
                    {
                        "name": tc.attrib.get("name", "—"),
                        "classname": tc.attrib.get("classname", ""),
                        "time": float(tc.attrib.get("time", 0.0)),
                        "status": st,
                        "message": msg[:300],
                    }
                )
        return {
            "tests": tests,
            "passed": max(tests - failures - errors - skipped, 0),
            "failed": failures + errors,
            "skipped": skipped,
            "duration": round(duration, 2),
            "cases": cases,
        }
    except Exception as exc:  # noqa: BLE001 — fallback cleanly on malformed XML
        print(f"[WARN] Cannot parse JUnit XML {path}: {exc}", file=sys.stderr)
        return None


def status_badge(status: str) -> str:
    colors = {
        "PASSED": "#166534",
        "OK": "#166534",
        "TRUE": "#166534",
        "FAILED": BRAND_RED,
        "FALSE": BRAND_RED,
        "ERROR": BRAND_BURGUNDY,
        "SKIPPED": BRAND_YELLOW,
        "INCOMPLETE": BRAND_ORANGE,
        "PENDING": BRAND_PLUM,
    }
    text_color = BRAND_BLACK if status.upper() == "SKIPPED" else BRAND_WHITE
    bg = colors.get(status.upper(), BRAND_BLACK)
    return (
        f'<span style="display:inline-block;background:{bg};color:{text_color};'
        f"padding:3px 10px;border-radius:4px;font-size:11px;font-weight:700;"
        f'letter-spacing:0.04em;">{esc(status.upper())}</span>'
    )


def render_backend_section(
    evidence: dict[str, Any] | None,
    e2e_junit: dict[str, Any] | None,
    unit_junit: dict[str, Any] | None,
) -> tuple[str, bool]:
    if not evidence and not e2e_junit:
        return (
            "<p style='opacity:0.7'>Backend E2E evidence not found — run "
            + "<code>.\\enterprise.ps1 -Action e2e</code> or "
            + "<code>uv run pytest apps/backend/tests/e2e -v</code>.</p>",
            False,
        )

    infra_checks = (evidence or {}).get("infra_checks", [])
    isolation_checks = (evidence or {}).get("isolation_checks", [])
    api_traces = (evidence or {}).get("api_traces", [])

    infra_passed = sum(
        1 for c in infra_checks if str(c.get("status", "")).upper() in ("PASSED", "OK")
    )
    iso_passed = sum(1 for c in isolation_checks if bool(c.get("passed")))
    api_ok = sum(1 for t in api_traces if 200 <= int(t.get("status_code", 0)) < 500)

    junit_failed = (e2e_junit["failed"] if e2e_junit else 0) + (
        unit_junit["failed"] if unit_junit else 0
    )
    section_ok = (
        junit_failed == 0
        and len(infra_checks) > 0
        and infra_passed == len(infra_checks)
        and iso_passed == len(isolation_checks)
    )

    parts: list[str] = []

    if unit_junit or e2e_junit:
        junit_badges = []
        if unit_junit:
            junit_badges.append(
                f"<div style='padding:10px 14px;background:{BRAND_CREAM};border-radius:6px;flex:1;min-width:220px'>"
                f"<div style='font-size:11px;font-weight:700;text-transform:uppercase;color:{BRAND_BURGUNDY}'>Backend Unit & Integration</div>"
                f"<div style='margin-top:4px;font-size:16px;font-weight:700'>{unit_junit['passed']} / {unit_junit['tests']} passed ({unit_junit['duration']}s)</div>"
                f"</div>"
            )
        if e2e_junit:
            junit_badges.append(
                f"<div style='padding:10px 14px;background:{BRAND_CREAM};border-radius:6px;flex:1;min-width:220px'>"
                f"<div style='font-size:11px;font-weight:700;text-transform:uppercase;color:{BRAND_BURGUNDY}'>Backend Real-Service E2E</div>"
                f"<div style='margin-top:4px;font-size:16px;font-weight:700'>{e2e_junit['passed']} / {e2e_junit['tests']} passed ({e2e_junit['duration']}s)</div>"
                f"</div>"
            )
        junit_badges.append(
            f"<div style='padding:10px 14px;background:{BRAND_CREAM};border-radius:6px;flex:1;min-width:220px'>"
            f"<div style='font-size:11px;font-weight:700;text-transform:uppercase;color:{BRAND_BURGUNDY}'>Verified HTTP API Traces</div>"
            f"<div style='margin-top:4px;font-size:16px;font-weight:700'>{api_ok} / {len(api_traces)} requests recorded</div>"
            f"</div>"
        )
        parts.append(
            f"<div style='display:flex;flex-wrap:wrap;gap:12px;margin-bottom:20px'>{''.join(junit_badges)}</div>"
        )

    # 1. Infrastructure & Worker Checks
    if infra_checks:
        infra_rows = "".join(
            f"""
            <tr>
              <td style='padding:8px 12px;border-bottom:1px solid #eee;font-weight:600'>{esc(c.get("name", "—"))}</td>
              <td style='padding:8px 12px;border-bottom:1px solid #eee'>{status_badge(str(c.get("status", "PENDING")))}</td>
              <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:12px;color:#444'>{esc(c.get("detail", ""))}</td>
              <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:11px;color:#777'>{esc(c.get("timestamp", ""))}</td>
            </tr>"""
            for c in infra_checks
        )
        parts.append(
            f"""
            <h3 style='font-size:13px;font-weight:700;margin:16px 0 8px;text-transform:uppercase;letter-spacing:0.04em'>
              1. Infrastructure, Silo S3, Celery Worker & PostgreSQL RLS Verification ({infra_passed}/{len(infra_checks)})
            </h3>
            <table style='width:100%;border-collapse:collapse;font-size:13px;margin-bottom:20px'>
              <thead>
                <tr style='background:{BRAND_CREAM};font-size:11px;text-transform:uppercase;letter-spacing:0.06em'>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Probe</th>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Status</th>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Detail</th>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Timestamp (UTC)</th>
                </tr>
              </thead>
              <tbody>{infra_rows}</tbody>
            </table>"""
        )

    # 2. Multi-Tenant Cross-Tenant Isolation Proofs
    if isolation_checks:
        iso_rows = "".join(
            f"""
            <tr>
              <td style='padding:8px 12px;border-bottom:1px solid #eee;font-weight:600'>{esc(c.get("scenario", "—"))}</td>
              <td style='padding:8px 12px;border-bottom:1px solid #eee;font-family:monospace'>{esc(c.get("expected_status"))}</td>
              <td style='padding:8px 12px;border-bottom:1px solid #eee;font-family:monospace;font-weight:700'>{esc(c.get("actual_status"))}</td>
              <td style='padding:8px 12px;border-bottom:1px solid #eee'>{status_badge("PASSED" if c.get("passed") else "FAILED")}</td>
            </tr>"""
            for c in isolation_checks
        )
        parts.append(
            f"""
            <h3 style='font-size:13px;font-weight:700;margin:16px 0 8px;text-transform:uppercase;letter-spacing:0.04em'>
              2. Cross-Tenant & Privilege Isolation Evidence ({iso_passed}/{len(isolation_checks)})
            </h3>
            <table style='width:100%;border-collapse:collapse;font-size:13px;margin-bottom:20px'>
              <thead>
                <tr style='background:{BRAND_CREAM};font-size:11px;text-transform:uppercase;letter-spacing:0.06em'>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Isolation Scenario</th>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Expected HTTP</th>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Actual HTTP</th>
                  <th style='padding:8px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Result</th>
                </tr>
              </thead>
              <tbody>{iso_rows}</tbody>
            </table>"""
        )

    # 3. Full HTTP API Trace Table
    if api_traces:
        trace_rows = "".join(
            f"""
            <tr>
              <td style='padding:6px 10px;border-bottom:1px solid #eee;font-weight:700;font-family:monospace;color:{BRAND_RED}'>{esc(t.get("method", "GET"))}</td>
              <td style='padding:6px 10px;border-bottom:1px solid #eee;font-family:monospace;font-size:12px'>{esc(t.get("path", ""))}</td>
              <td style='padding:6px 10px;border-bottom:1px solid #eee'>{status_badge("PASSED" if int(t.get("status_code", 0)) < 500 else "FAILED")} <span style='font-family:monospace;margin-left:4px'>{esc(t.get("status_code"))}</span></td>
              <td style='padding:6px 10px;border-bottom:1px solid #eee;font-size:12px'>{esc(t.get("summary", ""))}</td>
              <td style='padding:6px 10px;border-bottom:1px solid #eee;font-size:12px;color:#666;text-align:right'>{esc(t.get("elapsed_ms", 0))} ms</td>
            </tr>"""
            for t in api_traces
        )
        parts.append(
            f"""
            <details open>
              <summary style='cursor:pointer;font-size:13px;font-weight:700;margin:12px 0 8px;text-transform:uppercase;letter-spacing:0.04em'>
                3. Live Backend HTTP Trace Ledger ({len(api_traces)} requests)
              </summary>
              <table style='width:100%;border-collapse:collapse;font-size:13px'>
                <thead>
                  <tr style='background:{BRAND_CREAM};font-size:11px;text-transform:uppercase;letter-spacing:0.06em'>
                    <th style='padding:8px 10px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Method</th>
                    <th style='padding:8px 10px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Endpoint</th>
                    <th style='padding:8px 10px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>HTTP Status</th>
                    <th style='padding:8px 10px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Step Summary</th>
                    <th style='padding:8px 10px;text-align:right;border-bottom:2px solid {BRAND_BLACK}'>Latency</th>
                  </tr>
                </thead>
                <tbody>{trace_rows}</tbody>
              </table>
            </details>"""
        )

    return "\n".join(parts), section_ok


def render_playwright_section(pw: dict[str, Any] | None) -> tuple[str, bool]:
    if not pw:
        return (
            "<p style='opacity:0.7'>Playwright results file not found — run "
            + "<code>pnpm test:e2e</code> first.</p>",
            False,
        )

    suites = pw.get("suites", [])
    all_specs: list[dict[str, Any]] = []

    def collect(suite: dict[str, Any]) -> None:
        for spec in suite.get("specs", []):
            all_specs.append(spec)  # noqa: PERF402 — recursive walk across nested suites
        for sub in suite.get("suites", []):
            collect(sub)

    for suite in suites:
        collect(suite)

    passed = sum(1 for s in all_specs if s.get("ok"))
    failed = len(all_specs) - passed
    section_ok = len(all_specs) > 0 and failed == 0

    rows = ""
    for spec in all_specs:
        st = "PASSED" if spec.get("ok") else "FAILED"
        title = spec.get("title", "—")
        file_name = spec.get("file", "")
        duration_ms = 0
        error_note = ""
        for t in spec.get("tests", []):
            for res in t.get("results", []):
                duration_ms += int(res.get("duration", 0))
                if res.get("error") and not error_note:
                    error_note = str(res["error"].get("message", ""))[:220]
        rows += f"""
        <tr>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-weight:600'>{esc(title)}{f"<div style='font-size:11px;color:{BRAND_RED};margin-top:4px'>{esc(error_note)}</div>" if error_note else ""}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee'>{status_badge(st)}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:12px;color:#666;font-family:monospace'>{esc(file_name)}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:12px;color:#666;text-align:right'>{duration_ms} ms</td>
        </tr>"""

    body = f"""
    <div style='margin-bottom:14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap'>
      {status_badge("PASSED")} <strong>{passed}</strong> passed
      {status_badge("FAILED")} <strong>{failed}</strong> failed
      <span style='font-size:12px;color:#666'>Total specs: {len(all_specs)} &middot; Interactive Trace Report: <code>reports/playwright-html/index.html</code></span>
    </div>
    <table style='width:100%;border-collapse:collapse;font-size:13px'>
      <thead>
        <tr style='background:{BRAND_CREAM};font-size:11px;text-transform:uppercase;letter-spacing:0.06em'>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Playwright Spec</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Status</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Spec File</th>
          <th style='padding:10px 12px;text-align:right;border-bottom:2px solid {BRAND_BLACK}'>Duration</th>
        </tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>"""
    return body, section_ok


def render_screenshots_section() -> tuple[str, int]:
    if not SCREENSHOTS_DIR.exists():
        return "<p style='opacity:0.7'>No screenshots captured yet.</p>", 0
    pngs = sorted(SCREENSHOTS_DIR.glob("*.png"))
    if not pngs:
        return (
            "<p style='opacity:0.7'>No PNG screenshot evidence found in reports/e2e/evidence/screenshots/.</p>",
            0,
        )

    cards: list[str] = []
    for img_path in pngs:
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        label = img_path.stem.replace("-", " ").title()
        cards.append(
            f"""
            <div style='border:1px solid #E5DDD2;border-radius:8px;overflow:hidden;background:{BRAND_WHITE}'>
              <div style='background:{BRAND_CREAM};padding:8px 12px;font-size:12px;font-weight:700;border-bottom:1px solid #E5DDD2;display:flex;justify-content:space-between'>
                <span>{esc(label)}</span>
                <span style='font-family:monospace;font-size:11px;color:#666'>{esc(img_path.name)}</span>
              </div>
              <a href='evidence/screenshots/{esc(img_path.name)}' target='_blank' rel='noopener'>
                <img src='data:image/png;base64,{b64}' alt='{esc(label)}' style='display:block;width:100%;height:auto;border-bottom:1px solid #eee'/>
              </a>
            </div>"""
        )

    grid = f"<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px'>{''.join(cards)}</div>"
    return grid, len(pngs)


def generate_html(
    backend_ev: dict[str, Any] | None,
    e2e_junit: dict[str, Any] | None,
    unit_junit: dict[str, Any] | None,
    pw: dict[str, Any] | None,
) -> str:
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    backend_html, backend_ok = render_backend_section(backend_ev, e2e_junit, unit_junit)
    playwright_html, pw_ok = render_playwright_section(pw)
    screenshots_html, screenshot_count = render_screenshots_section()

    overall_status = (
        "PASSED"
        if (backend_ok and pw_ok)
        else "FAILED"
        if (backend_ev or pw)
        else "INCOMPLETE"
    )
    overall_badge = status_badge(overall_status)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>SocionAI Platform — E2E Automation & Evidence Report</title>
  <style>
    *{{ box-sizing:border-box; margin:0; padding:0 }}
    body{{ font-family:'Calibri','Carlito','Segoe UI',system-ui,sans-serif; background:{BRAND_CREAM}; color:{BRAND_BLACK}; min-height:100vh; font-size:16px }}
    h1,h2,h3{{ font-family:'Meiryo','Meiryo UI','Segoe UI',system-ui,sans-serif }}
    .header{{ background:{BRAND_BLACK}; color:{BRAND_WHITE}; padding:28px 40px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:16px }}
    .header h1{{ font-size:22px; font-weight:700; letter-spacing:-0.3px }}
    .header .sub{{ font-size:13px; opacity:0.75; margin-top:4px }}
    .pulse-mark{{ display:inline-block; position:relative; width:22px; height:18px; margin-right:10px; vertical-align:middle }}
    .pulse-a{{ position:absolute; left:0; top:4px; width:14px; height:14px; border-radius:4px; background:{BRAND_RED} }}
    .pulse-b{{ position:absolute; left:10px; top:0; width:10px; height:10px; border-radius:3px; background:{BRAND_WHITE} }}
    .meta{{ background:{BRAND_WHITE}; border-bottom:3px solid {BRAND_RED}; padding:12px 40px; font-size:13px; color:#333; display:flex; flex-wrap:wrap; gap:28px }}
    .container{{ max-width:1280px; margin:0 auto; padding:32px 40px }}
    .section{{ background:{BRAND_WHITE}; border:1px solid #E5DDD2; border-radius:10px; margin-bottom:28px; overflow:hidden }}
    .section-header{{ background:{BRAND_BLACK}; color:{BRAND_WHITE}; padding:16px 24px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px }}
    .section-header h2{{ font-size:14px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em }}
    .section-body{{ padding:24px }}
    tr:hover td{{ background:#fafafa }}
    code{{ background:#f4efe8; padding:2px 6px; border-radius:4px; font-size:12px; color:{BRAND_BLACK} }}
    pre{{ background:{BRAND_BLACK}; color:{BRAND_WHITE}; padding:16px; border-radius:8px; font-size:12px; overflow-x:auto; line-height:1.55 }}
    .footer{{ text-align:center; padding:24px; font-size:12px; color:#555 }}
  </style>
</head>
<body>
  <div class="header">
    <div>
      <span class="pulse-mark"><span class="pulse-a"></span><span class="pulse-b"></span></span>
      <span style="font-size:14px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase">SocionAI</span>
      <h1 style="margin-top:8px">Enterprise Platform — Full-Stack E2E Evidence Report</h1>
      <div class="sub">Ensuring Your Success, Always.</div>
    </div>
    <div style="text-align:right">
      <div style="font-size:11px;opacity:0.75;text-transform:uppercase;letter-spacing:0.08em">Overall Verification</div>
      <div style="margin-top:6px">{overall_badge}</div>
    </div>
  </div>

  <div class="meta">
    <span><strong>Generated:</strong> {esc(now)}</span>
    <span><strong>Backend:</strong> Python 3.12 + FastAPI + Celery + PostgreSQL 16 (RLS)</span>
    <span><strong>Frontend:</strong> Next.js 15 + React 19 + Playwright Chromium</span>
    <span><strong>Screenshots Captured:</strong> {screenshot_count}</span>
  </div>

  <div class="container">
    <div class="section">
      <div class="section-header">
        <h2>Backend API — Pytest E2E & Isolation Evidence</h2>
        <span style="font-size:12px;opacity:0.8">Infra &middot; Celery &middot; Silo S3 &middot; RLS &middot; Full API Lifecycle</span>
      </div>
      <div class="section-body">{backend_html}</div>
    </div>

    <div class="section">
      <div class="section-header">
        <h2>Frontend — Playwright Browser E2E Suite</h2>
        <span style="font-size:12px;opacity:0.8">Admin Portal (:3000) &middot; Customer & Agency Portal (:3001)</span>
      </div>
      <div class="section-body">{playwright_html}</div>
    </div>

    <div class="section">
      <div class="section-header">
        <h2>Visual Browser Evidence Gallery ({screenshot_count} Captures)</h2>
        <span style="font-size:12px;opacity:0.8">Full-page rendered captures embedded for audit</span>
      </div>
      <div class="section-body">{screenshots_html}</div>
    </div>

    <div class="section">
      <div class="section-header"><h2>How to Run Automation & Generate Reports</h2></div>
      <div class="section-body">
        <p style="margin-bottom:14px;font-size:14px">
          Run the entire stack, migrations, backend E2E, Playwright browser E2E, and this HTML evidence report with a single command from the repository root:
        </p>
        <pre>.\\enterprise.ps1 -Action e2e -OpenBrowser</pre>
        <p style="margin:14px 0 8px;font-size:14px;font-weight:700">Manual Execution Commands:</p>
        <pre># 1. Start backing infrastructure &amp; apply migrations
docker compose up -d db redis minio
.\\enterprise.ps1 -Action migrate

# 2. Run code quality &amp; unit/integration suites
.\\enterprise.ps1 -Action test

# 3. Run Backend Real-Service E2E + Playwright Browser E2E + Combined HTML Report
$env:PYTHONPATH="apps/backend"
.\\.venv\\Scripts\\python.exe scripts/testing/ensure_e2e_admin.py
.\\.venv\\Scripts\\pytest.exe apps/backend/tests/e2e -v --junitxml=reports/e2e/evidence/backend-e2e-junit.xml
pnpm test:e2e
pnpm test:e2e:report</pre>
        <p style="margin:14px 0 6px;font-size:13px">
          Full runbook documented in <code>docs/testing/E2E_TESTING_GUIDE.md</code>. Interactive Playwright trace viewer: <code>pnpm exec playwright show-report reports/playwright-html</code>.
        </p>
      </div>
    </div>
  </div>

  <div class="footer">SocionAI Enterprise AI Marketing Automation Platform &middot; Automated E2E Verification Report &middot; {esc(now)}</div>
</body>
</html>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    backend_ev = load_json(BACKEND_EVIDENCE)
    e2e_junit = load_junit_summary(BACKEND_E2E_JUNIT)
    unit_junit = load_junit_summary(BACKEND_UNIT_JUNIT)
    pw = load_json(PLAYWRIGHT_JSON)

    html_doc = generate_html(
        backend_ev if isinstance(backend_ev, dict) else None,
        e2e_junit,
        unit_junit,
        pw if isinstance(pw, dict) else None,
    )
    OUT_FILE.write_text(html_doc, encoding="utf-8")
    print(f"E2E HTML report written to: {OUT_FILE}")


if __name__ == "__main__":
    main()
