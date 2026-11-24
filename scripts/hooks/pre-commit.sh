#!/usr/bin/env bash
# ==============================================================================
# Git Pre-Commit Quality Gate Script for POSIX Shell (Linux / macOS).
# ==============================================================================
set -euo pipefail

echo "🔍 [Pre-Commit] Running automated quality & security checks..."

# 1. Identify staged files
STAGED_FILES=$(git diff --cached --name-only --diff-filter=ACM || true)
if [ -z "$STAGED_FILES" ]; then
    echo "✅ [Pre-Commit] No staged files to validate."
    exit 0
fi

HAS_ERRORS=0

# 2. Check for blocked files
BLOCKED_PATTERNS=(
    "^\.env$"
    "^\.env\."
    "\.pem$"
    "\.key$"
    "\.cert$"
    "\.pfx$"
    "credentials\.json$"
    "token\.json$"
    "service-account.*\.json$"
    "\.agents/mcp_config\.json$"
)

for file in $STAGED_FILES; do
    basename_file=$(basename "$file")
    if [[ "$basename_file" == ".env.example" || "$basename_file" == ".env.test.example" || "$basename_file" == "mcp_config.example.json" ]]; then
        continue
    fi
    for pattern in "${BLOCKED_PATTERNS[@]}"; do
        if echo "$file" | grep -qE "$pattern"; then
            echo "❌ [SECURITY VIOLATION] Attempting to commit forbidden credential file: '$file'"
            HAS_ERRORS=1
        fi
    done
done

# 3. Secret scanning on staged diff
STAGED_DIFF=$(git diff --cached)
if echo "$STAGED_DIFF" | grep -qE "-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----"; then
    echo "❌ [SECURITY VIOLATION] Staged changes contain raw Private Key Header!"
    HAS_ERRORS=1
fi
if echo "$STAGED_DIFF" | grep -qE "AKIA[0-9A-Z]{16}"; then
    echo "❌ [SECURITY VIOLATION] Staged changes contain raw AWS Access Key ID!"
    HAS_ERRORS=1
fi
if echo "$STAGED_DIFF" | grep -qE "ghp_[A-Za-z0-9_]{36,}"; then
    echo "❌ [SECURITY VIOLATION] Staged changes contain raw GitHub Token!"
    HAS_ERRORS=1
fi
if echo "$STAGED_DIFF" | grep -qE "sk-proj-[A-Za-z0-9_-]{48,}"; then
    echo "❌ [SECURITY VIOLATION] Staged changes contain raw OpenAI API Key!"
    HAS_ERRORS=1
fi

# 4. Targeted Python syntax validation on staged .py files
for file in $STAGED_FILES; do
    if [[ "$file" == *.py && -f "$file" ]]; then
        if ! python3 -m py_compile "$file" 2>/dev/null; then
            echo "❌ [SYNTAX ERROR] Python compilation failed for '$file'"
            HAS_ERRORS=1
        fi
    fi
done

if [ "$HAS_ERRORS" -ne 0 ]; then
    echo "⛔ [Pre-Commit] Commit aborted due to quality or security violations."
    exit 1
fi

echo "✅ [Pre-Commit] All quality and security checks passed."
exit 0
