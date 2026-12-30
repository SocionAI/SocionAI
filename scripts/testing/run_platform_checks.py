"""Run a fixed local validation allowlist and write provenance-bound evidence.

No installation, application startup, migration, deployment or external-provider
action is included. Spell checking always precedes other selected checks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from build_provenance import (
    compile_input_context,
    package_manager_version,
    verify_build_context,
    write_build_context,
)
from platform_audit import provenance, redact_details, source_inventory, utc_now

ROOT = Path(__file__).resolve().parents[2]
SUITES = {
    "spell": ("shared", "quality", "Spell checking"),
    "ruff": ("backend", "quality", "Python lint"),
    "format": ("backend", "quality", "Python formatting"),
    "backend": ("backend", "unit", "Backend unit and integration tests"),
    "lint": ("all-applications", "quality", "Workspace lint"),
    "type-check": ("all-applications", "quality", "Workspace type checking"),
    "unit": ("all-applications", "unit", "Workspace unit and component tests"),
    "shared-ui": ("shared-ui", "component", "Shared UI component tests"),
    "admin": ("admin-portal", "component", "Admin portal component tests"),
    "customer": ("customer-portal", "component", "Customer portal component tests"),
    "mobile": ("mobile", "unit", "Mobile unit tests"),
    "operations": ("operations", "operational", "PowerShell safety regressions"),
    "infrastructure": (
        "operations",
        "operational",
        "PowerShell inventory and Compose configuration checks",
    ),
    "reporting": ("operations", "unit", "Audit and runner regressions"),
    "build": (
        "all-applications",
        "build",
        "Application builds and portal output verification",
    ),
}


def commands(
    root: Path,
    run_dir: Path,
    python_executable: Path | None = None,
    environment: dict[str, str] | None = None,
) -> dict[str, list[str]]:
    """Resolve existing executables; never ask a package runner to install them."""
    package_runner = (
        shutil.which("pnpm", path=(environment or child_environment()).get("PATH"))
        or "pnpm"
    )
    python = str(python_executable or sys.executable)
    command_map = {
        "spell": [package_runner, "cspell"],
        "ruff": [
            python,
            "-m",
            "ruff",
            "check",
            "apps/backend",
            "scripts",
            "--output-format",
            "concise",
        ],
        "format": [
            python,
            "-m",
            "ruff",
            "format",
            "--check",
            "apps/backend",
            "scripts",
        ],
        "backend": [
            python,
            "-m",
            "pytest",
            "apps/backend/tests",
            "--ignore=apps/backend/tests/e2e",
            "-q",
            f"--junitxml={run_dir / 'backend-junit.xml'}",
            "-p",
            "no:cacheprovider",
            f"--basetemp={run_dir / 'backend-temp'}",
        ],
        "lint": [package_runner, "lint", "--force", "--concurrency=1"],
        "type-check": [package_runner, "type-check", "--force", "--concurrency=1"],
        "unit": [package_runner, "test", "--force", "--concurrency=1"],
        "build": [
            package_runner,
            "--workspace-concurrency=1",
            "--filter",
            "admin-portal",
            "--filter",
            "customer-portal",
            "--filter",
            "partner-portal",
            "run",
            "build",
        ],
        "operations": [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(root / "scripts/operations/Test-EnterpriseOperations.ps1"),
            "-ReportPath",
            str(run_dir / "operations-junit.xml"),
        ],
        "infrastructure": [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(root / "scripts/validate_infrastructure.ps1"),
        ],
        "reporting": [
            python,
            "-m",
            "pytest",
            "scripts/testing/tests",
            "-q",
            "-o",
            "asyncio_default_fixture_loop_scope=function",
            "-p",
            "no:cacheprovider",
            f"--junitxml={run_dir / 'reporting-junit.xml'}",
            f"--basetemp={run_dir / 'reporting-temp'}",
        ],
    }
    for name, package in (
        ("shared-ui", "@socion/ui"),
        ("admin", "admin-portal"),
        ("customer", "customer-portal"),
        ("mobile", "@socion/mobile-core"),
    ):
        command_map[name] = [
            package_runner,
            "--filter",
            package,
            "exec",
            "vitest",
            "run",
            "--maxWorkers=1",
            "--reporter=junit",
            f"--outputFile={run_dir / (name + '-junit.xml')}",
        ]
    return command_map


def child_environment(
    node_bin_dir: Path | None = None, pnpm_bin_dir: Path | None = None
) -> dict[str, str]:
    environment = os.environ.copy()
    environment.pop("FORCE_COLOR", None)
    environment.pop("NO_COLOR", None)
    environment.pop("SOCIONAI_ENV_FILE", None)
    environment["PYTHONUTF8"] = "1"
    environment["PNPM_CONFIG_PM_ON_FAIL"] = "ignore"
    environment["CI"] = "1"
    environment["NEXT_TELEMETRY_DISABLED"] = "1"
    environment["NEXT_PUBLIC_API_URL"] = "http://localhost:8000"
    environment["NEXT_PUBLIC_APP_ENV"] = "DEV"
    environment["ENVIRONMENT"] = "testing"
    environment["ENABLE_SANDBOX_MODE"] = "true"
    for directory in (node_bin_dir, pnpm_bin_dir):
        if directory is None:
            continue
        environment["PATH"] = str(directory) + os.pathsep + environment.get("PATH", "")
    return environment


def tool_versions(
    root: Path, python_executable: str, environment: dict[str, str]
) -> dict[str, str]:
    versions = {
        "runtime_policy": "Latest stable Python, Node and pnpm are required; recorded versions are not assumed latest."
    }
    for name, executable in (
        ("python", python_executable),
        ("node", shutil.which("node", path=environment.get("PATH"))),
        ("pnpm", shutil.which("pnpm", path=environment.get("PATH"))),
    ):
        if not executable:
            versions[name] = "NOT AVAILABLE"
            continue
        try:
            result = subprocess.run(
                [executable, "--version"],
                # Outside the repository, pnpm cannot auto-switch to the pin and
                # disguise the actual selected executable's version.
                cwd=tempfile.gettempdir() if name == "pnpm" else root,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
                env=environment,
            )
            versions[name] = (
                result.stdout.strip() if result.returncode == 0 else "BLOCKED"
            )
        except (OSError, subprocess.SubprocessError):
            versions[name] = "BLOCKED"
    return versions


def selected_node_directory(root: Path) -> Path | None:
    """Prefer the installed private Windows runtime, then a compatible system Node."""
    pin = root / ".node-version"
    if os.name != "nt" or not pin.is_file():
        return None
    version = pin.read_text(encoding="utf-8").strip()
    if not version or any(part not in "0123456789." for part in version):
        raise ValueError("The Node version pin is invalid.")
    directory = root / ".local" / "tools" / f"node-v{version}-win-x64"
    if (directory / "node.exe").is_file():
        return directory
    system_node = shutil.which("node")
    return Path(system_node).resolve().parent if system_node else None


def selected_pnpm_directory(root: Path) -> Path | None:
    """Prefer a private pnpm executable matching the canonical pin."""
    if os.name != "nt" or not (root / "package.json").is_file():
        return None
    version = package_manager_version(root)
    base = root / ".local" / "tools" / f"pnpm-{version}"
    for candidate in (
        base / "native" / "pnpm.exe",
        base / "node_modules" / "pnpm" / "pnpm.exe",
        base / "node_modules" / ".bin" / "pnpm.cmd",
    ):
        if candidate.is_file():
            return candidate.parent
    return None


def _parse_version_tuple(raw: str) -> tuple[int, ...] | None:
    parts = raw.strip().split(".")
    if not parts or any(not p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def validate_tool_versions(root: Path, versions: dict[str, str]) -> None:
    """Fail before checks when installed runtimes are older than verified pins."""
    for name, pin_name, prefix in (
        ("python", ".python-version", "Python "),
        ("node", ".node-version", "v"),
    ):
        pin = root / pin_name
        if not pin.is_file():
            continue
        expected = pin.read_text(encoding="utf-8").strip()
        actual = versions.get(name, "").removeprefix(prefix)
        expected_tuple = _parse_version_tuple(expected)
        actual_tuple = _parse_version_tuple(actual)
        if (
            not expected
            or expected_tuple is None
            or actual_tuple is None
            or actual_tuple < expected_tuple
        ):
            raise ValueError(
                f"Select {name} >= {expected} from {pin_name} before running checks; "
                f"observed {actual or 'unavailable'}. No runtime was installed."
            )
    if (root / "package.json").is_file():
        expected = package_manager_version(root)
        if versions.get("pnpm") != expected:
            raise ValueError(
                f"Select pnpm {expected} from package.json before running checks; "
                f"observed {versions.get('pnpm', 'unavailable')}. No tool was installed."
            )


def current_context(root: Path) -> dict[str, Any]:
    return provenance(root, source_inventory(root), "DEV")


def execute_check(
    command: list[str],
    root: Path,
    timeout: int,
    environment: dict[str, str] | None = None,
) -> tuple[int | None, str]:
    executable = command[0]
    environment = environment or child_environment()
    if not Path(executable).is_file() and not shutil.which(
        executable, path=environment.get("PATH")
    ):
        return (
            None,
            "Required executable is unavailable; dependencies were not installed.",
        )
    try:
        result = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            errors="replace",
            encoding="utf-8",
            check=False,
            timeout=timeout,
            env=environment,
        )
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        return 124, output + "\nValidation timed out."
    except OSError:
        return (
            None,
            "The validation process could not start. Check the installed local toolchain.",
        )


def run_checks(
    root: Path,
    output_dir: Path,
    selected: list[str],
    timeout: int,
    python_executable: Path | None = None,
    node_bin_dir: Path | None = None,
    reuse_portal_builds: bool = False,
) -> dict[str, Any]:
    ordered = [
        "spell",
        *(suite for suite in dict.fromkeys(selected) if suite != "spell"),
    ]
    if any(suite not in SUITES for suite in ordered):
        raise ValueError("Unknown suite selector.")
    run_id = uuid.uuid4().hex
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = output_dir / f"platform-checks-{stamp}-{run_id[:8]}"
    run_dir.mkdir(parents=True, exist_ok=False)
    environment = child_environment(
        node_bin_dir or selected_node_directory(root), selected_pnpm_directory(root)
    )
    command_map = commands(root, run_dir, python_executable, environment)
    versions = tool_versions(root, command_map["backend"][0], environment)
    validate_tool_versions(root, versions)
    manifests = []
    spell_passed = False
    statuses = []
    for suite in ordered:
        print(json.dumps({"suite": suite, "status": "RUNNING"}), flush=True)
        before = current_context(root)
        started_at = utc_now()
        started = time.monotonic()
        application, category, label = SUITES[suite]
        command = command_map[suite]
        reuse_build = suite == "build" and reuse_portal_builds
        portal_proof = None
        portal_checks = {
            "before": "NOT TESTED",
            "after": "NOT TESTED",
            "mobile_export_executed": False,
        }
        if reuse_build:
            command = [command_map["build"][0], "--filter", "mobile", "build"]
        build_inputs = (
            compile_input_context(root, environment)
            if suite == "build" and not reuse_build
            else None
        )
        if suite != "spell" and not spell_passed:
            exit_code, output, status = (
                None,
                "Blocked because the mandatory spell-check prerequisite did not pass.",
                "BLOCKED",
            )
        else:
            if reuse_build:
                try:
                    portal_proof = verify_build_context(
                        root, before["workspace_fingerprint"]
                    )
                    portal_checks["before"] = "PASSED"
                except (OSError, ValueError, KeyError, TypeError):
                    portal_checks["before"] = "BLOCKED"
            if reuse_build and portal_proof is None:
                exit_code, output = (
                    None,
                    "Portal build verification failed before mobile export; run a fresh full build.",
                )
            else:
                exit_code, output = execute_check(command, root, timeout, environment)
                portal_checks["mobile_export_executed"] = (
                    reuse_build and exit_code is not None
                )
            status = (
                "BLOCKED"
                if exit_code is None
                else "PASSED"
                if exit_code == 0
                else "FAILED"
            )
        after = current_context(root)
        if reuse_build and portal_proof is not None:
            try:
                verified_after = verify_build_context(
                    root, after["workspace_fingerprint"]
                )
                if verified_after["payload_sha256"] != portal_proof["payload_sha256"]:
                    raise ValueError("Portal proof changed during mobile export.")
                portal_checks["after"] = "PASSED"
            except (OSError, ValueError, KeyError, TypeError):
                portal_checks["after"] = "BLOCKED"
                status = "BLOCKED"
                output += "\nPortal build verification failed after mobile export; current build verification is blocked."
        duration = round(time.monotonic() - started, 3)
        source_changed = (
            before["workspace_fingerprint"] != after["workspace_fingerprint"]
        )
        if (
            suite == "build"
            and not reuse_build
            and status == "PASSED"
            and not source_changed
        ):
            try:
                write_build_context(
                    root,
                    {
                        **after,
                        "run_id": f"{run_id}-build",
                        "started_at": started_at,
                        "completed_at": utc_now(),
                    },
                    versions,
                    build_inputs,
                    environment,
                )
            except (OSError, ValueError):
                status = "BLOCKED"
                output += "\nPortal build evidence could not be recorded. Rebuild both portals before browser checks."
        recorded_status = status
        if source_changed:
            status = "BLOCKED"
        spell_passed = suite == "spell" and status == "PASSED" or spell_passed
        log_path = run_dir / f"{suite}.log"
        # Redact each line so the full useful log is retained without copying credentials.
        log_path.write_text(
            "\n".join(redact_details(line) for line in output.splitlines()) + "\n",
            encoding="utf-8",
        )
        context = {
            **before,
            "run_id": f"{run_id}-{suite}",
            "started_at": started_at,
            "completed_at": utc_now(),
            "workspace_fingerprint_before": before["workspace_fingerprint"],
            "workspace_fingerprint_after": after["workspace_fingerprint"],
            "tool_versions": versions,
        }
        result = {
            "record_type": "command",
            "application": application,
            "module": "all-backend" if suite == "backend" else "platform-quality",
            "category": category,
            "suite": suite,
            "name": label + " command",
            "status": recorded_status,
            "duration_seconds": duration,
            "details": f"Exit code: {exit_code}. Current verification: {status}. "
            + ("Workspace changed during execution. " if source_changed else "")
            + f"See {log_path.name} for sanitized output. Command success is not a per-feature verification claim.",
            "exit_code": exit_code,
            "command": command,
            "log_path": log_path.name,
            "log_sha256": hashlib.sha256(log_path.read_bytes()).hexdigest(),
        }
        if reuse_build:
            method = (
                "existing portal input/asset/tool verification and fresh mobile export"
            )
            result["method"] = method
            result["portal_verification"] = portal_checks
            context["build_method"] = method
            if portal_proof is not None:
                result["portal_build_evidence"] = {
                    "payload_sha256": portal_proof["payload_sha256"],
                    "bundles": portal_proof["bundles"],
                    "original_provenance": portal_proof["provenance"],
                }
                context["portal_build_payload_sha256"] = portal_proof["payload_sha256"]
        artifacts = []
        junit = run_dir / "backend-junit.xml"
        if suite == "backend" and junit.exists():
            artifacts.append(
                {
                    "format": "junit",
                    "path": junit.name,
                    "sha256": hashlib.sha256(junit.read_bytes()).hexdigest(),
                    "application": "backend",
                    "module": "all-backend",
                    "category": "unit-and-integration",
                    "suite": "pytest",
                }
            )
        if suite in {
            "shared-ui",
            "admin",
            "customer",
            "mobile",
            "operations",
            "reporting",
        }:
            suite_junit = run_dir / f"{suite}-junit.xml"
            if suite_junit.exists():
                artifacts.append(
                    {
                        "format": "junit",
                        "path": suite_junit.name,
                        "sha256": hashlib.sha256(suite_junit.read_bytes()).hexdigest(),
                        "application": application,
                        "module": suite,
                        "category": category,
                        "suite": suite,
                    }
                )
        manifest = run_dir / f"{suite}-results.json"
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "provenance": context,
                    "results": [result],
                    "artifacts": artifacts,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        manifests.append(str(manifest))
        statuses.append(
            {
                "suite": suite,
                "status": status,
                "exit_code": exit_code,
                "duration_seconds": duration,
            }
        )
        print(json.dumps(statuses[-1]), flush=True)
    outcome = {
        "run_dir": str(run_dir),
        "manifests": manifests,
        "checks": statuses,
        "tool_versions": versions,
    }
    (run_dir / "checks.json").write_text(
        json.dumps(outcome, indent=2), encoding="utf-8"
    )
    return outcome


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--list",
        action="store_true",
        help="List the fixed local check allowlist without execution.",
    )
    parser.add_argument("--suite", action="append", choices=SUITES, default=[])
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "reports/test-reports"
    )
    parser.add_argument("--timeout-seconds", type=int, default=1800)
    parser.add_argument(
        "--reuse-portal-builds",
        action="store_true",
        help="Verify existing portal input, asset and tool evidence before and after a fresh mobile export; preserve original portal build proof.",
    )
    parser.add_argument(
        "--python-executable",
        type=Path,
        help="Use an installed project runtime for Python checks.",
    )
    parser.add_argument(
        "--node-bin-dir",
        type=Path,
        help="Prepend an installed Node runtime directory to the child PATH.",
    )
    args = parser.parse_args()
    if args.list:
        print(
            json.dumps(
                {
                    name: {
                        "application": values[0],
                        "category": values[1],
                        "description": values[2],
                    }
                    for name, values in SUITES.items()
                },
                indent=2,
            )
        )
        return 0
    if args.timeout_seconds < 1:
        parser.error("--timeout-seconds must be positive.")
    try:
        outcome = run_checks(
            ROOT,
            args.output_dir.resolve(),
            args.suite or [suite for suite in SUITES if suite != "unit"],
            args.timeout_seconds,
            args.python_executable.resolve() if args.python_executable else None,
            args.node_bin_dir.resolve() if args.node_bin_dir else None,
            reuse_portal_builds=args.reuse_portal_builds,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Validation runner failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(outcome))
    return 0 if all(check["status"] == "PASSED" for check in outcome["checks"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
