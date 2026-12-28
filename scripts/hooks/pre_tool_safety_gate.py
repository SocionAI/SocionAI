#!/usr/bin/env python3
"""
Pre-Tool Safety Gate Hook for Antigravity IDE.
Executes before 'write_file' or 'edit_file' tools.

Inspects toolCall arguments on stdin:
1. Rejects access to forbidden secret files (.env, *.pem, *.key, credentials.json).
2. Prevents path traversal outside the workspace directory.
3. Detects accidental inclusion of raw private keys or live API keys.

Outputs JSON decision to stdout:
- {"decision": "allow"}
- {"decision": "deny", "reason": "..."}
"""

import json
import os
import re
import sys

# Files permanently blocked from agent modification
BLOCKED_FILE_PATTERNS = [
    r"(^|[/\\])\.env$",
    r"(^|[/\\])\.env\.(production|staging|local|prod|dev)$",
    r"\.pem$",
    r"\.key$",
    r"\.cert$",
    r"\.pfx$",
    r"id_rsa",
    r"id_ed25519",
    r"credentials\.json$",
    r"token\.json$",
    r"service-account.*\.json$",
    r"(^|[/\\])\.git[/\\]",
]

# Allow-listed exceptions (templates only)
ALLOWED_EXCEPTIONS = [
    ".env.example",
    ".env.test.example",
    "mcp_config.example.json",
]

# Patterns for obvious raw production secrets in content
RAW_SECRET_PATTERNS = [
    (r"-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----", "Raw Private Key Block"),
    (r"AKIA[0-9A-Z]{16}", "AWS Access Key ID"),
    (r"ghp_[A-Za-z0-9_]{36,}", "GitHub Personal Access Token"),
    (r"sk-proj-[A-Za-z0-9_-]{48,}", "Live OpenAI API Key"),
    (r"AIzaSy[A-Za-z0-9_-]{33}", "Live Google API Key"),
]


def evaluate_safety(payload: dict) -> tuple[bool, str]:
    """Evaluates whether the tool call is safe to proceed."""
    tool_call = payload.get("toolCall", {})
    args = tool_call.get("args", {})
    file_path_str = args.get("Path", "")

    if not file_path_str:
        return True, ""

    # Normalize file path
    normalized_path = os.path.normpath(file_path_str)
    basename = os.path.basename(normalized_path)

    # 1. Check Allow-listed exceptions
    for allowed in ALLOWED_EXCEPTIONS:
        if basename == allowed or normalized_path.endswith(allowed):
            return True, ""

    # 2. Check Blocked File Patterns
    for pattern in BLOCKED_FILE_PATTERNS:
        if re.search(pattern, normalized_path, re.IGNORECASE):
            return (
                False,
                f"Modification of protected credential/system file is strictly forbidden: '{normalized_path}'",
            )

    # 3. Check Workspace Boundary (Path Traversal Protection)
    workspace_paths = payload.get("workspacePaths", [])
    cwd = payload.get("cwd", os.getcwd())
    allowed_roots = (
        [os.path.normpath(p) for p in workspace_paths]
        if workspace_paths
        else [os.path.normpath(cwd)]
    )

    abs_target = os.path.abspath(normalized_path)
    is_inside_workspace = any(
        abs_target.lower().startswith(root.lower()) for root in allowed_roots
    )

    if not is_inside_workspace:
        return False, f"Attempted file write outside workspace boundary: '{abs_target}'"

    # 4. Content Inspection for Live Secrets (write_file: Content, edit_file: Replacement)
    content = args.get("Content", "") or args.get("Replacement", "")
    if content and isinstance(content, str):
        for pattern, desc in RAW_SECRET_PATTERNS:
            if re.search(pattern, content):
                return (
                    False,
                    f"Security Policy Violation: Detected unencrypted {desc} in file payload. Use environment variables instead.",
                )

    return True, ""


def main():
    try:
        raw_input = sys.stdin.read().strip()
        if not raw_input:
            # If no input provided, default to allow
            print(json.dumps({"decision": "allow"}))
            return

        payload = json.loads(raw_input)
        is_safe, reason = evaluate_safety(payload)

        if is_safe:
            print(json.dumps({"decision": "allow"}))
        else:
            print(
                json.dumps(
                    {
                        "decision": "deny",
                        "reason": f"[Antigravity Safety Gate] {reason}",
                    }
                )
            )
    except Exception as e:  # noqa: BLE001
        # Fail safe: log to stderr and deny on internal parser error
        sys.stderr.write(f"Safety Gate Error: {e}\n")
        print(
            json.dumps(
                {"decision": "deny", "reason": f"Safety gate internal error: {e}"}
            )
        )
        sys.exit(0)


if __name__ == "__main__":
    main()
