# Automated Lifecycle Hooks & Quality Verification Architecture

**Document ID:** `SEC-HOOKS-2026-001`  
**Classification:** Enterprise DevOps & Automated Quality Governance  
**Target Environments:** Google Antigravity IDE, Git CLI, CI/CD Pipeline  
**Specification Compliance:** Antigravity `hooks.json` Lifecycle Standard  

---

## 1. Executive Summary & Quality Strategy

To eliminate regressions, secret leaks, and unverified code modifications without introducing prohibitive developer latency, this repository implements a **5-tier progressive quality and safety pipeline**.

Rather than running heavy full-stack test suites after every single file modification, validation is intelligently tiered:
- **Fast In-Turn Gates (<200ms):** Safety blocklists and targeted syntax checks execute inside the Antigravity agent loop.
- **Pre-Commit Gates (<2s):** Secret scanning, ruff lint checks, and staged file validation execute on `git commit`.
- **Pre-Release Gates:** Comprehensive unit test suites, multi-tenant Row-Level Security isolation tests, TypeScript type checking, and dependency security audits execute before PR merge or release tagging.

---

## 2. The 5 Quality & Safety Gates

```mermaid
flowchart TD
    subgraph AntigravityHooks["Antigravity Lifecycle Hooks (.agents/hooks.json)"]
        G1["Gate 1: Pre-Tool Safety Gate<br/>(PreToolUse on write_file|edit_file)<br/>Blocks editing .env, .pem, keys, or out-of-bounds files"]
        G2["Gate 2: Post-Tool Targeted Validator<br/>(PostToolUse on write_file|edit_file)<br/>Fast secret scan & syntax check on modified file only (<200ms)"]
        G3["Gate 3: Stop Task Completion Guard<br/>(Stop event)<br/>Verifies no uncommitted secrets before agent finishes turn"]
    end

    subgraph GitHooks["Git Developer Hooks (.githooks/)"]
        G4["Gate 4: Pre-Commit Quality Gate<br/>(Git pre-commit)<br/>Secret scan, ruff check/format, staged file validation"]
    end

    subgraph CIRelease["Pre-Merge / Release Quality Gate (scripts/hooks/)"]
        G5["Gate 5: Pre-Release Quality Gate<br/>(pre-release-check.ps1 / .sh)<br/>Full Pytest suite, TypeScript type-check, pnpm audit, docs sync"]
    end

    G1 --> G2 --> G3 --> G4 --> G5
```

### Gate 1: Pre-Tool Safety Gate (`PreToolUse`)
- **Trigger:** Before `write_file` or `edit_file` tools execute.
- **Script:** [`scripts/hooks/pre_tool_safety_gate.py`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/pre_tool_safety_gate.py)
- **Protocol:** Receives tool arguments via stdin JSON.
- **Safety Checks:**
  1. **Forbidden Files:** Hard-blocks write access to `.env`, `.env.production`, `*.pem`, `*.key`, `*.cert`, `credentials.json`, `token.json`, and `.git/*`.
  2. **Path Sandboxing:** Guarantees writes cannot escape the workspace directory (`d:\scratch\Social_Media_Tool`).
  3. **Live Secret Injection:** Detects raw private keys or live API keys pasted into file contents.
- **Result:** Returns `{"decision": "allow"}` or `{"decision": "deny", "reason": "..."}`.

### Gate 2: Post-Tool Targeted Validator (`PostToolUse`)
- **Trigger:** After `write_file` or `edit_file` tools complete.
- **Script:** [`scripts/hooks/post_tool_validation.py`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/post_tool_validation.py)
- **Protocol:** Receives completed tool information via stdin JSON.
- **Fast Targeted Checks (<200ms):**
  1. **Secret Scanning:** Evaluates the modified file for leaked API key patterns (OpenAI, AWS, Google, GitHub).
  2. **Python Syntax Compilation:** Runs `python -m py_compile <path>` on modified `.py` files.
  3. **JSON Syntax Check:** Validates parse tree on modified `.json` files.
- **Result:** Emits warnings to stderr if syntax or secrets are detected; outputs `{}` to stdout.

### Gate 3: Stop Task Completion Guard (`Stop`)
- **Trigger:** When the agent completes an execution loop.
- **Script:** [`scripts/hooks/stop_task_completion_check.py`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/stop_task_completion_check.py)
- **Checks:**
  1. Respects `continuationActive` to prevent recursive re-entry loops.
  2. Inspects working tree for forbidden raw credentials accidentally dropped in scratch folders.
- **Result:** Returns `{"decision": "allow"}` or `{"decision": "continue", "reason": "..."}`.

### Gate 4: Pre-Commit Quality Gate (Git Hook)
- **Trigger:** On `git commit`.
- **Scripts:** [`scripts/hooks/pre-commit.ps1`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/pre-commit.ps1) (PowerShell) and [`scripts/hooks/pre-commit.sh`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/pre-commit.sh) (Bash).
- **Checks on Staged Files Only:**
  1. Blocks staging credential files (`.env`, `mcp_config.json`, `*.key`).
  2. Scans staged diffs for private keys, AWS tokens, and API credentials.
  3. Validates Python syntax on staged `.py` files.
  4. Runs `ruff check` on staged files if ruff is present.
- **Result:** Halts commit (`exit 1`) if violations exist.

### Gate 5: Pre-Release Quality Gate
- **Trigger:** Prior to PR merge, deployment, or release tagging.
- **Scripts:** [`scripts/hooks/pre-release-check.ps1`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/pre-release-check.ps1) and [`scripts/hooks/pre-release-check.sh`](file:///d:/scratch/Social_Media_Tool/scripts/hooks/pre-release-check.sh).
- **Comprehensive Verifications:**
  1. Verifies presence and integrity of all governance and architecture specifications.
  2. Full-repository secret scan across all tracked files.
  3. Full Python syntax compilation across the entire codebase.
  4. MCP configuration and hooks schema validation.
  5. Git working tree cleanliness.

---

## 3. Installation & Activation Instructions

### 3.1 Antigravity IDE Lifecycle Hooks
The lifecycle hooks are automatically discovered and loaded from [`.agents/hooks.json`](file:///d:/scratch/Social_Media_Tool/.agents/hooks.json) when Antigravity IDE starts or reloads a session. No manual shell configuration is required.

### 3.2 Git Pre-Commit Hook Activation
To enable the pre-commit hook in your local Git repository:

**In Windows PowerShell:**
```powershell
git config core.hooksPath .githooks
```

**In POSIX Bash (Linux / macOS):**
```bash
git config core.hooksPath .githooks
chmod +x .githooks/pre-commit scripts/hooks/*.sh
```

---

## 4. Verification & Testing Runbook

### Test 1: Verify Antigravity Hooks JSON Schema
```powershell
node -e "JSON.parse(require('fs').readFileSync('.agents/hooks.json'))"
```

### Test 2: Test Pre-Tool Safety Gate (Allowed vs Blocked)
Test with an allowed file:
```powershell
'{"toolCall": {"args": {"Path": "apps/backend/app/main.py"}}}' | python scripts/hooks/pre_tool_safety_gate.py
# Expected output: {"decision": "allow"}
```

Test with a blocked credential file:
```powershell
'{"toolCall": {"args": {"Path": ".env"}}}' | python scripts/hooks/pre_tool_safety_gate.py
# Expected output: {"decision": "deny", "reason": "...forbidden: '.env'"}
```

### Test 3: Test Post-Tool Validator
```powershell
'{"toolCall": {"args": {"Path": "scripts/hooks/pre_tool_safety_gate.py"}}}' | python scripts/hooks/post_tool_validation.py
# Expected output: {}
```

### Test 4: Run Git Pre-Commit Quality Gate
```powershell
powershell -ExecutionPolicy Bypass -File scripts/hooks/pre-commit.ps1
```

### Test 5: Run Full Pre-Release Verification
```powershell
powershell -ExecutionPolicy Bypass -File scripts/hooks/pre-release-check.ps1
```

---

## 5. Non-Destructive Safety Rules

1. **Zero Automated Production Mutations:** No hook automatically drops tables, truncates databases, or triggers remote deployments.
2. **Zero Automated Publishing:** Hooks never interact with external social media APIs (Meta, Google Business Profile, X, LinkedIn).
3. **Fail-Safe Protocol:** If an internal hook error occurs during evaluation, it logs diagnostic errors to stderr without crashing the agent environment.
