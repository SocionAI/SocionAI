"""Run the actual browser storage allowlist without opening a browser or network."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path


def test_only_owned_loopback_bucket_and_media_methods_are_allowed() -> None:
    root = Path(__file__).resolve().parents[3]
    version = (root / ".node-version").read_text(encoding="utf-8").strip()
    node = (
        str(root / ".local/tools" / f"node-v{version}-win-x64/node.exe")
        if os.name == "nt"
        else shutil.which("node")
    )
    assert node, "The selected Node runtime is required."
    module = (root / "tests/e2e/playwright/portal-storage.mts").as_uri()
    source = f"""
import assert from 'node:assert/strict';
import {{ownedStorageRequest as allowed}} from {json.dumps(module)};
const origin='http://127.0.0.1:50000', bucket='audit-0123456789ab';
const image=new URL('/'+bucket+'/image.png',origin);
for(const method of ['GET','HEAD','PUT','OPTIONS']) assert.equal(allowed(image,method,origin,bucket),true,method);
for(const method of ['POST','DELETE','PATCH']) assert.equal(allowed(image,method,origin,bucket),false,method);
for(const target of ['http://127.0.0.1:50001','http://localhost:50000','https://example.test:50000'])
  assert.equal(allowed(new URL('/'+bucket+'/image.png',target),'GET',origin,bucket),false,'foreign origin');
for(const invalid of ['http://example.test:50000','http://127.0.0.1:80','http://user:private@127.0.0.1:50000','http://127.0.0.1:50000/path','http://127.0.0.1:50000?mode=other','invalid'])
  assert.equal(allowed(image,'GET',invalid,bucket),false,'invalid configured origin');
for(const location of ['/other/image.png','/'+bucket+'-other/image.png','/api/v1/health'])
  assert.equal(allowed(new URL(location,origin),'GET',origin,bucket),false,'foreign namespace');
assert.equal(allowed(image,'GET',origin,'other-bucket'),false,'unowned bucket');
assert.equal(allowed(new URL('http://user:private@127.0.0.1:50000/'+bucket+'/image.png'),'GET',origin,bucket),false,'request credentials');
console.log('Owned storage origin and namespace checks passed.');
"""
    result = subprocess.run(
        [node, "--input-type=module", "-e", source],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, (
        "The actual storage guard rejected its safety regression cases."
    )
    assert not result.stderr, "The storage guard emitted an unresolved runtime warning."
