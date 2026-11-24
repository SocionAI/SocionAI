#!/usr/bin/env python3
"""
Stop Task Completion Guard Hook for Antigravity IDE.
Executes when the Agent execution loop terminates.

Verifications:
1. Prevents infinite loops by respecting continuationActive.
2. Checks git working tree for unencrypted credentials or untracked .env files.
3. Provides informative task completion guidance.

Outputs JSON to stdout:
- {"decision": "continue", "reason": "..."} to keep agent running
- {"decision": "allow"} to permit turn completion
"""

import json
import os
import sys


def check_working_tree() -> list[str]:
    """Checks working tree for forbidden files that shouldn't exist."""
    issues = []
    forbidden_files = [
        ".env",
        ".env.local",
        ".env.production",
        "credentials.json",
        "token.json",
    ]
    for f in forbidden_files:
        if os.path.exists(f):
            issues.append(
                f"Forbidden raw secret file found in working directory: '{f}'"
            )
    return issues


def main():
    try:
        raw_input = sys.stdin.read().strip()
        payload = json.loads(raw_input) if raw_input else {}

        # 1. Prevent recursion: if a previous Stop hook already triggered continuation, allow stop
        if payload.get("continuationActive", False):
            print(json.dumps({"decision": "allow"}))
            return

        # 2. Check for critical working tree security violations
        violations = check_working_tree()
        if violations:
            reason = (
                "Security Guard Alert: "
                + "; ".join(violations)
                + ". Remove or encrypt these files before completing."
            )
            print(json.dumps({"decision": "continue", "reason": reason}))
            return

        # 3. Clean exit
        print(json.dumps({"decision": "allow"}))
    except Exception as e:
        sys.stderr.write(f"Stop Hook Warning: {e}\n")
        # On error, fail open to avoid trapping the user in an unclosable loop
        print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
