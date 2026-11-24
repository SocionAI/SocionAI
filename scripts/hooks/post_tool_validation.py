#!/usr/bin/env python3
"""
Post-Tool Targeted Validation Hook for Antigravity IDE.
Executes after 'write_file' or 'edit_file' tools.

Targeted Verification (completes in < 200ms):
1. Runs fast syntax compilation on modified Python files (py_compile).
2. Validates JSON syntax on modified JSON files.
3. Performs targeted secret scanning on the modified file to alert on leaked tokens.
4. Never runs full test suites on single-file edits.

Outputs empty JSON object `{}` to stdout as required by Antigravity specification.
"""

import json
import os
import py_compile
import re
import sys

# High-entropy secret regex patterns for post-modification warning
SECRET_PATTERNS = [
    (r"-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----", "Private Key Header"),
    (r"AKIA[0-9A-Z]{16}", "AWS Access Key"),
    (r"ghp_[A-Za-z0-9_]{36,}", "GitHub Token"),
    (r"sk-proj-[A-Za-z0-9_-]{48,}", "OpenAI API Key"),
    (r"AIzaSy[A-Za-z0-9_-]{33}", "Google API Key"),
    (r"ey[A-Za-z0-9_-]{20,}\.ey[A-Za-z0-9_-]{20,}", "JWT Token"),
]


def validate_file(file_path: str):
    """Executes targeted, lightweight validation on the single modified file."""
    if not os.path.exists(file_path):
        return

    basename = os.path.basename(file_path)

    # 1. Targeted Secret Scan
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            for pattern, secret_type in SECRET_PATTERNS:
                matches = re.findall(pattern, content)
                if (
                    matches
                    and not basename.endswith(".example")
                    and "test" not in basename.lower()
                ):
                    sys.stderr.write(
                        f"\n⚠️  [Post-Tool Security Warning] Potential {secret_type} detected in '{file_path}'! Ensure secrets are not committed.\n"
                    )
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"Post-Tool Secret Scan Warning: {e}\n")

    # 2. Python Targeted Syntax Check
    if file_path.endswith(".py"):
        try:
            py_compile.compile(file_path, doraise=True)
        except py_compile.PyCompileError as e:
            sys.stderr.write(
                f"\n❌ [Post-Tool Python Syntax Error] Syntax error detected in '{file_path}':\n{e}\n"
            )

    # 3. JSON Targeted Syntax Check
    elif file_path.endswith(".json"):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                json.load(f)
        except json.JSONDecodeError as e:
            sys.stderr.write(
                f"\n❌ [Post-Tool JSON Syntax Error] Invalid JSON in '{file_path}':\n{e}\n"
            )


def main():
    try:
        raw_input = sys.stdin.read().strip()
        if raw_input:
            payload = json.loads(raw_input)
            tool_call = payload.get("toolCall", {})
            args = tool_call.get("args", {})
            file_path = args.get("Path", "")

            if file_path:
                validate_file(file_path)
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"Post-Tool Validator Error: {e}\n")
    finally:
        # Antigravity PostToolUse contract strictly expects an empty JSON object: {}
        print(json.dumps({}))


if __name__ == "__main__":
    main()
