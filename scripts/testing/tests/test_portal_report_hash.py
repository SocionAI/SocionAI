"""The portal report hash must work without loading PowerShell utility modules."""

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(
    os.name == "nt" and shutil.which("powershell.exe"), "Windows PowerShell required"
)
class PortalReportHashTests(unittest.TestCase):
    def test_hash_without_utility_module(self) -> None:
        script = r"""
$tokens=$null; $errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($env:HASH_SCRIPT,[ref]$tokens,[ref]$errors)
$fn=$ast.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Get-PortalEvidenceSha256'},$true)
if (-not $fn -or $errors.Count) { exit 1 }
& ([System.Management.Automation.ScriptBlock]::Create($fn.Extent.Text + '; Get-PortalEvidenceSha256 $env:HASH_INPUT'))
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            content = b'{"status":"test"}'
            path.write_bytes(content)
            env = dict(os.environ)
            env.update(
                PSModulePath=str(Path(directory) / "no-modules"),
                HASH_SCRIPT=str(ROOT / "scripts/testing/verify_portal_themes.ps1"),
                HASH_INPUT=str(path),
            )
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=True,
            )
        self.assertEqual(result.stdout.strip(), hashlib.sha256(content).hexdigest())
