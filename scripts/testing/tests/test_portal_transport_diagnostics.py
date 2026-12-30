"""Verify that local bridge failure diagnostics never reveal raw request data."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def test_transport_categories_never_include_sensitive_error_text() -> None:
    root = Path(__file__).resolve().parents[3]
    version = (root / ".node-version").read_text(encoding="utf-8").strip()
    private_node = root / ".local/tools" / f"node-v{version}-win-x64/node.exe"
    node = str(private_node) if private_node.is_file() else shutil.which("node")
    assert node, "The selected Node runtime is required."
    module = (root / "tests/e2e/playwright/portal-transport.mts").as_uri()
    script = f"""
import assert from 'node:assert/strict';
import {{transportFailureCategory as category, isCancelledCreativeRead}} from {json.dumps(module)};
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
assert.equal(isCancelledCreativeRead('GET','/api/v1/creative-studio/templates','net::ERR_ABORTED'),true);
for(const args of [
 ['POST','/api/v1/creative-studio/templates','net::ERR_ABORTED'],
 ['GET','/api/v1/creative-studio/templates','net::ERR_CONNECTION_RESET'],
 ['GET','/api/v1/other','net::ERR_ABORTED'],
]) assert.equal(isCancelledCreativeRead(...args),false);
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
