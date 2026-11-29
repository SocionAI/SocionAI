<#
.SYNOPSIS
    Automated Infrastructure & DevOps Verification Test Suite.
.DESCRIPTION
    Validates:
    1. PowerShell scripts syntax (AST parsing).
    2. Docker Compose configuration syntax (docker compose config).
    3. Master environment template consistency (.env.example).
    4. Required directory structures, Dockerfiles, and E2E automation tooling.
#>

$ErrorActionPreference = 'Stop'

Write-Host '=================================================================' -ForegroundColor Cyan
Write-Host '[DevOps Test Suite] Commencing Infrastructure Verification...' -ForegroundColor Cyan
Write-Host '=================================================================' -ForegroundColor Cyan

$allPassed = $true

# 1. PowerShell Script AST Syntax Parsing
Write-Host "`n[Check 1/4] Validating PowerShell Script Syntax (AST Parsing)..." -ForegroundColor Cyan
$psScripts = @(
    'enterprise.ps1',
    'scripts/validate_infrastructure.ps1',
    'scripts/hooks/pre-commit.ps1',
    'scripts/hooks/pre-release-check.ps1'
)

Write-Host "`n[Check 1b/4] Checking Environment Templates & Compose Overlays..." -ForegroundColor Cyan
$envArtifacts = @(
    '.env.dev.example',
    '.env.qa.example',
    '.env.production.example',
    'infrastructure/docker/docker-compose.dev.yml',
    'infrastructure/docker/docker-compose.qa.yml',
    'infrastructure/docker/docker-compose.prod.yml'
)
foreach ($ea in $envArtifacts) {
    if (Test-Path $ea) {
        Write-Host "  [PASS] Env artifact present: $ea" -ForegroundColor Green
    } else {
        Write-Host "  [FAIL] Missing env artifact: $ea" -ForegroundColor Red
        $allPassed = $false
    }
}

foreach ($script in $psScripts) {
    if (Test-Path $script) {
        $errors = $null
        $tokens = $null
        $null = [System.Management.Automation.Language.Parser]::ParseFile(
            (Resolve-Path $script).Path,
            [ref]$tokens,
            [ref]$errors
        )
        if ($errors.Count -eq 0) {
            Write-Host "  [PASS] Syntax valid: $script" -ForegroundColor Green
        } else {
            Write-Host "  [FAIL] Syntax errors in $script`: $($errors.Message -join '; ')" -ForegroundColor Red
            $allPassed = $false
        }
    } else {
        Write-Host "  [FAIL] Missing script: $script" -ForegroundColor Red
        $allPassed = $false
    }
}

# 2. Docker Compose Configuration Validation
Write-Host "`n[Check 2/4] Validating Docker Compose Configuration..." -ForegroundColor Cyan
if (Get-Command docker -ErrorAction SilentlyContinue) {
    $composeValidation = docker compose config --quiet 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host '  [PASS] docker-compose.yml configuration is 100% valid.' -ForegroundColor Green
    } else {
        Write-Host "  [FAIL] Docker Compose validation error: $composeValidation" -ForegroundColor Red
        $allPassed = $false
    }
} else {
    Write-Host '  [NOTICE] Docker CLI not installed or running. Docker syntax check skipped.' -ForegroundColor Yellow
}

# 3. Environment Variable Consistency Check
Write-Host "`n[Check 3/4] Validating Master .env.example Template..." -ForegroundColor Cyan
if (Test-Path '.env.example') {
    $envContent = Get-Content '.env.example' -Raw
    $criticalVars = @(
        'DATABASE_URL',
        'REDIS_URL',
        'JWT_SECRET_KEY',
        'AES_SECRET_KEY',
        'CORS_ORIGINS',
        'ENABLE_SANDBOX_MODE',
        'EMAIL_PROVIDER',
        'SMTP_HOST',
        'SMTP_PORT',
        'OTP_EXPIRY_MINUTES',
        'S3_ENDPOINT_URL'
    )
    foreach ($v in $criticalVars) {
        if ($envContent -match "$v=") {
            Write-Host "  [PASS] Required variable defined: $v" -ForegroundColor Green
        } else {
            Write-Host "  [FAIL] Missing required variable: $v" -ForegroundColor Red
            $allPassed = $false
        }
    }
} else {
    Write-Host '  [FAIL] .env.example missing from repository root!' -ForegroundColor Red
    $allPassed = $false
}

# 4. Multi-Stage Dockerfile & E2E Tooling Validation
Write-Host "`n[Check 4/4] Validating Dockerfiles & E2E Automation Files..." -ForegroundColor Cyan
$requiredFiles = @(
    'infrastructure/docker/Dockerfile.backend',
    'infrastructure/docker/Dockerfile.web-admin',
    'infrastructure/docker/Dockerfile.web-customer',
    'apps/mobile/package.json',
    'apps/mobile/eas.json',
    '.github/workflows/pr-validation.yml',
    '.github/workflows/deploy-dev.yml',
    '.github/workflows/promote-qa.yml',
    '.github/workflows/deploy-prod.yml',
    'playwright.config.ts',
    'scripts/testing/ensure_e2e_admin.py',
    'scripts/testing/generate_e2e_report.py'
)

foreach ($rf in $requiredFiles) {
    if (Test-Path $rf) {
        Write-Host "  [PASS] Verified: $rf" -ForegroundColor Green
    } else {
        Write-Host "  [FAIL] Missing required file: $rf" -ForegroundColor Red
        $allPassed = $false
    }
}

Write-Host "`n=================================================================" -ForegroundColor Cyan
if ($allPassed) {
    Write-Host '[DevOps Test Suite] ALL INFRASTRUCTURE CHECKS PASSED!' -ForegroundColor Green
    Write-Host '=================================================================' -ForegroundColor Cyan
    exit 0
} else {
    Write-Host '[DevOps Test Suite] VERIFICATION FAILED! Please resolve reported errors.' -ForegroundColor Red
    Write-Host '=================================================================' -ForegroundColor Cyan
    exit 1
}
