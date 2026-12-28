"""Export Playwright E2E results and test.step() manual instructions to Markdown."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SPEC_DIR = ROOT / "tests" / "e2e" / "playwright"
DEFAULT_OUTPUT = ROOT / "docs" / "testing" / "E2E_MANUAL_TEST_CASES_AND_REPORT.md"


def _find_latest_playwright_json() -> Path | None:
    candidates = sorted(
        (ROOT / "reports" / "test-reports").glob(
            "backend-services-*/portal-workflows/playwright-results.json"
        ),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if candidates:
        return candidates[0]
    fallback = ROOT / "reports" / "playwright-results.json"
    return fallback if fallback.is_file() else None


def _collect_steps_from_json(result: dict[str, Any]) -> list[str]:
    steps: list[str] = []
    for step in result.get("steps", []):
        title = str(step.get("title", "")).strip()
        if not title or title.startswith(("Before Hooks", "After Hooks", "fixture:")):
            continue
        steps.append(title)
    return steps


def _parse_static_steps(spec_path: Path) -> list[str]:
    text = spec_path.read_text(encoding="utf-8", errors="replace")
    return [
        m.group(1) for m in re.finditer(r'test\.step\(\s*["\']([^"\']+)["\']', text)
    ]


def _walk_suites(suite: dict[str, Any], prefix: str = "") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    title = str(suite.get("title", "")).strip()
    next_prefix = f"{prefix}{title} > " if title else prefix
    for spec in suite.get("specs", []):
        file_name = str(spec.get("file", ""))
        spec_title = str(spec.get("title", ""))
        for test_case in spec.get("tests", []):
            results = test_case.get("results", [])
            last = results[-1] if results else {}
            status = str(last.get("status", "unknown")).upper()
            duration_ms = float(last.get("duration", 0.0))
            steps = _collect_steps_from_json(last)
            rows.append(
                {
                    "file": file_name,
                    "title": f"{next_prefix}{spec_title}".strip(" >"),
                    "status": status,
                    "duration_s": round(duration_ms / 1000.0, 2),
                    "steps": steps,
                }
            )
    for child in suite.get("suites", []):
        rows.extend(_walk_suites(child, next_prefix))
    return rows


def generate_report(json_path: Path | None, output_path: Path) -> None:
    lines: list[str] = [
        "# SocionAI — Full E2E Test Report & Manual Test Case Guide",
        "",
        "Generated directly from Playwright E2E execution results and `test.step(...)` definitions.",
        "",
    ]

    if json_path and json_path.is_file():
        data = json.loads(json_path.read_text(encoding="utf-8"))
        stats = data.get("stats", {})
        expected = int(stats.get("expected", 0))
        unexpected = int(stats.get("unexpected", 0))
        skipped = int(stats.get("skipped", 0))
        flaky = int(stats.get("flaky", 0))
        duration_s = round(float(stats.get("duration", 0.0)) / 1000.0, 2)
        lines.extend(
            [
                "## 1. Latest Execution Summary",
                "",
                f"- **Source Report:** `{json_path.relative_to(ROOT).as_posix()}`",
                f"- **Start Time:** `{stats.get('startTime', 'N/A')}`",
                f"- **Duration:** `{duration_s}s`",
                f"- **Passed:** `{expected}` | **Failed:** `{unexpected}` | **Skipped:** `{skipped}` | **Flaky:** `{flaky}`",
                "",
                "---",
                "",
                "## 2. Executed E2E Test Cases & Manual Steps",
                "",
            ]
        )

        rows: list[dict[str, Any]] = []
        for top in data.get("suites", []):
            rows.extend(_walk_suites(top))

        for idx, row in enumerate(rows, start=1):
            lines.append(f"### TC-{idx:03d}: {row['title']}")
            lines.append(
                f"- **Spec File:** `{row['file']}` | **Status:** `{row['status']}` | **Duration:** `{row['duration_s']}s`"
            )
            steps = row["steps"]
            if not steps and row["file"]:
                candidate = SPEC_DIR / Path(row["file"]).name
                if candidate.is_file():
                    steps = _parse_static_steps(candidate)
            if steps:
                lines.append("- **Manual / Automated Test Steps:**")
                for s_idx, step_text in enumerate(steps, start=1):
                    lines.append(f"  {s_idx}. {step_text}")
            else:
                lines.append(
                    "- **Manual / Automated Test Steps:** Execute spec assertions in Playwright runner."
                )
            lines.append("")
    else:
        lines.append("> [!WARNING]")
        lines.append(
            "> No `playwright-results.json` found. Run `.\\enterprise.ps1 -Action e2e` first."
        )
        lines.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export Playwright E2E report with manual test steps."
    )
    parser.add_argument(
        "--json", type=Path, default=None, help="Path to playwright-results.json"
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Output Markdown path"
    )
    args = parser.parse_args()
    json_path = args.json or _find_latest_playwright_json()
    generate_report(json_path, args.output)
    print(f"Exported manual E2E report to {args.output}")


if __name__ == "__main__":
    main()
