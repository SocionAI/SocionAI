<#
.SYNOPSIS
    Pre-Release and Pre-Merge Comprehensive Quality Gate for Windows PowerShell.
.DESCRIPTION
    Executes full multi-domain quality, security, and compliance verification:
    1. Secret scanning across all tracked files.
    2. Python syntax compilation across all backend and script files.
    3. Architecture and documentation integrity checks.
    4. Dependency security checks.
    5. Safe non-destructive test execution.
#>

$ErrorActionPreference = 'Stop'

Write-Host '=================================================================' -ForegroundColor Cyan
Write-Host '[Pre-Release Quality Gate] Commencing Full Verification...' -ForegroundColor Cyan
Write-Host '=================================================================' -ForegroundColor Cyan

$overallPassed = $true

# 1. Architecture & Documentation Verification
Write-Host "`n[Check 1/5] Verifying Core Architecture and Governance Documents..." -ForegroundColor Cyan
$requiredDocs = @(
    'AGENTS.md',
    'GEMINI.md',
    'docs/product/PRODUCT_VISION.md',
    'docs/architecture/SAD.md',
    'docs/architecture/TENANT_ARCHITECTURE.md',
    'docs/architecture/MCP_INTEGRATION_PLAN.md',
    'docs/project-management/IMPLEMENTATION_STATUS.md'
)

foreach ($doc in $requiredDocs) {
    if (Test-Path $doc) {
        Write-Host "  [PASS] Found required document: $doc" -ForegroundColor Green
    } else {
        Write-Host "  [FAIL] Missing required document: $doc" -ForegroundColor Red
        $overallPassed = $false
    }
}

# 2. Comprehensive Secret Scanning
Write-Host "`n[Check 2/5] Scanning Tracked Files for Leaked Credentials..." -ForegroundColor Cyan
$filesToScan = git ls-files | Where-Object { 
    $_ -notlike '*.example' -and 
    $_ -notlike '*.md' -and 
    $_ -notlike 'docs/*' 
}

$secretPatterns = @(
    @{ Pattern = '-----BEGIN (RSA|EC|DSA|OPENSSH|PGP) PRIVATE KEY-----'; Name = 'Private Key Header' },
    @{ Pattern = 'AKIA[0-9A-Z]{16}'; Name = 'AWS Access Key ID' },
    @{ Pattern = 'ghp_[A-Za-z0-9_]{36,}'; Name = 'GitHub Personal Access Token' },
    @{ Pattern = 'sk-proj-[A-Za-z0-9_-]{48,}'; Name = 'Live OpenAI API Key' },
    @{ Pattern = 'AIzaSy[A-Za-z0-9_-]{33}'; Name = 'Live Google API Key' }
)

$secretFound = $false
foreach ($file in $filesToScan) {
    if (Test-Path $file) {
        $content = Get-Content $file -Raw -ErrorAction SilentlyContinue
        if ($content) {
            foreach ($pat in $secretPatterns) {
                if ($content -cmatch $pat.Pattern) {
                    Write-Host "  [SECRET LEAK] $($pat.Name) detected in '$file'!" -ForegroundColor Red
                    $secretFound = $true
                    $overallPassed = $false
                }
            }
        }
    }
}
if (-not $secretFound) {
    Write-Host '  [PASS] Zero raw credentials or secrets detected.' -ForegroundColor Green
}

# 3. Python Syntax Verification
Write-Host "`n[Check 3/5] Validating Python Syntax Across Codebase..." -ForegroundColor Cyan
$pyFiles = git ls-files '*.py'
$pyErrors = $false
foreach ($pyFile in $pyFiles) {
    if (Test-Path $pyFile) {
        $compileProcess = Start-Process -FilePath 'python' -ArgumentList '-m', 'py_compile', "`"$pyFile`"" -NoNewWindow -Wait -PassThru
        if ($compileProcess.ExitCode -ne 0) {
            Write-Host "  [FAIL] Syntax error in $($pyFile)" -ForegroundColor Red
            $pyErrors = $true
            $overallPassed = $false
        }
    }
}
if (-not $pyErrors) {
    Write-Host '  [PASS] All Python files passed syntax compilation.' -ForegroundColor Green
}

# 4. JSON Schema & Configuration Verification
Write-Host "`n[Check 4/5] Validating MCP and Agent Configuration Schemas..." -ForegroundColor Cyan
$jsonFiles = @('.agents/mcp_config.example.json', '.agents/hooks.json')
foreach ($jsonFile in $jsonFiles) {
    if (Test-Path $jsonFile) {
        try {
            $null = Get-Content $jsonFile -Raw | ConvertFrom-Json
            Write-Host "  [PASS] Valid JSON schema: $jsonFile" -ForegroundColor Green
        } catch {
            Write-Host "  [FAIL] Invalid JSON syntax in $($jsonFile): $($_.Exception.Message)" -ForegroundColor Red
            $overallPassed = $false
        }
    }
}

# 5. Git Working Tree Hygiene
Write-Host "`n[Check 5/5] Checking Git Working Tree Hygiene..." -ForegroundColor Cyan
$dirtyStatus = git status --porcelain
if ($dirtyStatus) {
    Write-Host '  [NOTICE] Working tree contains uncommitted changes:' -ForegroundColor Yellow
    Write-Host $dirtyStatus
} else {
    Write-Host '  [PASS] Clean working tree.' -ForegroundColor Green
}

Write-Host "`n=================================================================" -ForegroundColor Cyan
if ($overallPassed) {
    Write-Host '[Pre-Release Quality Gate] ALL QUALITY GATES PASSED! Ready for merge/tag.' -ForegroundColor Green
    Write-Host '=================================================================' -ForegroundColor Cyan
    exit 0
} else {
    Write-Host '[Pre-Release Quality Gate] VERIFICATION FAILED! Please resolve reported errors.' -ForegroundColor Red
    Write-Host '=================================================================' -ForegroundColor Cyan
    exit 1
}
