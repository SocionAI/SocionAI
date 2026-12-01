"""Verify that local bridge failure diagnostics never reveal raw request data."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path


def test_transport_categories_never_include_sensitive_error_text() -> None:
    root = Path(__file__).resolve().parents[3]
    version = (root / ".node-version").read_text(encoding="utf-8").strip()
    node = (
        str(root / ".local/tools" / f"node-v{version}-win-x64/node.exe")
        if os.name == "nt"
        else shutil.which("node")
    )
    assert node, "The selected Node runtime is required."
    module = (root / "tests/e2e/playwright/portal-transport.mts").as_uri()
    script = f"""
import assert from 'node:assert/strict';
import {{transportFailureCategory as category}} from {json.dumps(module)};
const privateText='Authorization: private-test-value Cookie: private-test-cookie';
for(const [message,expected] of [
 ['Timeout 20000ms exceeded','TIMEOUT'],['socket hang up','CONNECTION_RESET'],
 ['ECONNRESET','CONNECTION_RESET'],['ECONNREFUSED','CONNECTION_REFUSED'],
 ['ENOTFOUND','NAME_RESOLUTION'],['EAI_AGAIN','NAME_RESOLUTION'],
 ['Request context disposed','CONTEXT_CLOSED'],['Unexpected failure','UNCLASSIFIED']]) {{
 const result=category(new Error(message+' '+privateText));
 assert.equal(result,expected);assert.equal(result.includes('private-test'),false);
}}
for(const value of [null,undefined,privateText,{{message:privateText}}]) assert.equal(category(value),'UNCLASSIFIED');
"""
    result = subprocess.run(
        [node, "--input-type=module", "-e", script],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, "Transport diagnostics failed their safety cases."
    assert not result.stderr, "Transport diagnostics emitted a runtime warning."
