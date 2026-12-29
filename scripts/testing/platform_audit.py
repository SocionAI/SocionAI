"""Produce source-backed platform audit reports without executing application actions.

Only explicitly supplied, provenance-matched result manifests count as execution
evidence. Existing report folders are never searched for test results.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import html
import json
import math
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXCLUDED = {
    ".git",
    ".venv",
    "node_modules",
    ".next",
    "dist",
    "build",
    "reports",
    "logs",
}
ENVIRONMENTS = ("DEV", "QA", "PROD")
STATUSES = {
    "PASSED",
    "FAILED",
    "ERROR",
    "SKIPPED",
    "BLOCKED",
    "NOT TESTED",
    "NOT DEPLOYED",
}
REPORTS = {
    "repository-audit": "Repository Audit",
    "prompt-verification": "Prompt 1–32 Implementation Verification",
    "enterprise-script-validation": "Enterprise Script Validation",
    "component-ui-ux": "Component and UI/UX Verification",
    "environment-comparison": "Environment Comparison",
    "documentation-synchronization": "Documentation Synchronization",
    "marketing-automation": "Marketing Automation Verification",
}

# These mappings locate evidence; they do not assert that a workflow is correct.
PROMPTS = {
    11: (
        "Infrastructure",
        "infrastructure",
        "infrastructure/",
        "scripts/validate_infrastructure.ps1",
    ),
    12: (
        "Backend foundation",
        "core",
        "apps/backend/app/core/",
        "apps/backend/tests/test_main.py",
    ),
    13: (
        "Authentication and RBAC",
        "identity",
        "apps/backend/app/modules/identity/",
        "apps/backend/tests/test_identity_auth.py",
    ),
    14: (
        "Tenancy and organizations",
        "tenancy",
        "apps/backend/app/modules/tenancy/",
        "apps/backend/tests/test_tenant_isolation.py",
    ),
    15: (
        "Subscription and billing",
        "billing",
        "apps/backend/app/modules/billing/",
        "apps/backend/tests/test_billing_plans.py",
    ),
    16: (
        "Business profiles and branches",
        "business",
        "apps/backend/app/modules/business/",
        "apps/backend/tests/test_business_lifecycle.py",
    ),
    17: (
        "Integration framework",
        "integrations",
        "apps/backend/app/modules/integrations/",
        "apps/backend/tests/test_integration_oauth_and_connections.py",
    ),
    18: (
        "Google Business Profile",
        "gbp",
        "apps/backend/app/modules/integrations/gbp/",
        "apps/backend/tests/test_gbp_adapter_and_client.py",
    ),
    19: (
        "Facebook and Instagram",
        "meta",
        "apps/backend/app/modules/integrations/meta/",
        "apps/backend/tests/test_meta_adapter_and_client.py",
    ),
    20: (
        "LinkedIn",
        "linkedin",
        "apps/backend/app/modules/integrations/linkedin/",
        "apps/backend/tests/test_linkedin_adapter_and_client.py",
    ),
    21: (
        "X",
        "x",
        "apps/backend/app/modules/integrations/x/",
        "apps/backend/tests/test_x_adapter_and_client.py",
    ),
    22: (
        "YouTube",
        "youtube",
        "apps/backend/app/modules/integrations/youtube/",
        "apps/backend/tests/test_youtube_adapter_and_client.py",
    ),
    23: (
        "Pinterest",
        "pinterest",
        "apps/backend/app/modules/integrations/pinterest/",
        "apps/backend/tests/integrations/",
    ),
    24: (
        "WhatsApp Business",
        "whatsapp",
        "apps/backend/app/modules/integrations/whatsapp/",
        "apps/backend/tests/integrations/",
    ),
    25: (
        "Google Ads",
        "google_ads",
        "apps/backend/app/modules/integrations/google_ads/",
        "apps/backend/tests/integrations/",
    ),
    26: (
        "Google Analytics 4",
        "google_analytics",
        "apps/backend/app/modules/integrations/google_analytics/",
        "apps/backend/tests/integrations/",
    ),
    27: (
        "AI Creative Studio",
        "ai_engine",
        "apps/backend/app/modules/ai_engine/",
        "apps/backend/tests/ai_engine/",
    ),
    28: (
        "Calendar and scheduler",
        "publishing",
        "apps/backend/app/modules/publishing/",
        "apps/backend/tests/publishing/",
    ),
    29: (
        "Approval and collaboration",
        "approvals",
        "apps/backend/app/modules/approvals/",
        "apps/backend/tests/approvals/",
    ),
    30: (
        "Unified inbox",
        "inbox",
        "apps/backend/app/modules/inbox/",
        "apps/backend/tests/test_inbox_unified.py",
    ),
    31: (
        "Environments and release governance",
        "platform_ops",
        "apps/backend/app/modules/platform_ops/",
        "apps/backend/tests/test_platform_ops.py",
    ),
    32: (
        "Campaigns and reusable standards",
        "campaigns",
        "apps/backend/app/modules/campaigns/",
        "apps/backend/tests/campaigns/",
    ),
}


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def git_output(root: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *arguments],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return result.stdout.strip()


def source_inventory(root: Path) -> list[str]:
    """List source once, respecting Git ignores and excluding generated artifacts."""
    names = git_output(
        root, "ls-files", "--cached", "--others", "--exclude-standard", "-z"
    )
    return sorted(
        {
            name.replace("\\", "/")
            for name in names.split("\0")
            if name
            and not EXCLUDED.intersection(Path(name).parts)
            and (not Path(name).name.startswith(".env") or name.endswith(".example"))
            and (root / name).is_file()
        }
    )


def provenance(root: Path, files: list[str], environment: str) -> dict[str, Any]:
    digest = hashlib.sha256()
    for name in files:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256((root / name).read_bytes()).digest())
    return {
        "environment": environment,
        "git_commit": git_output(root, "rev-parse", "HEAD"),
        "workspace_fingerprint": digest.hexdigest(),
        "dirty": bool(git_output(root, "status", "--porcelain")),
        "run_id": uuid.uuid4().hex,
        "started_at": utc_now(),
        "build_id": None,
        "release_id": None,
        "migration_version": None,
        "configuration_fingerprint": None,
    }


def _timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Result timestamps must include a timezone.")
    return parsed


def redact_details(value: Any) -> str:
    """Remove common credential forms before writing diagnostics to any report."""
    text = str(value)
    text = re.sub(
        r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{16,}\b",
        "[REDACTED JWT]",
        text,
    )
    text = re.sub(
        r"(?i)([?&](?:code|state|access_token|refresh_token|client_secret)=)[^&\s]*",
        r"\1[REDACTED]",
        text,
    )
    text = re.sub(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", text)
    text = re.sub(
        r"(?i)((?:password|api[_-]?key|access[_-]?token|refresh[_-]?token|secret)[\"']?\s*[:=]\s*)[\"']?[^\s,;\"']+",
        r"\1[REDACTED]",
        text,
    )
    return re.sub(r"(://)[^\s/@]+:[^\s/@]+@", r"\1[REDACTED]@", text)[:2000]


def parse_junit(path: Path, defaults: dict[str, Any]) -> list[dict[str, Any]]:
    """Read individual cases, preserving failures, errors and skips."""
    tree = ET.parse(path)
    cases = []
    for case in tree.getroot().iter("testcase"):
        status, detail = "PASSED", ""
        for tag, mapped in (
            ("failure", "FAILED"),
            ("error", "ERROR"),
            ("skipped", "SKIPPED"),
        ):
            item = case.find(tag)
            if item is not None:
                status = mapped
                detail = item.get("message", "") or (item.text or "")
                break
        cases.append(
            {
                **defaults,
                "module": infer_test_module(
                    case.get("classname", ""), defaults.get("module", "core")
                ),
                "name": case.get("name", "Unnamed test"),
                "suite": case.get("classname") or defaults.get("suite", "JUnit"),
                "status": status,
                "duration_seconds": float(case.get("time", "0")),
                "details": redact_details(detail),
            }
        )
    return cases


def infer_test_module(classname: str, fallback: str) -> str:
    """Map broad backend artifacts to modules using explicit test-name evidence."""
    if "automation" in classname.lower():
        return "automation"
    if fallback != "all-backend":
        return fallback
    identity = classname.lower()
    for module, tokens in (
        ("google_analytics", ("google_analytics",)),
        ("google_ads", ("google_ads",)),
        ("platform_ops", ("platform_ops",)),
        ("ai_engine", ("ai_engine",)),
        ("identity", ("identity", "email_and_otp")),
        (
            "tenancy",
            ("tenancy", "tenant_isolation", "agencies", "memberships", "teams"),
        ),
        (
            "billing",
            (
                "billing",
                "entitlement",
                "subscription",
                "invoice",
                "payment",
                "usage_metering",
            ),
        ),
        ("business", ("business",)),
        ("campaigns", ("campaign",)),
        ("approvals", ("approval",)),
        ("publishing", ("publishing",)),
        ("inbox", ("inbox",)),
        ("gbp", ("gbp",)),
        ("meta", ("test_meta",)),
        ("linkedin", ("linkedin",)),
        ("youtube", ("youtube",)),
        ("pinterest", ("pinterest",)),
        ("whatsapp", ("whatsapp",)),
        ("x", ("test_x_",)),
        ("integrations", ("integration",)),
    ):
        if any(token in identity for token in tokens):
            return module
    return "core"


def parse_playwright(path: Path, defaults: dict[str, Any]) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = []

    def visit(suites: list[dict[str, Any]]) -> None:
        for suite in suites:
            for spec in suite.get("specs", []):
                for test in spec.get("tests", []):
                    attempts = test.get("results", [])
                    last = attempts[-1] if attempts else {}
                    outcome = test.get("status", "")
                    status = {
                        "expected": "PASSED",
                        "unexpected": "FAILED",
                        "flaky": "FAILED",
                        "skipped": "SKIPPED",
                    }.get(outcome, "NOT TESTED")
                    cases.append(
                        {
                            **defaults,
                            "name": spec.get("title", "Unnamed browser test"),
                            "suite": suite.get(
                                "title", defaults.get("suite", "Playwright")
                            ),
                            "status": status,
                            "duration_seconds": sum(
                                r.get("duration", 0) for r in attempts
                            )
                            / 1000,
                            "browser_device": test.get("projectName", "Unspecified"),
                            "details": redact_details(
                                json.dumps(last.get("errors", []), ensure_ascii=False)
                            ),
                        }
                    )
            visit(suite.get("suites", []))

    visit(payload.get("suites", []))
    return cases


def load_results(path: Path, current: dict[str, Any]) -> list[dict[str, Any]]:
    """Reject unbound, stale, mismatched or malformed evidence instead of guessing."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    bound = payload.get("provenance", {})
    for field in ("git_commit",):
        if not bound.get(field) or bound[field] != current[field]:
            raise ValueError(f"Result manifest {path.name} has mismatched {field}.")
    before = bound.get(
        "workspace_fingerprint_before", bound.get("workspace_fingerprint")
    )
    after = bound.get("workspace_fingerprint_after", bound.get("workspace_fingerprint"))
    if not before or not after or after != current["workspace_fingerprint"]:
        raise ValueError(
            f"Result manifest {path.name} has mismatched workspace_fingerprint."
        )
    workspace_changed = before != after
    if bound.get("environment") not in ENVIRONMENTS:
        raise ValueError("Result environment must be DEV, QA or PROD.")
    if not bound.get("run_id"):
        raise ValueError("Result manifest requires a run_id.")
    started = _timestamp(bound.get("started_at", ""))
    completed = _timestamp(bound.get("completed_at", ""))
    if completed < started or completed > datetime.now(UTC):
        raise ValueError("Result execution timestamps are invalid.")
    results = list(payload.get("results", []))
    for artifact in payload.get("artifacts", []):
        artifact_path = (path.parent / artifact["path"]).resolve()
        digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        if digest != artifact.get("sha256"):
            raise ValueError(
                f"Result artifact {artifact_path.name} has a mismatched digest."
            )
        defaults = {
            key: artifact[key] for key in ("application", "module", "category", "suite")
        }
        if artifact.get("format") == "junit":
            results.extend(parse_junit(artifact_path, defaults))
        elif artifact.get("format") == "playwright":
            results.extend(parse_playwright(artifact_path, defaults))
        else:
            raise ValueError("Unsupported result artifact format.")
    normalized = []
    for case in results:
        for field in ("application", "module", "category", "suite", "name", "status"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                raise ValueError(f"Result case requires a nonempty {field}.")
        if case["status"] not in STATUSES:
            raise ValueError(f"Unknown result status: {case['status']}.")
        duration = float(case.get("duration_seconds", 0))
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Result duration must be finite and nonnegative.")
        recorded_status = case["status"]
        metadata = {
            field: bound.get(field)
            for field in (
                "environment",
                "git_commit",
                "run_id",
                "started_at",
                "completed_at",
                "build_id",
                "release_id",
                "migration_version",
                "configuration_fingerprint",
                "tool_versions",
            )
        }
        normalized.append(
            {
                **case,
                **metadata,
                "workspace_fingerprint_before": before,
                "workspace_fingerprint_after": after,
                "recorded_status": recorded_status,
                "status": "BLOCKED" if workspace_changed else recorded_status,
                "duration_seconds": duration,
                "result_manifest": path.name,
                "details": (
                    "Workspace changed during execution; recorded outcome "
                    + recorded_status
                    + " cannot verify current source. "
                    if workspace_changed
                    else ""
                )
                + redact_details(case.get("details", "")),
            }
        )
    return normalized


def prompt_matrix(
    root: Path,
    results: list[dict[str, Any]],
    blockers: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    blockers = capability_blockers(root) if blockers is None else blockers
    matrix = []
    for number in range(1, 33):
        if number < 11:
            title, module, source, tests = (
                "Foundation scope; original prompt text unavailable",
                "foundation",
                "docs/architecture/SAD.md",
                "",
            )
        else:
            title, module, source, tests = PROMPTS[number]
        cases = [case for case in results if case["module"] == module]
        found = (root / source).exists()
        unavailable = [item for item in blockers if item["module"] == module]
        status = "NOT TESTED"
        if any(case["status"] in {"FAILED", "ERROR"} for case in cases):
            status = "FAILED"
        elif cases:
            status = "PARTIAL EVIDENCE"
        matrix.append(
            {
                "prompt": number,
                "scope": title,
                "module": module,
                "source": source if found else "MISSING: " + source,
                "test_source": tests
                if tests and (root / tests).exists()
                else "Not mapped",
                "classification": (
                    "Broken or Failing"
                    if status == "FAILED"
                    else "Partially Implemented"
                    if unavailable
                    else "Implemented but Not Tested"
                    if found
                    else "Not Implemented"
                ),
                "classification_final": False,
                "status": status,
                "test_cases_recorded": len(cases),
                "capability_blockers": [item["id"] for item in unavailable],
                "details": (
                    "Original individual prompt requirements are unavailable; exact completion cannot be established."
                    if number < 11
                    else "Preliminary source assessment only. Complete workflow verification is pending; passing individual cases do not establish full implementation."
                    + (
                        " Source-declared unavailable capabilities: "
                        + ", ".join(item["capability"] for item in unavailable)
                        + ". A passing safe-refusal test does not make those capabilities available."
                        if unavailable
                        else ""
                    )
                ),
            }
        )
    return matrix


def component_inventory(root: Path, files: list[str]) -> list[dict[str, Any]]:
    tests = [name for name in files if re.search(r"[._](test|spec)\.[jt]sx?$", name)]
    test_text = {name: (root / name).read_text(encoding="utf-8-sig") for name in tests}
    components = []
    for name in files:
        if not name.endswith((".tsx", ".ts")) or name in tests:
            continue
        if not name.startswith(
            (
                "apps/admin-portal/src/",
                "apps/customer-portal/src/",
                "apps/partner-portal/src/",
                "packages/mobile-core/src/",
                "packages/ui/src/",
            )
        ):
            continue
        if "/mocks/" in name or name.endswith(".d.ts"):
            continue
        text = (root / name).read_text(encoding="utf-8-sig")
        symbols = re.findall(
            r"export\s+(?:default\s+)?(?:function|const|class)\s+(\w+)", text
        )
        controls = Counter(
            re.findall(
                r"<(button|input|select|textarea|Button|TextInput|Pressable|Switch)\b",
                text,
            )
        )
        kind = (
            "screen"
            if "/app/" in name
            else "hook"
            if any(s.startswith("use") for s in symbols)
            else "component/service"
        )
        components.append(
            {
                "path": name,
                "application": "shared-ui"
                if name.startswith("packages/")
                else name.split("/")[1],
                "kind": kind,
                "exported_symbols": symbols,
                "static_control_counts": dict(controls),
                "referenced_by_tests": [
                    test
                    for test, content in test_text.items()
                    if any(symbol in content for symbol in symbols)
                ],
                "status": "NOT TESTED",
                "details": "Static references and control counts are discovery evidence; rendered interaction coverage is not inferred.",
            }
        )
    return components


def documentation_findings(root: Path, files: list[str]) -> list[dict[str, Any]]:
    findings = []
    for name in files:
        if not name.endswith(".md") or not name.startswith(
            ("docs/", "AGENTS", "GEMINI", "README")
        ):
            continue
        text = (root / name).read_text(encoding="utf-8-sig")
        for line_number, line in enumerate(text.splitlines(), 1):
            for target in re.findall(r"\]\(([^)]+\.md)(?:#[^)]*)?\)", line):
                if "://" in target and not target.startswith("file:///"):
                    continue
                if target.startswith("file:///"):
                    # Older documents embed workstation-specific repository paths.
                    marker = "social_media_tool/"
                    lower = target.lower()
                    if marker not in lower:
                        continue
                    resolved = root / target[lower.index(marker) + len(marker) :]
                else:
                    resolved = (root / name).parent / target
                if not resolved.exists():
                    findings.append(
                        {
                            "source": name,
                            "line": line_number,
                            "target": target,
                            "status": "FAILED",
                            "details": "Referenced document is missing.",
                        }
                    )
    return findings


def static_findings(root: Path) -> list[dict[str, Any]]:
    rules = [
        (
            "P33-OPS-001",
            "critical",
            "enterprise.ps1",
            "($TargetEnv -eq 'prod' -or $TargetEnv -eq 'local')",
            "Default local deployment is treated as production.",
        ),
        (
            "P33-OPS-002",
            "high",
            "enterprise.ps1",
            "Stop-ProcessTree -ProcessId ([int]$oldPidRaw.Trim())",
            "Startup terminates a process using a legacy PID without ownership verification.",
        ),
        (
            "P33-AUTH-001",
            "medium",
            "apps/backend/app/core/security.py",
            'return f"pbkdf2_sha256$',
            "Password hashing uses PBKDF2 while the charter requires Argon2id; plan a compatible hash migration.",
        ),
        (
            "P33-AUTH-002",
            "medium",
            "apps/backend/app/modules/identity/router.py",
            'samesite="lax"',
            "Session cookie policy differs from the charter's Strict requirement; verify OAuth and cross-origin flows before changing it.",
        ),
    ]
    findings = []
    for code, severity, source, needle, detail in rules:
        path = root / source
        if not path.exists():
            continue
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8-sig").splitlines(), 1
        ):
            if needle in line:
                findings.append(
                    {
                        "id": code,
                        "severity": severity,
                        "source": source,
                        "line": line_number,
                        "status": "OPEN",
                        "details": detail,
                    }
                )
                break
    if not (root / "docs/product/PRD.md").exists():
        findings.append(
            {
                "id": "P33-DOC-001",
                "severity": "high",
                "source": "docs/product/PRD.md",
                "line": None,
                "status": "OPEN",
                "details": "The charter's required product requirements document is missing; original prompt scope cannot be reconstructed completely.",
            }
        )
    return findings


def capability_blockers(root: Path) -> list[dict[str, Any]]:
    """Record current source refusal gates separately from unsafe-source defects.

    These records describe source-inspected capability limits. They do not infer
    deployment health, native tooling or runtime availability on this machine.
    """
    blockers = []
    billing_source = "apps/backend/app/modules/billing/gateways/factory.py"
    billing_path = root / billing_source
    if billing_path.exists():
        tree = ast.parse(billing_path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call):
                continue
            values = {
                item.arg: item.value.value
                for item in node.exc.keywords
                if isinstance(item.value, ast.Constant)
            }
            if (
                values.get("code") == "BILLING_PROVIDER_UNAVAILABLE"
                and values.get("status_code") == 503
            ):
                blockers.append(
                    {
                        "id": "P33-CAP-BILLING",
                        "application": "backend",
                        "module": "billing",
                        "capability": "Live billing provider execution",
                        "environment_scope": "Non-sandbox operation",
                        "status": "BLOCKED",
                        "cause": "Provider execution unavailable",
                        "evidence_kind": "Source inspection",
                        "evidence_source": billing_source,
                        "evidence_line": node.lineno,
                        "details": "The current source declares a BILLING_PROVIDER_UNAVAILABLE refusal with HTTP 503. This is a deliberate safety gate, not a failing regression test. Unblock only after real provider execution and its governed workflow are implemented and verified; sandbox guard tests do not verify live payments.",
                    }
                )
                break
    for environment, source in (
        ("QA", ".github/workflows/promote-qa.yml"),
        ("PROD", ".github/workflows/deploy-prod.yml"),
    ):
        path = root / source
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        for index, line in enumerate(lines):
            if not re.match(
                r"^\s*-\s+name:\s*Block incomplete remote deployment\s*$", line
            ):
                continue
            block = "\n".join(lines[index + 1 : index + 5])
            if (
                re.search(r"^\s+exit 1\s*$", block, re.MULTILINE)
                and f"{environment} deployment is BLOCKED" in block
            ):
                blockers.append(
                    {
                        "id": f"P33-CAP-DEPLOY-{environment}",
                        "application": "operations",
                        "module": "platform_ops",
                        "capability": f"{environment} remote deployment",
                        "environment_scope": environment,
                        "status": "BLOCKED",
                        "cause": "Deployment executor unavailable",
                        "evidence_kind": "Source inspection",
                        "evidence_source": source,
                        "evidence_line": index + 1,
                        "details": "The current workflow explicitly exits before remote deployment because artifact delivery and verified completion are unavailable. This safety gate is separate from repaired release-ledger defects. Unblock only with an approved exact-artifact executor, release evidence and verified remote completion; no remote deployment existence is inferred.",
                    }
                )
                break
    return blockers


def environment_comparison(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, ...], dict[str, Any]] = {}
    for case in results:
        key = tuple(case[field] for field in ("application", "module", "suite", "name"))
        entry = groups.setdefault(
            key, dict(zip(("application", "module", "suite", "name"), key, strict=True))
        )
        env = case["environment"]
        if env in entry:
            raise ValueError(
                "Ambiguous duplicate result identity for one environment; compare separate runs separately."
            )
        entry[env] = case["status"]
    for entry in groups.values():
        for env in ENVIRONMENTS:
            entry.setdefault(env, "NOT TESTED")
        states = {entry[env] for env in ENVIRONMENTS}
        entry["comparison"] = (
            "Consistent recorded result"
            if len(states) == 1
            else "Different or missing evidence"
        )
    return list(groups.values())


def summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    cases = [case for case in results if case.get("record_type", "case") != "command"]
    commands = [case for case in results if case.get("record_type") == "command"]
    counts = Counter(case["status"] for case in cases)
    executed = counts["PASSED"] + counts["FAILED"] + counts["ERROR"]
    return {
        "total_recorded_cases": len(cases),
        "total_recorded_commands": len(commands),
        "command_counts": dict(Counter(case["status"] for case in commands)),
        "counts": dict(counts),
        "pass_percentage": round(100 * counts["PASSED"] / executed, 2)
        if executed
        else None,
        "scope": "Recorded cases only; this is not a platform completion percentage.",
    }


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    if not rows:
        return '<p class="empty">NOT TESTED — no matching current execution evidence was supplied.</p>'
    head = "".join(
        f'<th scope="col"><button type="button" data-sort="{index}">{esc(column.replace("_", " "))}</button></th>'
        for index, column in enumerate(columns)
    )
    body = []
    for row in rows:
        cells = []
        for column in columns:
            value = row.get(column, "")
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            if column == "details":
                cells.append(
                    f"<td><details><summary>Details</summary><p>{esc(value)}</p></details></td>"
                )
            else:
                cells.append(f"<td>{esc(value)}</td>")
        body.append(
            f'<tr data-status="{esc(row.get("status", ""))}">{"".join(cells)}</tr>'
        )
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def render_report(
    title: str, audit: dict[str, Any], sections: list[tuple[str, str]]
) -> str:
    context = audit["provenance"]
    navigation = " · ".join(
        f'<a href="{slug}.html">{esc(name)}</a>' for slug, name in REPORTS.items()
    )
    content = "".join(
        f"<section><h2>{esc(heading)}</h2>{body}</section>"
        for heading, body in sections
    )
    statuses = "".join(
        f"<option>{esc(status)}</option>" for status in sorted(STATUSES | {"OPEN"})
    )
    return (
        """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>"""
        + esc(title)
        + """ | SocionAI</title>
<style>
:root{--background:#f4f6fa;--surface:#fff;--text:#182235;--muted:#526174;--border:#d8deea;--primary:#3156a5;--space:1rem;--radius:.5rem;color-scheme:light dark}
@media(prefers-color-scheme:dark){:root{--background:#121923;--surface:#1b2533;--text:#e8edf5;--muted:#b4c0d0;--border:#3a495b;--primary:#a8c2ff}}
*{box-sizing:border-box}body{margin:0;background:var(--background);color:var(--text);font:1rem/1.5 system-ui,sans-serif}header,main,footer{padding:var(--space) clamp(1rem,3vw,3rem)}header{background:var(--surface);border-bottom:1px solid var(--border)}h1{font-size:1.75rem;margin:.5rem 0}h2{font-size:1.2rem}a{color:var(--primary)}nav{font-size:.875rem;line-height:2}section{margin:1.5rem 0}.meta,.empty{color:var(--muted)}.filters{display:flex;gap:var(--space);flex-wrap:wrap}label{display:grid;gap:.25rem}input,select,button{font:inherit;color:inherit;background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:.5rem}button{cursor:pointer}a:focus-visible,input:focus-visible,select:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid var(--primary);outline-offset:2px}.table-wrap{overflow:auto;border:1px solid var(--border);border-radius:var(--radius)}table{border-collapse:collapse;width:100%;background:var(--surface);font-size:.875rem}th,td{padding:.75rem;text-align:left;vertical-align:top;border-bottom:1px solid var(--border);overflow-wrap:anywhere}th button{font-weight:600;border:0;padding:0;white-space:nowrap}details p{white-space:pre-wrap;max-width:60ch}code{overflow-wrap:anywhere}footer{font-size:.875rem}tr[hidden]{display:none}
</style></head><body><header><strong>SocionAI · Platform Assurance</strong><h1>"""
        + esc(title)
        + """</h1><nav aria-label="Report navigation"><a href="index.html">Overview</a> · """
        + navigation
        + """</nav></header><main><p class="meta">Environment: """
        + esc(context["environment"])
        + """ · Generated: """
        + esc(audit["generated_at"])
        + """<br>Commit: <code>"""
        + esc(context["git_commit"])
        + """</code> · Modified workspace: """
        + esc(context["dirty"])
        + """<br>Run: <code>"""
        + esc(context["run_id"])
        + """</code></p>
<p>Source discovery is separate from functional verification. Missing execution evidence is never counted as a pass. Unrecorded environments remain NOT TESTED; deployment status is unknown.</p>
<div class="filters"><label>Search report<input id="search" type="search" placeholder="Search rows"></label><label>Status<select id="status"><option value="">All statuses</option>"""
        + statuses
        + """</select></label></div>"""
        + content
        + """</main><footer>Evidence: <a href="audit.json">Machine-readable audit</a>. Report generation does not start services, run tests or deploy applications.</footer>
<script>
const search=document.querySelector('#search');const status=document.querySelector('#status');function filterRows(){document.querySelectorAll('tbody tr').forEach(row=>{row.hidden=!row.textContent.toLowerCase().includes(search.value.toLowerCase())||(status.value!==''&&row.dataset.status!==status.value)})}search.addEventListener('input',filterRows);status.addEventListener('change',filterRows);document.querySelectorAll('[data-sort]').forEach(button=>button.addEventListener('click',()=>{const table=button.closest('table');const body=table.querySelector('tbody');const index=Number(button.dataset.sort);const reverse=button.dataset.direction==='ascending';table.querySelectorAll('th').forEach(th=>th.removeAttribute('aria-sort'));button.dataset.direction=reverse?'descending':'ascending';button.closest('th').setAttribute('aria-sort',button.dataset.direction);Array.from(body.rows).sort((a,b)=>a.cells[index].textContent.localeCompare(b.cells[index].textContent,undefined,{numeric:true})*(reverse?-1:1)).forEach(row=>body.appendChild(row))}));
</script></body></html>"""
    )


def write_reports(
    root: Path, output_dir: Path, environment: str, manifests: list[Path]
) -> Path:
    files = source_inventory(root)
    context = provenance(root, files, environment)
    results = [case for path in manifests for case in load_results(path, context)]
    comparisons = environment_comparison(results)
    blockers = capability_blockers(root)
    audit = {
        "schema_version": 1,
        "provenance": context,
        "generated_at": utc_now(),
        "summary": summary(results),
        "applications": [
            name
            for name in (
                "backend",
                "admin-portal",
                "customer-portal",
                "partner-portal",
                "customer-android-app",
                "customer-ios-app",
                "partner-android-app",
                "partner-ios-app",
                "admin-android-app",
                "admin-ios-app",
            )
            if (root / "apps" / name).is_dir()
        ],
        "source_file_count": len(files),
        "prompts": prompt_matrix(root, results, blockers),
        "findings": static_findings(root),
        "capability_blockers": blockers,
        "documentation_findings": documentation_findings(root, files),
        "components": component_inventory(root, files),
        "test_results": results,
        "environment_comparison": comparisons,
        "environment_status": {
            env: "RECORDED"
            if any(case["environment"] == env for case in results)
            else "NOT TESTED"
            for env in ENVIRONMENTS
        },
        "limitations": [
            "Original individual Prompts 1–32 were not supplied as repository artifacts.",
            "Static inventory does not prove endpoint, database, authorization, tenant isolation or UI behavior.",
            "Only explicitly supplied result manifests with matching commit and source fingerprint are imported.",
            "No deployment existence or provider connection is inferred from configuration templates.",
            "Direct source references in tests do not prove rendered component interaction coverage.",
        ],
    }
    final_context = provenance(root, source_inventory(root), environment)
    context["workspace_fingerprint_after"] = final_context["workspace_fingerprint"]
    context["source_changed_during_audit"] = (
        context["workspace_fingerprint"] != final_context["workspace_fingerprint"]
    )
    if context["source_changed_during_audit"]:
        for case in results:
            case["status"] = "BLOCKED"
            case["details"] = (
                "Source changed during audit collection. " + case["details"]
            )
        audit["summary"] = summary(results)
        comparisons = environment_comparison(results)
        audit["environment_comparison"] = comparisons
        audit["limitations"].append(
            "Source changed while collecting the audit; current execution verification is blocked."
        )
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = output_dir / f"platform-audit-{stamp}-{context['run_id'][:8]}"
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    evidence_columns = [
        "application",
        "module",
        "suite",
        "name",
        "environment",
        "status",
        "duration_seconds",
        "details",
    ]
    all_evidence = table(results, evidence_columns)
    capability_columns = [
        "id",
        "capability",
        "environment_scope",
        "status",
        "evidence_kind",
        "evidence_source",
        "evidence_line",
        "details",
    ]
    capability_evidence = (
        table(blockers, capability_columns)
        if blockers
        else '<p class="empty">No selected capability refusal gate was detected. Availability still requires workflow verification.</p>'
    )
    sections = {
        "repository-audit": [
            ("Source-declared capability blockers", capability_evidence),
            (
                "Findings",
                table(
                    audit["findings"],
                    ["id", "severity", "source", "line", "status", "details"],
                ),
            ),
            ("Recorded execution evidence", all_evidence),
        ],
        "prompt-verification": [
            (
                "Verification matrix",
                table(
                    audit["prompts"],
                    [
                        "prompt",
                        "scope",
                        "source",
                        "test_source",
                        "classification",
                        "status",
                        "details",
                    ],
                ),
            )
        ],
        "enterprise-script-validation": [
            (
                "Deployment capability blockers",
                table(
                    [item for item in blockers if item["module"] == "platform_ops"],
                    capability_columns,
                )
                if any(item["module"] == "platform_ops" for item in blockers)
                else '<p class="empty">No selected remote-deployment refusal gate was detected. Remote execution is not verified.</p>',
            ),
            (
                "Operational execution evidence",
                table(
                    [case for case in results if case["category"] == "operational"],
                    evidence_columns,
                ),
            ),
        ],
        "component-ui-ux": [
            (
                "Source inventory",
                table(
                    audit["components"],
                    [
                        "application",
                        "path",
                        "kind",
                        "exported_symbols",
                        "static_control_counts",
                        "referenced_by_tests",
                        "status",
                    ],
                ),
            ),
            (
                "Recorded UI evidence",
                table(
                    [
                        case
                        for case in results
                        if case["application"]
                        in {
                            "web-admin",
                            "web-customer",
                            "admin-portal",
                            "customer-portal",
                            "partner-portal",
                            "web-portals",
                            "mobile",
                            "shared-ui",
                        }
                    ],
                    evidence_columns,
                ),
            ),
        ],
        "environment-comparison": [
            (
                "Environment availability",
                table(
                    [
                        {
                            "environment": env,
                            "status": state,
                            "details": "Deployment existence is unknown unless separately recorded.",
                        }
                        for env, state in audit["environment_status"].items()
                    ],
                    ["environment", "status", "details"],
                ),
            ),
            (
                "Matching test identities",
                table(
                    comparisons,
                    [
                        "application",
                        "module",
                        "suite",
                        "name",
                        "DEV",
                        "QA",
                        "PROD",
                        "comparison",
                    ],
                ),
            ),
        ],
        "documentation-synchronization": [
            (
                "Broken document references",
                table(
                    audit["documentation_findings"],
                    ["source", "line", "target", "status", "details"],
                ),
            )
        ],
        "marketing-automation": [
            (
                "Recorded automation evidence",
                table(
                    [case for case in results if case["module"] == "automation"],
                    evidence_columns,
                ),
            )
        ],
    }
    for slug, title in REPORTS.items():
        (run_dir / f"{slug}.html").write_text(
            render_report(title, audit, sections[slug]), encoding="utf-8"
        )
    overview = [
        (
            "Recorded test summary",
            table(
                [audit["summary"]],
                [
                    "total_recorded_cases",
                    "total_recorded_commands",
                    "command_counts",
                    "counts",
                    "pass_percentage",
                    "scope",
                ],
            ),
        ),
        (
            "Evidence limitations",
            "<ul>"
            + "".join(f"<li>{esc(item)}</li>" for item in audit["limitations"])
            + "</ul>",
        ),
    ]
    (run_dir / "index.html").write_text(
        render_report("Audit Overview", audit, overview), encoding="utf-8"
    )
    return run_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", choices=ENVIRONMENTS, default="DEV")
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "reports/test-reports"
    )
    parser.add_argument("--results", type=Path, nargs="*", default=[])
    parser.add_argument(
        "--context", action="store_true", help="Print current source provenance only."
    )
    args = parser.parse_args()
    try:
        if args.context:
            print(
                json.dumps(
                    provenance(ROOT, source_inventory(ROOT), args.environment), indent=2
                )
            )
        else:
            run_dir = write_reports(
                ROOT, args.output_dir.resolve(), args.environment, args.results
            )
            print(
                json.dumps(
                    {"run_dir": str(run_dir), "index": str(run_dir / "index.html")}
                )
            )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ET.ParseError,
        subprocess.SubprocessError,
    ) as error:
        print(f"Audit generation failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
