"""Exercise local wrappers without starting or stopping application services."""

from __future__ import annotations

import json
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
CASES = (
    ("local_setup.ps1", "start", ("-SkipInstall", "-NoBrowser", "-DockerInfra")),
    ("local_stop.ps1", "stop", ("-StopDocker",)),
    ("local_status.ps1", "status", ()),
    ("local_logs.ps1", "logs", ("-Tail",)),
)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell entry points")
@pytest.mark.parametrize("shell", SHELLS)
def test_setup_forwards_an_explicit_configuration_path(shell: str) -> None:
    with tempfile.TemporaryDirectory(prefix="gbs wrapper configuration ") as directory:
        root = Path(directory)
        shutil.copyfile(ROOT / "local_setup.ps1", root / "local_setup.ps1")
        configuration = root / "selected development.env"
        configuration.write_text("ENVIRONMENT=development\n", encoding="utf-8")
        (root / "enterprise.ps1").write_text(
            "param([string]$Action,[string]$Service,[string]$EnvFile)\n"
            "$PSBoundParameters | ConvertTo-Json | "
            "Set-Content -LiteralPath (Join-Path $PSScriptRoot 'observed.json')\nexit 0\n",
            encoding="utf-8",
        )
        completed = subprocess.run(
            [
                shell,
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(root / "local_setup.ps1"),
                "-Service",
                "mail",
                "-EnvFile",
                str(configuration),
            ],
            cwd=ROOT.parent,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        observed = json.loads((root / "observed.json").read_text(encoding="utf-8-sig"))
        assert observed == {
            "Action": "start",
            "Service": "mail",
            "EnvFile": str(configuration),
        }


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell entry points")
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize(("filename", "action", "switches"), CASES)
def test_wrapper_preserves_arguments_and_success_or_failure(
    shell: str, filename: str, action: str, switches: tuple[str, ...]
) -> None:
    with tempfile.TemporaryDirectory(prefix="gbs wrapper ") as directory:
        root = Path(directory)
        shutil.copyfile(ROOT / filename, root / filename)
        fake = root / "enterprise.ps1"
        for expected_exit in (0, 17):
            fake.write_text(
                "param([string]$Action,[string]$Service,[switch]$SkipInstall,"
                "[switch]$NoBrowser,[switch]$DockerInfra,[switch]$StopDocker,"
                "[switch]$Tail)\n"
                "$PSBoundParameters | ConvertTo-Json | "
                "Set-Content -LiteralPath (Join-Path $PSScriptRoot 'observed.json')\n"
                f"exit {expected_exit}\n",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [
                    shell,
                    "-NoProfile",
                    "-NonInteractive",
                    "-File",
                    str(root / filename),
                    "-Service",
                    "web-admin",
                    *switches,
                ],
                cwd=ROOT.parent,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            assert completed.returncode == expected_exit, completed.stderr
            observed = json.loads(
                (root / "observed.json").read_text(encoding="utf-8-sig")
            )
            assert observed["Action"] == action
            assert observed["Service"] == "web-admin"
            for switch in switches:
                assert observed[switch.removeprefix("-")] == {"IsPresent": True}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell entry points")
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize(("filename", "action", "switches"), CASES)
@pytest.mark.parametrize("failure", ["missing-controller", "invalid-service"])
def test_wrapper_returns_failure_before_controller_explicit_exit(
    shell: str, filename: str, action: str, switches: tuple[str, ...], failure: str
) -> None:
    with tempfile.TemporaryDirectory(prefix="gbs wrapper failure ") as directory:
        root = Path(directory)
        shutil.copyfile(ROOT / filename, root / filename)
        if failure == "invalid-service":
            (root / "enterprise.ps1").write_text(
                "[CmdletBinding()]\n"
                "param([string]$Action,[ValidateSet('all','web-admin')][string]$Service,"
                "[switch]$SkipInstall,[switch]$NoBrowser,[switch]$DockerInfra,"
                "[switch]$StopDocker,[switch]$Tail)\n"
                "[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'entered.txt'),'entered')\n"
                "exit 0\n",
                encoding="utf-8",
            )
        completed = subprocess.run(
            [
                shell,
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(root / filename),
                "-Service",
                "invalid-service" if failure == "invalid-service" else "web-admin",
                *switches,
            ],
            cwd=ROOT.parent,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        assert completed.returncode == 1
        assert "could not run" in completed.stderr
        assert "Check the service name" in completed.stderr
        assert str(root) not in completed.stderr
        assert not (root / "entered.txt").exists()
