"""Exercise static PowerShell validation with an isolated repository and fake Docker."""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path

VALIDATOR = Path(__file__).resolve().parents[2] / "validate_infrastructure.ps1"
SHELL = shutil.which("powershell.exe") or shutil.which("pwsh")
REQUIRED_FILES = (
    "infrastructure/docker/Dockerfile.backend",
    "infrastructure/docker/Dockerfile.web-admin",
    "infrastructure/docker/Dockerfile.web-customer",
    "infrastructure/docker/Dockerfile.partner-portal",
    "apps/customer-android-app/package.json",
    "apps/customer-android-app/eas.json",
    ".github/workflows/pr-validation.yml",
    ".github/workflows/deploy-dev.yml",
    ".github/workflows/promote-qa.yml",
    ".github/workflows/deploy-prod.yml",
    "playwright.config.ts",
    "scripts/testing/ensure_e2e_admin.py",
    "scripts/testing/generate_e2e_report.py",
)
REQUIRED_KEYS = (
    "DATABASE_URL",
    "REDIS_URL",
    "JWT_SECRET_KEY",
    "AES_SECRET_KEY",
    "CORS_ORIGINS",
    "ENABLE_SANDBOX_MODE",
    "EMAIL_PROVIDER",
    "SMTP_HOST",
    "SMTP_PORT",
    "OTP_EXPIRY_MINUTES",
    "S3_ENDPOINT_URL",
)


def ps_quote(value: Path | str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def clean_git_environment(parent: Mapping[str, str] | None = None) -> dict[str, str]:
    """Keep repository/config redirection out of each disposable child process."""
    source = os.environ if parent is None else parent
    return {
        name: value
        for name, value in source.items()
        if not name.upper().startswith("GIT_")
    }


@unittest.skipUnless(SHELL and shutil.which("git"), "PowerShell and Git are required")
class InfrastructureValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(
            prefix="infrastructure-validation-"
        )
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.root = self.directory / "repository with spaces"
        self.root.mkdir()
        self.outside = self.directory / "outside"
        self.outside.mkdir()
        subprocess.run(
            ["git", "init", "-q", str(self.root)],
            env=clean_git_environment(getattr(self, "inherited_environment", None)),
            check=True,
            capture_output=True,
        )
        self.script = self.root / "scripts/validate_infrastructure.ps1"
        self.script.parent.mkdir()
        shutil.copyfile(VALIDATOR, self.script)
        for name in REQUIRED_FILES:
            self.write(name, "fixture")
        self.write(
            ".env.example", "\n".join(name + "=example" for name in REQUIRED_KEYS)
        )
        self.write("docker-compose.yml", "services: {}\n# ${APP_POSTGRES_PASSWORD}\n")
        for name in ("dev", "qa", "prod"):
            self.write(
                f"infrastructure/docker/docker-compose.{name}.yml", "services: {}\n"
            )
            template = "production" if name == "prod" else name
            self.write(f".env.{template}.example", "APP_POSTGRES_PASSWORD=example\n")
        self.report = self.directory / "evidence.json"
        self.docker_log = self.directory / "docker.jsonl"

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def run_validator(
        self, mode: str = "success"
    ) -> tuple[subprocess.CompletedProcess, dict]:
        bootstrap = r"""
$global:validatorDockerInvocationCount=0
function docker {
    $global:validatorDockerInvocationCount++
    $record=@{arguments=@($args);inherited_password_present=([bool]$env:APP_POSTGRES_PASSWORD)}
    $record | ConvertTo-Json -Depth 4 -Compress | Add-Content -LiteralPath $env:VALIDATOR_DOCKER_LOG -Encoding UTF8
    if ($env:VALIDATOR_MODE -eq 'mutate' -and $global:validatorDockerInvocationCount -eq 1) {
        Add-Content -LiteralPath $env:VALIDATOR_MUTATE_PATH -Value '# changed during validation'
    }
    if ($env:VALIDATOR_MODE -eq 'add-script' -and $global:validatorDockerInvocationCount -eq 1) {
        Set-Content -LiteralPath $env:VALIDATOR_NEW_SCRIPT -Value 'function Broken {'
    }
    if ($env:VALIDATOR_MODE -eq 'failure') {
        Write-Output $env:VALIDATOR_SENTINEL
        $global:LASTEXITCODE=7
    } else { $global:LASTEXITCODE=0 }
}
if ($env:VALIDATOR_MODE -eq 'missing') {
    function Get-Command { param($Name,$ErrorAction) if ($Name -eq 'docker') { return $null }; Microsoft.PowerShell.Core\Get-Command $Name -ErrorAction SilentlyContinue }
}
if ($env:VALIDATOR_MODE -eq 'git-failure') {
    function git { $global:LASTEXITCODE=128 }
}
"""
        bootstrap += (
            f"\n& {ps_quote(self.script)} -ReportPath {ps_quote(self.report)}\n"
        )
        environment = clean_git_environment(
            getattr(self, "inherited_environment", None)
        )
        environment.update(
            {
                "VALIDATOR_MODE": mode,
                "VALIDATOR_DOCKER_LOG": str(self.docker_log),
                "VALIDATOR_SENTINEL": "private-value-must-not-appear",
                "APP_POSTGRES_PASSWORD": "private-value-must-not-appear",
                "VALIDATOR_MUTATE_PATH": str(self.root / "docker-compose.yml"),
                "VALIDATOR_NEW_SCRIPT": str(self.root / "untested-new-script.ps1"),
            }
        )
        command = [
            str(SHELL),
            "-NoProfile",
            "-NonInteractive",
            "-EncodedCommand",
            base64.b64encode(bootstrap.encode("utf-16-le")).decode("ascii"),
        ]
        result = subprocess.run(
            command,
            cwd=self.outside,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=40,
        )
        self.assertTrue(self.report.is_file(), result.stdout + result.stderr)
        return result, json.loads(self.report.read_text(encoding="utf-8-sig"))

    def test_all_scripts_and_explicit_environment_pairs_are_checked_outside_root(
        self,
    ) -> None:
        self.write("additional folder/new-script.ps1", "Write-Output 'fixture'\n")
        result, report = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[:300])
        self.assertTrue(all(check["status"] == "PASSED" for check in report["checks"]))
        self.assertIn(
            "syntax:additional folder/new-script.ps1",
            [check["name"] for check in report["checks"]],
        )
        records = [
            json.loads(line)
            for line in self.docker_log.read_text(encoding="utf-8-sig").splitlines()
        ]
        self.assertEqual(len(records), 3)
        for record, overlay, template in zip(
            records, ("dev", "qa", "prod"), ("dev", "qa", "production"), strict=True
        ):
            arguments = record["arguments"]
            self.assertEqual(
                arguments[:3], ["compose", "--project-directory", str(self.root)]
            )
            self.assertEqual(arguments[-2:], ["config", "--quiet"])
            self.assertIn(str(self.root / "docker-compose.yml"), arguments)
            self.assertIn(
                str(self.root / f"infrastructure/docker/docker-compose.{overlay}.yml"),
                arguments,
            )
            self.assertIn(str(self.root / f".env.{template}.example"), arguments)
            self.assertFalse(record["inherited_password_present"])
        self.assertEqual(report["provenance"]["repository_root"], str(self.root))
        self.assertNotIn(
            "private-value-must-not-appear", self.report.read_text(encoding="utf-8-sig")
        )

    def test_missing_docker_is_blocked_and_never_reports_overall_success(self) -> None:
        result, report = self.run_validator("missing")
        self.assertEqual(result.returncode, 1)
        compose = [
            check for check in report["checks"] if check["name"].startswith("compose:")
        ]
        self.assertEqual([check["status"] for check in compose], ["BLOCKED"] * 3)
        self.assertFalse(self.docker_log.exists())

    def test_failing_configuration_is_not_passed_and_output_is_withheld(self) -> None:
        result, report = self.run_validator("failure")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                check["name"] == "compose:QA" and check["status"] == "FAILED"
                for check in report["checks"]
            )
        )
        self.assertNotIn(
            "private-value-must-not-appear",
            result.stdout + result.stderr + json.dumps(report),
        )

    def test_new_script_syntax_error_is_detected(self) -> None:
        self.write("additional folder/broken.ps1", "function Broken {\n")
        result, report = self.run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                check["name"] == "syntax:additional folder/broken.ps1"
                and check["status"] == "FAILED"
                for check in report["checks"]
            )
        )

    def test_missing_overlay_blocks_only_that_environment(self) -> None:
        (self.root / "infrastructure/docker/docker-compose.qa.yml").unlink()
        result, report = self.run_validator()
        self.assertEqual(result.returncode, 1)
        compose = {
            check["name"]: check["status"]
            for check in report["checks"]
            if check["name"].startswith("compose:")
        }
        self.assertEqual(
            compose,
            {
                "compose:DEV": "PASSED",
                "compose:QA": "BLOCKED",
                "compose:PROD": "PASSED",
            },
        )

    def test_commented_template_key_does_not_satisfy_presence_check(self) -> None:
        path = self.root / ".env.example"
        path.write_text(
            path.read_text().replace("JWT_SECRET_KEY=", "# JWT_SECRET_KEY=")
        )
        result, report = self.run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                check["name"] == "template-key:JWT_SECRET_KEY"
                and check["status"] == "FAILED"
                for check in report["checks"]
            )
        )

    def test_git_inventory_failure_is_blocked(self) -> None:
        result, report = self.run_validator("git-failure")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                check["name"] == "syntax:inventory" and check["status"] == "BLOCKED"
                for check in report["checks"]
            )
        )

    def test_repeated_input_read_cannot_replace_the_original_hash(self) -> None:
        result, report = self.run_validator("mutate")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                check["name"].startswith("input-stability")
                and check["status"] == "BLOCKED"
                for check in report["checks"]
            )
        )

    def test_new_script_during_validation_does_not_count_as_tested(self) -> None:
        result, report = self.run_validator("add-script")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                check["name"] == "syntax:inventory-stability"
                and check["status"] == "BLOCKED"
                for check in report["checks"]
            )
        )

    def test_child_environment_removes_git_overrides_without_mutating_parent(
        self,
    ) -> None:
        inherited = {
            "PATH": "preserved-path",
            "GIT_DIR": "another-repository",
            "git_index_file": "another-index",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.worktree",
            "GIT_CONFIG_VALUE_0": "",
        }
        original = inherited.copy()
        self.assertEqual(clean_git_environment(inherited), {"PATH": "preserved-path"})
        self.assertEqual(inherited, original)

    def test_hostile_or_incomplete_git_environment_cannot_redirect_fixture(
        self,
    ) -> None:
        process_environment = os.environ.copy()
        protected_paths = (self.root / ".git/config", self.root / ".git/index")
        protected = {
            path: path.read_bytes() if path.exists() else None
            for path in protected_paths
        }
        for incomplete_config in (False, True):
            with self.subTest(incomplete_config=incomplete_config):
                inherited = {
                    **process_environment,
                    "GIT_DIR": str(self.root / ".git"),
                    "GIT_WORK_TREE": str(self.root),
                    "GIT_INDEX_FILE": str(self.root / ".git/index"),
                    "GIT_CONFIG_COUNT": "1",
                    "GIT_CONFIG_KEY_0": "core.worktree",
                    "GIT_CONFIG_VALUE_0": str(self.outside),
                }
                if incomplete_config:
                    inherited.pop("GIT_CONFIG_VALUE_0")
                original = inherited.copy()
                fixture = InfrastructureValidationTests(
                    "test_all_scripts_and_explicit_environment_pairs_are_checked_outside_root"
                )
                fixture.inherited_environment = inherited
                self.addCleanup(fixture.doCleanups)
                fixture.setUp()
                self.assertTrue((fixture.root / ".git").is_dir())
                result, report = fixture.run_validator()
                self.assertEqual(
                    result.returncode, 0, result.stdout + result.stderr[:300]
                )
                self.assertEqual(
                    report["provenance"]["repository_root"], str(fixture.root)
                )
                self.assertTrue(
                    inherited == original, "Parent environment mapping was mutated."
                )
                self.assertTrue(
                    dict(os.environ) == process_environment,
                    "Parent process environment was mutated.",
                )
                for path, content in protected.items():
                    self.assertEqual(
                        path.read_bytes() if path.exists() else None, content
                    )


if __name__ == "__main__":
    unittest.main()
