#!/usr/bin/env python3
"""
Generate a combined HTML evidence report for all E2E test suites:
  - Backend pytest E2E (infra, auth/tenancy/billing/business)
  - Frontend Playwright E2E (admin portal, customer portal)

Usage:
  python scripts/testing/generate_e2e_report.py

Output:
  reports/e2e/e2e_report.html

Evidence sources:
  reports/e2e/evidence/backend_evidence.json  (produced by pytest backend E2E)
  reports/playwright-results.json             (produced by pnpm test:e2e)
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_EVIDENCE = ROOT / "reports" / "e2e" / "evidence" / "backend_evidence.json"
PLAYWRIGHT_JSON = ROOT / "reports" / "playwright-results.json"
OUT_DIR = ROOT / "reports" / "e2e"
OUT_FILE = OUT_DIR / "e2e_report.html"

BRAND_RED = "#E32200"
BRAND_BLACK = "#100D08"
BRAND_CREAM = "#FBEEDB"
BRAND_BURGUNDY = "#94122C"
BRAND_WHITE = "#FFFFFF"


def load_json(path: Path) -> dict | list | None:
    if not path.exists():
        print(f"[WARN] Evidence file not found: {path}", file=sys.stderr)
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 — intentional broad catch for reporting utility
        print(f"[WARN] Cannot parse {path}: {exc}", file=sys.stderr)
        return None


def status_badge(status: str) -> str:
    colors = {
        "PASSED": "#155724",
        "FAILED": BRAND_RED,
        "SKIPPED": "#856404",
        "ERROR": BRAND_BURGUNDY,
        "OK": "#155724",
        "PENDING": "#6c757d",
    }
    bg = colors.get(status.upper(), "#6c757d")
    return (
        f'<span style="background:{bg};color:#fff;padding:2px 8px;'
        f'border-radius:4px;font-size:11px;font-weight:bold;">{status.upper()}</span>'
    )


def render_backend_section(evidence: dict | None) -> str:
    if not evidence:
        return "<p style='opacity:0.6'>Backend evidence file not found — run pytest E2E first.</p>"

    rows = ""
    checks = evidence.get("checks", [])
    if not checks:
        checks = []
        for val in evidence.values():
            if isinstance(val, list):
                for item in val:
                    checks.append(item)

    passed = sum(1 for c in checks if str(c.get("status", c.get("result", ""))).upper() in ("OK", "PASSED", "PASS", "TRUE", True))
    failed = len(checks) - passed

    for c in checks:
        st = str(c.get("status", c.get("result", "UNKNOWN"))).upper()
        label = c.get("label", c.get("name", c.get("step", "—")))
        detail = c.get("detail", c.get("message", c.get("body", "")))
        if isinstance(detail, dict):
            detail = json.dumps(detail, indent=2)
        rows += f"""
        <tr>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-weight:500'>{label}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee'>{status_badge(st)}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:12px;color:#555;max-width:400px;word-break:break-all'>{str(detail)[:300]}</td>
        </tr>"""

    return f"""
    <div style='margin-bottom:8px'>
      {status_badge("PASSED")} {passed} passed &nbsp;
      {status_badge("FAILED")} {failed} failed &nbsp;
      <span style='font-size:12px;color:#666'>Total checks: {len(checks)}</span>
    </div>
    <table style='width:100%;border-collapse:collapse;font-size:13px'>
      <thead>
        <tr style='background:{BRAND_CREAM};font-size:11px;text-transform:uppercase;letter-spacing:0.06em'>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Check / Step</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Status</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Detail</th>
        </tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>"""


def render_playwright_section(pw: dict | None) -> str:
    if not pw:
        return "<p style='opacity:0.6'>Playwright results file not found — run pnpm test:e2e first.</p>"

    suites = pw.get("suites", [])
    all_specs: list[dict] = []

    def collect(suite: dict) -> None:
        for spec in suite.get("specs", []):
            all_specs.append(spec)  # noqa: PERF402 — recursive accumulation, list() not applicable
        for sub in suite.get("suites", []):
            collect(sub)

    for suite in suites:
        collect(suite)

    passed = sum(1 for s in all_specs if s.get("ok"))
    failed = len(all_specs) - passed

    rows = ""
    for spec in all_specs:
        st = "PASSED" if spec.get("ok") else "FAILED"
        title = spec.get("title", "—")
        file = spec.get("file", "")
        duration_ms = sum(r.get("duration", 0) for r in spec.get("tests", []))
        rows += f"""
        <tr>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-weight:500'>{title}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee'>{status_badge(st)}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:12px;color:#888'>{file}</td>
          <td style='padding:8px 12px;border-bottom:1px solid #eee;font-size:12px;color:#888'>{duration_ms}ms</td>
        </tr>"""

    return f"""
    <div style='margin-bottom:8px'>
      {status_badge("PASSED")} {passed} passed &nbsp;
      {status_badge("FAILED")} {failed} failed &nbsp;
      <span style='font-size:12px;color:#666'>Total specs: {len(all_specs)}</span>
    </div>
    <table style='width:100%;border-collapse:collapse;font-size:13px'>
      <thead>
        <tr style='background:{BRAND_CREAM};font-size:11px;text-transform:uppercase;letter-spacing:0.06em'>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Test</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Status</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>File</th>
          <th style='padding:10px 12px;text-align:left;border-bottom:2px solid {BRAND_BLACK}'>Duration</th>
        </tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>"""


def generate_html(backend_ev: dict | None, pw: dict | None) -> str:
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    backend_html = render_backend_section(backend_ev)
    playwright_html = render_playwright_section(pw)

    overall_ok = (backend_ev is not None) and (pw is not None)
    overall_badge = status_badge("PASSED" if overall_ok else "INCOMPLETE")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>DAMCO Platform — E2E Automation Report</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
    *{{ box-sizing:border-box; margin:0; padding:0 }}
    body{{ font-family:'Inter',system-ui,sans-serif; background:{BRAND_CREAM}; color:{BRAND_BLACK}; min-height:100vh }}
    .header{{ background:{BRAND_BLACK}; color:{BRAND_WHITE}; padding:28px 40px; display:flex; align-items:center; justify-content:space-between }}
    .header h1{{ font-size:22px; font-weight:700; letter-spacing:-0.3px }}
    .header .sub{{ font-size:12px; opacity:0.65; margin-top:4px }}
    .pulse-dot{{ display:inline-block; width:14px; height:14px; border-radius:3px; background:{BRAND_RED}; margin-right:12px; vertical-align:middle }}
    .meta{{ background:{BRAND_WHITE}; border-bottom:2px solid {BRAND_RED}; padding:12px 40px; font-size:12px; color:#555; display:flex; gap:32px }}
    .container{{ max-width:1200px; margin:0 auto; padding:32px 40px }}
    .section{{ background:{BRAND_WHITE}; border:1px solid #E5DDD2; border-radius:10px; margin-bottom:28px; overflow:hidden }}
    .section-header{{ background:{BRAND_BLACK}; color:{BRAND_WHITE}; padding:16px 24px; display:flex; align-items:center; justify-content:space-between }}
    .section-header h2{{ font-size:14px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em }}
    .section-body{{ padding:24px }}
    table{{ font-family:'Inter',sans-serif }}
    tr:hover td{{ background:#fafafa }}
    .footer{{ text-align:center; padding:24px; font-size:11px; opacity:0.5 }}
  </style>
</head>
<body>
  <div class="header">
    <div>
      <span class="pulse-dot"></span>
      <span style="font-size:14px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase">DAMCO</span>
      <h1 style="margin-top:8px">Enterprise Platform — E2E Automation Report</h1>
      <div class="sub">Ensuring Your Success, Always.</div>
    </div>
    <div style="text-align:right">
      <div style="font-size:11px;opacity:0.65">Overall Status</div>
      <div style="margin-top:4px">{overall_badge}</div>
    </div>
  </div>

  <div class="meta">
    <span><strong>Generated:</strong> {now}</span>
    <span><strong>Backend:</strong> Python FastAPI + pytest</span>
    <span><strong>Frontend:</strong> Next.js 15 + Playwright</span>
    <span><strong>Architecture:</strong> Option C Modular Monolith</span>
  </div>

  <div class="container">

    <div class="section">
      <div class="section-header">
        <h2>Backend API — pytest E2E Suite</h2>
        <span style="font-size:11px;opacity:0.75">Infra Health · Auth/Tenancy · Billing · Business · Cross-Tenant Isolation</span>
      </div>
      <div class="section-body">{backend_html}</div>
    </div>

    <div class="section">
      <div class="section-header">
        <h2>Frontend — Playwright E2E Suite</h2>
        <span style="font-size:11px;opacity:0.75">Admin Portal (port 3000) · Customer Portal (port 3001)</span>
      </div>
      <div class="section-body">{playwright_html}</div>
    </div>

    <div class="section">
      <div class="section-header"><h2>How to Run E2E Automation Tests</h2></div>
      <div class="section-body">
        <h3 style="font-size:13px;font-weight:700;margin-bottom:12px">Prerequisites</h3>
        <ol style="font-size:13px;line-height:2;padding-left:20px;color:#333">
          <li>Start Docker infrastructure (PostgreSQL, Redis, MinIO):
            <code style="background:#f4f4f4;padding:2px 6px;border-radius:4px;font-size:12px">
              docker compose -f infrastructure/docker/docker-compose.yml up -d
            </code>
          </li>
          <li>Apply database migrations:
            <code style="background:#f4f4f4;padding:2px 6px;border-radius:4px;font-size:12px">
              uv run alembic upgrade head
            </code>
          </li>
          <li>Start FastAPI backend:
            <code style="background:#f4f4f4;padding:2px 6px;border-radius:4px;font-size:12px">
              uv run uvicorn apps.backend.app.main:app --reload --port 8000
            </code>
          </li>
        </ol>

        <h3 style="font-size:13px;font-weight:700;margin:20px 0 12px">Backend pytest E2E</h3>
        <pre style="background:#1a1a2e;color:#e0e0e0;padding:16px;border-radius:8px;font-size:12px;overflow-x:auto">
# Run backend E2E suite (generates evidence JSON)
uv run pytest apps/backend/tests/e2e/ -v --tb=short

# Generate HTML report from evidence
python scripts/testing/generate_e2e_report.py
        </pre>

        <h3 style="font-size:13px;font-weight:700;margin:20px 0 12px">Frontend Playwright E2E</h3>
        <pre style="background:#1a1a2e;color:#e0e0e0;padding:16px;border-radius:8px;font-size:12px;overflow-x:auto">
# Install Playwright browsers (once)
pnpm exec playwright install --with-deps chromium

# Start portals (in separate terminals)
pnpm --filter web-admin dev      # http://localhost:3000
pnpm --filter web-customer dev   # http://localhost:3001

# Run Playwright specs
pnpm test:e2e

# View HTML report
pnpm exec playwright show-report reports/playwright-html

# Combined E2E report (backend + frontend)
pnpm test:e2e:report
        </pre>

        <h3 style="font-size:13px;font-weight:700;margin:20px 0 12px">Report Outputs</h3>
        <table style="font-size:12px;border-collapse:collapse;width:100%">
          <tr><td style="padding:6px 12px;border:1px solid #eee;font-weight:600">reports/e2e/e2e_report.html</td><td style="padding:6px 12px;border:1px solid #eee">This combined HTML report</td></tr>
          <tr><td style="padding:6px 12px;border:1px solid #eee;font-weight:600">reports/playwright-html/index.html</td><td style="padding:6px 12px;border:1px solid #eee">Playwright HTML report with traces &amp; screenshots</td></tr>
          <tr><td style="padding:6px 12px;border:1px solid #eee;font-weight:600">reports/playwright-results.json</td><td style="padding:6px 12px;border:1px solid #eee">Playwright JSON results (CI-parseable)</td></tr>
          <tr><td style="padding:6px 12px;border:1px solid #eee;font-weight:600">reports/e2e/evidence/backend_evidence.json</td><td style="padding:6px 12px;border:1px solid #eee">Backend E2E evidence with API traces</td></tr>
        </table>
      </div>
    </div>

  </div>
  <div class="footer">DAMCO Enterprise Platform · Automated E2E Report · {now}</div>
</body>
</html>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    backend_ev = load_json(BACKEND_EVIDENCE)
    pw = load_json(PLAYWRIGHT_JSON)

    html = generate_html(backend_ev, pw)
    OUT_FILE.write_text(html, encoding="utf-8")
    print(f"✅  E2E HTML report written to: {OUT_FILE}")


if __name__ == "__main__":
    main()
