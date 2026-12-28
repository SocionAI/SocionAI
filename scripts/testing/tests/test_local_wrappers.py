"""Verify root PowerShell CLI consolidation and enterprise.ps1 entry points."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SHELLS = tuple(
    path for name in ("powershell.exe", "pwsh.exe") if (path := shutil.which(name))
)


def test_only_enterprise_ps1_remains_in_repository_root() -> None:
    root_ps1 = sorted(path.name for path in ROOT.glob("*.ps1"))
    assert root_ps1 == ["Deploy-To-GitHub.ps1", "enterprise.ps1", "setup_local.ps1"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell entry points")
@pytest.mark.parametrize("shell", SHELLS)
def test_enterprise_ps1_rejects_invalid_service_before_execution(shell: str) -> None:
    completed = subprocess.run(
        [
            shell,
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(ROOT / "enterprise.ps1"),
            "-Action",
            "status",
            "-Service",
            "invalid-service",
        ],
        cwd=ROOT.parent,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode != 0
    assert "invalid-service" in completed.stderr


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell entry points")
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("action", ("deploy", "rollback"))
def test_enterprise_ps1_fails_closed_on_blocked_remote_actions(
    shell: str, action: str
) -> None:
    completed = subprocess.run(
        [
            shell,
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(ROOT / "enterprise.ps1"),
            "-Action",
            action,
            "-Force",
        ],
        cwd=ROOT.parent,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 1
    assert "BLOCKED" in completed.stdout


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell entry points")
@pytest.mark.parametrize("shell", SHELLS)
def test_enterprise_ps1_rejects_missing_explicit_env_file(shell: str) -> None:
    with tempfile.TemporaryDirectory(prefix="socionai-missing-env-") as directory:
        missing = Path(directory) / "missing.env"
        completed = subprocess.run(
            [
                shell,
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(ROOT / "enterprise.ps1"),
                "-Action",
                "start",
                "-Service",
                "mail",
                "-EnvFile",
                str(missing),
                "-NoBrowser",
            ],
            cwd=ROOT.parent,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert completed.returncode == 1
        assert "does not exist" in completed.stdout
