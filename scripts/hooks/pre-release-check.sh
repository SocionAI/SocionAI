#!/usr/bin/env bash
# ==============================================================================
# Pre-Release & Pre-Merge Comprehensive Quality Gate for POSIX Shell.
# ==============================================================================
set -euo pipefail

echo "================================================================="
echo "🚀 [Pre-Release Quality Gate] Commencing Full Verification..."
echo "================================================================="

OVERALL_PASSED=1

# 1. Architecture & Documentation Verification
echo -e "\n📚 [Check 1/5] Verifying Core Architecture & Governance Documents..."
REQUIRED_DOCS=(
    "AGENTS.md"
    "GEMINI.md"
    "docs/product/PRODUCT_VISION.md"
    "docs/architecture/SAD.md"
    "docs/architecture/TENANT_ARCHITECTURE.md"
    "docs/architecture/MCP_INTEGRATION_PLAN.md"
    "docs/project-management/IMPLEMENTATION_STATUS.md"
)

for doc in "${REQUIRED_DOCS[@]}"; do
    if [ -f "$doc" ]; then
        echo "  ✅ Found required document: $doc"
    else
        echo "  ❌ Missing required document: $doc"
        OVERALL_PASSED=0
    fi
done

# 2. Comprehensive Secret Scanning
echo -e "\n🔒 [Check 2/5] Scanning Tracked Files for Leaked Credentials..."
SECRET_LEAK=0
for file in $(git ls-files | grep -vE "(\.example$|\.md$|^docs/)"); do
    if [ -f "$file" ]; then
        if grep -qE "-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9_]{36,}|sk-proj-[A-Za-z0-9_-]{48,}" "$file"; then
            echo "  ❌ [SECRET LEAK] Leaked credential detected in '$file'!"
            SECRET_LEAK=1
            OVERALL_PASSED=0
        fi
    fi
done
if [ "$SECRET_LEAK" -eq 0 ]; then
    echo "  ✅ Zero raw credentials or secrets detected."
fi

# 3. Python Syntax Verification
echo -e "\n🐍 [Check 3/5] Validating Python Syntax Across Codebase..."
PY_ERRORS=0
for py_file in $(git ls-files "*.py"); do
    if [ -f "$py_file" ]; then
        if ! python3 -m py_compile "$py_file" 2>/dev/null; then
            echo "  ❌ Syntax error in $py_file"
            PY_ERRORS=1
            OVERALL_PASSED=0
        fi
    fi
done
if [ "$PY_ERRORS" -eq 0 ]; then
    echo "  ✅ All Python files passed syntax compilation."
fi

# 4. JSON Schema Verification
echo -e "\n⚙️  [Check 4/5] Validating MCP & Agent Configuration Schemas..."
for json_file in ".agents/mcp_config.example.json" ".agents/hooks.json"; do
    if [ -f "$json_file" ]; then
        if python3 -m json.tool "$json_file" >/dev/null 2>&1; then
            echo "  ✅ Valid JSON schema: $json_file"
        else
            echo "  ❌ Invalid JSON syntax in $json_file"
            OVERALL_PASSED=0
        fi
    fi
done

# 5. Git Working Tree Hygiene
echo -e "\n🧹 [Check 5/5] Checking Git Working Tree Hygiene..."
if [ -n "$(git status --porcelain)" ]; then
    echo "  ⚠️  Notice: Working tree contains uncommitted changes."
else
    echo "  ✅ Clean working tree."
fi

echo "================================================================="
if [ "$OVERALL_PASSED" -eq 1 ]; then
    echo "🎉 [Pre-Release Quality Gate] ALL QUALITY GATES PASSED! Ready for merge/tag."
    exit 0
else
    echo "⛔ [Pre-Release Quality Gate] VERIFICATION FAILED! Please resolve reported errors."
    exit 1
fi
