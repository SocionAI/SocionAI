<#
.SYNOPSIS
    Git Pre-Commit Quality Gate Script for Windows PowerShell.
.DESCRIPTION
    Executes staged file validation before allowing a git commit:
    1. Blocks committing secret files (.env, credentials.json, *.pem, etc.).
    2. Scans staged diffs for high-entropy secrets and API tokens.
    3. Runs syntax validation on staged Python and JSON files.
    4. Runs ruff check if available on host.
#>

$ErrorActionPreference = 'Stop'

Write-Host '[Pre-Commit] Running automated quality and security checks...' -ForegroundColor Cyan

# 1. Identify staged files
$stagedFiles = git diff --cached --name-only --diff-filter=ACM
if (-not $stagedFiles) {
    Write-Host '[Pre-Commit] No staged files to validate.' -ForegroundColor Green
    exit 0
}

$hasErrors = $false

# 2. Check for blocked files
$blockedPatterns = @(
    '^\.env$',
    '^\.env\.',
    '\.pem$',
    '\.key$',
    '\.cert$',
    '\.pfx$',
    'credentials\.json$',
    'token\.json$',
    'service-account.*\.json$',
    '\.agents/mcp_config\.json$'
)

$allowedExceptions = @('.env.example', '.env.test.example', 'mcp_config.example.json')

foreach ($file in $stagedFiles) {
    $basename = Split-Path -Leaf $file
    if ($allowedExceptions -contains $basename) {
        continue
    }
    foreach ($pattern in $blockedPatterns) {
        if ($file -match $pattern) {
            Write-Host "[SECURITY VIOLATION] Attempting to commit forbidden credential file: '$file'" -ForegroundColor Red
            $hasErrors = $true
        }
    }
}

# 3. Secret scanning on staged diff
$stagedDiff = git diff --cached
$secretRegexes = @(
    @{ Pattern = '-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----'; Name = 'Private Key Header' },
    @{ Pattern = 'AKIA[0-9A-Z]{16}'; Name = 'AWS Access Key ID' },
    @{ Pattern = 'ghp_[A-Za-z0-9_]{36,}'; Name = 'GitHub Personal Access Token' },
    @{ Pattern = 'sk-proj-[A-Za-z0-9_-]{48,}'; Name = 'OpenAI API Key' },
    @{ Pattern = 'AIzaSy[A-Za-z0-9_-]{33}'; Name = 'Google API Key' }
)

foreach ($regex in $secretRegexes) {
    if ($stagedDiff -cmatch $regex.Pattern) {
        Write-Host "[SECURITY VIOLATION] Staged changes contain raw $($regex.Name)!" -ForegroundColor Red
        $hasErrors = $true
    }
}

# 4. Targeted Python syntax validation on staged .py files
$stagedPyFiles = $stagedFiles | Where-Object { $_ -like '*.py' }
if ($stagedPyFiles) {
    Write-Host '[Pre-Commit] Validating Python syntax on staged files...' -ForegroundColor Cyan
    foreach ($pyFile in $stagedPyFiles) {
        if (Test-Path $pyFile) {
            $compileProcess = Start-Process -FilePath 'python' -ArgumentList '-m', 'py_compile', "`"$pyFile`"" -NoNewWindow -Wait -PassThru
            if ($compileProcess.ExitCode -ne 0) {
                Write-Host "[SYNTAX ERROR] Python compilation failed for '$pyFile'" -ForegroundColor Red
                $hasErrors = $true
            }
        }
    }

    # Optional fast lint with ruff if available
    $ruffCheck = Get-Command 'ruff' -ErrorAction SilentlyContinue
    if ($ruffCheck) {
        Write-Host '[Pre-Commit] Running ruff lint checks...' -ForegroundColor Cyan
        $ruffResult = ruff check $stagedPyFiles 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Host '[LINT WARNING] Ruff reported issues on staged files:' -ForegroundColor Yellow
            Write-Host $ruffResult
        }
    }
}

# 5. JSON Syntax Validation on staged .json files
$stagedJsonFiles = $stagedFiles | Where-Object { $_ -like '*.json' }
foreach ($jsonFile in $stagedJsonFiles) {
    if (Test-Path $jsonFile) {
        try {
            $null = Get-Content $jsonFile -Raw | ConvertFrom-Json
        } catch {
            Write-Host "[JSON SYNTAX ERROR] Invalid JSON syntax in '$jsonFile': $($_.Exception.Message)" -ForegroundColor Red
            $hasErrors = $true
        }
    }
}

# 6. Optional cSpell check on staged files
$npxCheck = Get-Command 'npx' -ErrorAction SilentlyContinue
if ($npxCheck -and (Test-Path 'cspell.json')) {
    $prevEAP = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $cspellOutput = & npx --yes --quiet cspell lint $stagedFiles --no-progress 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Host '[SPELL WARNING] cSpell detected unknown words on staged files:' -ForegroundColor Yellow
            Write-Host $cspellOutput
            Write-Host 'Tip: Add verified domain words to cspell.json to suppress false positives.' -ForegroundColor Cyan
        }
    } catch {
        # Non-blocking spell check advisory
    } finally {
        $ErrorActionPreference = $prevEAP
    }
}

if ($hasErrors) {
    Write-Host "`n[Pre-Commit] Commit aborted due to quality or security violations." -ForegroundColor Red
    Write-Host 'Resolve the issues above or unstage violating files, then re-commit.' -ForegroundColor Yellow
    exit 1
}

Write-Host '[Pre-Commit] All quality and security checks passed.' -ForegroundColor Green
exit 0
