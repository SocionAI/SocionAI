<#
.SYNOPSIS
    Enterprise AI Business Growth Platform - Unified Enterprise CLI Orchestrator
.DESCRIPTION
    Unified operational CLI orchestrator for local development, testing, and validation.
    Supports Windows PowerShell 5.1 and PowerShell 7+.

    Local Development Actions:
      start    - Verify deps, start infra/apps, run migrations, show dashboard
      stop     - Gracefully terminate tracked local process trees (& optional Docker)
      status   - Inspect listening ports, HTTP health probes, Celery & Docker state
      logs     - Inspect or live-tail local service logs (with Docker fallback)
      restart  - Stop and restart local development services
      infra    - Start backing infrastructure only (PostgreSQL 16, Redis 7, Silo S3)
      migrate  - Run Alembic database migrations (upgrade head)
      clean    - Stop local processes and remove runtime state / cache folders

    Quality & E2E Testing Actions:
      validate - Run infrastructure, syntax, Docker Compose, and env validations
      test     - Run backend unit/integration suite, ruff, pnpm lint/type-check, cSpell
      e2e      - Run full-stack Backend + Frontend E2E suites and build HTML report

    Production VPS Deployment Actions:
      deploy   - BLOCKED until approved artifact delivery and verification exist
      backup   - Create UTF-8 PostgreSQL pg_dump snapshot in backups/
      health   - Verify live HTTP & container readiness across all 7 services
      rollback - BLOCKED until authorized restore execution and evidence exist
#>

[CmdletBinding()]
param (
    [ValidateSet(
        'start', 'stop', 'status', 'logs', 'restart', 'infra', 'migrate', 'seed',
        'test', 'backend-test', 'frontend-test', 'integration-test', 'e2e',
        'clean', 'validate', 'env-validate', 'deploy', 'backup', 'restore', 'health', 'rollback',
        'menu', 'audit', 'report', 'release-report', 'openbrowser', 'build', 'documentation', 'ui-test'
    )]
    [string]$Action = 'menu',

    [ValidateSet('all', 'db', 'redis', 'minio', 'mail', 'backend', 'worker', 'beat', 'web-admin', 'web-customer', 'partner-portal')]
    [string]$Service = 'all',

    [switch]$DockerInfra,
    [switch]$DockerAll,
    [switch]$StopDocker,
    [switch]$SkipInstall,
    [switch]$SkipBackup,
    [switch]$NoBrowser,
    [switch]$OpenBrowser,
    [switch]$Tail,
    [switch]$Force,
    [ValidateSet('local', 'dev', 'qa', 'prod')]
    [string]$TargetEnv = 'local',
    [string]$BackupFile = '',
    [string]$EnvFile = '',
    [switch]$NonInteractive,
    [string[]]$Suite = @(),
    [string]$PythonExecutable = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$InvocationParameters = @{} + $PSBoundParameters
$InvocationId = [Guid]::NewGuid().ToString()

$Root = $PSScriptRoot
$RunDir = Join-Path $Root '.local\run'
$LogsDir = Join-Path $Root 'logs'
$BackupDir = Join-Path $Root 'backups'
$VenvDir = Join-Path $Root '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$preferredPython = Join-Path $Root '.local\venv-latest\Scripts\python.exe'
if (Test-Path -LiteralPath $preferredPython) {
    $VenvPython = $preferredPython
    $VenvDir = Split-Path (Split-Path $VenvPython -Parent) -Parent
}
$previousNodePath = $env:PATH
$previousPnpmManagerPolicy = $env:PNPM_CONFIG_PM_ON_FAIL
$env:PNPM_CONFIG_PM_ON_FAIL = 'ignore'
$nodeVersion = (Get-Content -LiteralPath (Join-Path $Root '.node-version') -Raw).Trim()
$privateNodeDirectory = Join-Path $Root ".local\tools\node-v$nodeVersion-win-x64"
if (Test-Path -LiteralPath (Join-Path $privateNodeDirectory 'node.exe')) {
    $env:PATH = $privateNodeDirectory + [IO.Path]::PathSeparator + $env:PATH
}
$AlembicIni = Join-Path $Root 'apps\backend\alembic.ini'
$BackendDir = Join-Path $Root 'apps\backend'
if ($PythonExecutable) {
    $VenvPython = (Resolve-Path -LiteralPath $PythonExecutable).Path
    $VenvDir = Split-Path (Split-Path $VenvPython -Parent) -Parent
}
. (Join-Path $Root 'scripts\operations\Enterprise.Operations.ps1')
$privatePnpmPath = Get-SelectedPnpmPath
if (Test-Path -LiteralPath $privatePnpmPath -PathType Leaf) {
    $env:PATH = (Split-Path $privatePnpmPath -Parent) + [IO.Path]::PathSeparator + $env:PATH
}

function Ensure-Directory([string]$Path) {
    if (-not (Test-Path $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Invoke-External {
    param (
        [Parameter(Mandatory)][string]$Executable,
        [string[]]$Arguments = @(),
        [switch]$Quiet,
        [switch]$AllowFailure
    )
    if ($Executable -eq 'pnpm') {
        $null = Test-SelectedPnpmVersion
        $Executable = Get-SelectedPnpmPath
    }
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        if ($Quiet) {
            $output = & $Executable @Arguments 2>&1
            $exitCode = $LASTEXITCODE
            if (-not $AllowFailure -and $exitCode -ne 0) {
                $detail = ($output | Out-String).Trim()
                throw "Command '$Executable $($Arguments -join ' ')' exited with code $exitCode. $detail"
            }
            return @{ ExitCode = $exitCode; Output = $output }
        } else {
            & $Executable @Arguments
            $exitCode = $LASTEXITCODE
            if (-not $AllowFailure -and $exitCode -ne 0) {
                throw "Command '$Executable $($Arguments -join ' ')' exited with code $exitCode."
            }
            return @{ ExitCode = $exitCode; Output = @() }
        }
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

function Resolve-EnvFilePath {
    param([switch]$ProductionPreferred)
    if ($EnvFile) {
        if (-not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) { throw 'The specified environment file does not exist.' }
        return (Resolve-Path -LiteralPath $EnvFile).Path
    }
    $name = if ($ProductionPreferred -or $TargetEnv -eq 'prod') { '.env.production' }
        elseif ($TargetEnv -eq 'qa') { '.env.qa' }
        elseif ($TargetEnv -eq 'dev') { '.env.dev' } else { '.env' }
    $candidate = Join-Path $Root $name
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    if ($TargetEnv -ne 'local' -or $ProductionPreferred) { throw "Required environment file $name is missing; fallback is forbidden." }
    return ''
}

function Read-EnvMap([string]$Path) {
    $map = @{}
    if (-not $Path -or -not (Test-Path $Path)) {
        return $map
    }
    foreach ($line in (Get-Content $Path)) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#')) { continue }
        $idx = $trimmed.IndexOf('=')
        if ($idx -gt 0) {
            $key = $trimmed.Substring(0, $idx).Trim()
            $val = $trimmed.Substring($idx + 1).Trim().Trim('"').Trim("'")
            $map[$key] = $val
        }
    }
    return $map
}

function Get-ComposeBaseArgs {
    param ([switch]$ProductionPreferred)
    $composeArgs = @('compose', '--progress', 'plain', '--ansi', 'never', '-f', (Join-Path $Root 'docker-compose.yml'))
    $overlayName = $null
    if ($TargetEnv -eq 'prod' -or $ProductionPreferred) {
        $overlayName = 'docker-compose.prod.yml'
    } elseif ($TargetEnv -eq 'qa') {
        $overlayName = 'docker-compose.qa.yml'
    } elseif ($TargetEnv -eq 'dev') {
        $overlayName = 'docker-compose.dev.yml'
    }
    if ($overlayName) {
        $overlayPath = Join-Path $Root ("infrastructure\docker\$overlayName")
        if (Test-Path $overlayPath) {
            $composeArgs += @('-f', $overlayPath)
        }
    }
    $resolved = Resolve-EnvFilePath -ProductionPreferred:$ProductionPreferred
    if ($resolved) {
        $composeArgs += @('--env-file', $resolved)
    }
    return $composeArgs
}

function Test-DockerAvailable {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        return $false
    }
    $res = Invoke-External -Executable 'docker' -Arguments @('info', '--format', '{{.ServerVersion}}') -Quiet -AllowFailure
    return ($res.ExitCode -eq 0)
}

function Test-PortInUse([int]$Port) {
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($conn) {
            $procId = [int]$conn[0].OwningProcess
            $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
            return @{
                Occupied    = $true
                ProcessId   = $procId
                ProcessName = if ($proc) { $proc.ProcessName } else { 'unknown' }
                Port        = $Port
            }
        }
    } catch {
        # Fallback ignored when Get-NetTCPConnection is restricted
    }
    return @{ Occupied = $false; ProcessId = $null; ProcessName = $null; Port = $Port }
}

function Show-Banner([string]$Subtitle) {
    Write-Host ''
    Write-Host '  ===================================================================' -ForegroundColor Cyan
    Write-Host "  |  SocionAI ENTERPRISE PLATFORM - $Subtitle" -ForegroundColor White
    Write-Host '  |  Architecture: Multi-Tenancy Architecture (Enterprise + Multi-Tenant + Sandbox)   |' -ForegroundColor DarkGray
    Write-Host '  ===================================================================' -ForegroundColor Cyan
    Write-Host ''
}

function Get-EnvironmentCatalog {
    $definitions = @(
        @{ Name = 'DEV'; File = '.env.dev.example'; Overlay = 'infrastructure/docker/docker-compose.dev.yml'; Credentials = 'Seeded DEV roles + local .env' },
        @{ Name = 'QA'; File = '.env.qa.example'; Overlay = 'infrastructure/docker/docker-compose.qa.yml'; Credentials = 'QA Secret Manager / isolated .env.qa' },
        @{ Name = 'PROD'; File = '.env.production.example'; Overlay = 'infrastructure/docker/docker-compose.prod.yml'; Credentials = 'PROD Vault / KMS Secret Manager' }
    )
    $rows = @()
    foreach ($def in $definitions) {
        $path = Join-Path $Root $def.File
        $map = if (Test-Path -LiteralPath $path -PathType Leaf) { Read-EnvMap $path } else { @{} }
        $rows += [pscustomobject]@{
            Name          = $def.Name
            EnvFile       = $def.File
            Overlay       = $def.Overlay
            Environment   = if ($map.ContainsKey('ENVIRONMENT')) { $map['ENVIRONMENT'] } else { $def.Name.ToLowerInvariant() }
            Sandbox       = if ($map.ContainsKey('ENABLE_SANDBOX_MODE')) { $map['ENABLE_SANDBOX_MODE'] } else { 'unknown' }
            AdminUrl      = if ($map.ContainsKey('NEXT_PUBLIC_ADMIN_URL') -and $map['NEXT_PUBLIC_ADMIN_URL']) { $map['NEXT_PUBLIC_ADMIN_URL'] } else { 'not configured' }
            CustomerUrl   = if ($map.ContainsKey('NEXT_PUBLIC_CUSTOMER_URL') -and $map['NEXT_PUBLIC_CUSTOMER_URL']) { $map['NEXT_PUBLIC_CUSTOMER_URL'] } else { 'not configured' }
            ApiUrl        = if ($map.ContainsKey('NEXT_PUBLIC_API_URL') -and $map['NEXT_PUBLIC_API_URL']) { $map['NEXT_PUBLIC_API_URL'] } else { 'not configured' }
            MailUrl       = if ($map.ContainsKey('MAILPIT_WEB_URL') -and $map['MAILPIT_WEB_URL']) { $map['MAILPIT_WEB_URL'] } else { 'disabled (SMTP relay)' }
            S3Endpoint    = if ($map.ContainsKey('S3_ENDPOINT_URL') -and $map['S3_ENDPOINT_URL']) { $map['S3_ENDPOINT_URL'] } else { 'not configured' }
            Database      = if ($map.ContainsKey('POSTGRES_DB') -and $map['POSTGRES_DB']) { $map['POSTGRES_DB'] } else { 'not configured' }
            EmailProvider = if ($map.ContainsKey('EMAIL_PROVIDER') -and $map['EMAIL_PROVIDER']) { $map['EMAIL_PROVIDER'] } else { 'smtp' }
            Credentials   = $def.Credentials
        }
    }
    return $rows
}

function Get-SeededDevRoles {
    $seedPath = Join-Path $Root 'scripts\seed_default_accounts.py'
    if (-not (Test-Path -LiteralPath $seedPath -PathType Leaf)) {
        return @()
    }
    $pythonExe = if (Test-Path -LiteralPath $VenvPython -PathType Leaf) { $VenvPython } elseif (Get-Command py -ErrorAction SilentlyContinue) { 'py' } elseif (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { '' }
    if (-not $pythonExe) { return @() }
    $script = @'
import ast, json, sys
from pathlib import Path
tree = ast.parse(Path(sys.argv[2]).read_text(encoding='utf-8'))
org_names = {
    'admin': 'SocionAI Platform Administration (ENTERPRISE)',
    'retail': 'SocionAI Demo Retail Group (STANDARD)',
    'agency': 'SocionAI Partner Agency (AGENCY)',
}
roles = []
for node in tree.body:
    target_name = None
    value_node = None
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        target_name = node.targets[0].id
        value_node = node.value
    elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        target_name = node.target.id
        value_node = node.value
    if target_name == 'DEFAULT_ROLES' and isinstance(value_node, ast.List):
        for entry in value_node.elts:
            if not isinstance(entry, ast.Dict):
                continue
            item = {
                k.value: v.value
                for k, v in zip(entry.keys, entry.values)
                if isinstance(k, ast.Constant) and isinstance(v, ast.Constant)
            }
            roles.append({
                'portal': item.get('portal', ''),
                'role': item.get('role', ''),
                'organization': org_names.get(item.get('org_key', ''), ''),
                'email': item.get('email', ''),
                'password': item.get('password', ''),
            })
        break
print(json.dumps(roles))
'@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script))
    $pythonPrefix = if ($pythonExe -eq 'py') { @('-3') } else { @() }
    $invokeArgs = @($pythonPrefix) + @('-c', 'import base64,sys;exec(base64.b64decode(sys.argv[1]).decode())', $encoded, $seedPath)
    $res = Invoke-External -Executable $pythonExe -Arguments $invokeArgs -Quiet -AllowFailure
    if ($res.ExitCode -ne 0 -or -not $res.Output) { return @() }
    try {
        $parsed = ($res.Output | Out-String) | ConvertFrom-Json
        return @($parsed)
    } catch { return @() }
}

function Show-Dashboard {
    $activeEnvPath = if ($env:SOCIONAI_ENV_FILE) { $env:SOCIONAI_ENV_FILE } else { try { Resolve-EnvFilePath } catch { '' } }
    $activeMap = if ($activeEnvPath) { Read-EnvMap $activeEnvPath } else { @{} }
    $activeEnvironment = if ($activeMap.ContainsKey('ENVIRONMENT')) { $activeMap['ENVIRONMENT'] } elseif ($env:ENVIRONMENT) { $env:ENVIRONMENT } else { 'development' }
    $activeChannel = if ($activeMap.ContainsKey('RELEASE_CHANNEL')) { $activeMap['RELEASE_CHANNEL'] } else { $TargetEnv }
    $sandboxMode = if ($activeMap.ContainsKey('ENABLE_SANDBOX_MODE')) { $activeMap['ENABLE_SANDBOX_MODE'] } else { 'true' }
    $debugMode = if ($activeMap.ContainsKey('DEBUG')) { $activeMap['DEBUG'] } else { 'true' }
    $emailProvider = if ($activeMap.ContainsKey('EMAIL_PROVIDER')) { $activeMap['EMAIL_PROVIDER'] } else { 'local_capture' }
    $pgDb = if ($activeMap.ContainsKey('POSTGRES_DB')) { $activeMap['POSTGRES_DB'] } else { 'marketing_platform' }
    $appPgUser = if ($activeMap.ContainsKey('APP_POSTGRES_USER')) { $activeMap['APP_POSTGRES_USER'] } else { 'socionai_app' }
    $migratorUser = if ($activeMap.ContainsKey('POSTGRES_USER')) { $activeMap['POSTGRES_USER'] } else { 'postgres' }
    $s3Bucket = if ($activeMap.ContainsKey('S3_BUCKET_NAME')) { $activeMap['S3_BUCKET_NAME'] } else { 'marketing-platform-media' }
    $runtimeMode = if ($DockerAll) {
        'Docker Compose Full Stack (-DockerAll)'
    } elseif ($DockerInfra) {
        'Native Apps + Docker Backing Infra (-DockerInfra)'
    } elseif (Get-DockerServiceContainerState -ServiceName 'backend') {
        'Docker Compose Full Stack (running)'
    } else {
        'Native Local Stack'
    }
    $secretStatus = @('APP_POSTGRES_PASSWORD', 'POSTGRES_PASSWORD', 'REDIS_PASSWORD', 'JWT_SECRET_KEY', 'AES_SECRET_KEY') | ForEach-Object {
        if ($activeMap.ContainsKey($_) -and $activeMap[$_]) { "$_=configured" } else { "$_=unset" }
    }

    Write-Host ''
    Write-Host '  ACTIVE ENVIRONMENT CONFIGURATION:' -ForegroundColor Cyan
    Write-Host ("    Mode:            {0}" -f $runtimeMode)
    Write-Host ("    Target / Tier:   {0} (ENVIRONMENT={1}, RELEASE_CHANNEL={2})" -f $TargetEnv.ToUpperInvariant(), $activeEnvironment, $activeChannel)
    Write-Host ("    Env File:        {0}" -f $(if ($activeEnvPath) { $activeEnvPath } else { 'default (.env not loaded)' }))
    Write-Host ("    Flags:           ENABLE_SANDBOX_MODE={0}, DEBUG={1}, EMAIL_PROVIDER={2}" -f $sandboxMode, $debugMode, $emailProvider)
    Write-Host ("    Database / S3:   DB={0} | AppRole={1} | Migrator={2} | Bucket={3}" -f $pgDb, $appPgUser, $migratorUser, $s3Bucket)
    Write-Host ("    Secrets (masked): {0}" -f ($secretStatus -join ', '))

    Write-Host ''
    Write-Host '  LIVE LOCAL / DEV ENDPOINTS:' -ForegroundColor White
    foreach ($entry in @(Get-SelectedOperationsServices)) {
        $endpoint = if ($entry.Url) { $entry.Url } elseif ($entry.Port) { "localhost:$($entry.Port)" } else { 'owned background process' }
        Write-Host ("    {0,-26} -> {1}" -f $entry.Name, $endpoint)
        if ($entry.Id -eq 'backend') {
            Write-Host ("    {0,-26} -> {1}/docs" -f 'API Swagger UI', $entry.Url)
            Write-Host ("    {0,-26} -> {1}/redoc" -f 'API ReDoc', $entry.Url)
            Write-Host ("    {0,-26} -> {1}/openapi.json" -f 'OpenAPI Schema', $entry.Url)
            Write-Host ("    {0,-26} -> {1}/api/v1/health/ready" -f 'API Health Ready', $entry.Url)
        }
        if ($entry.Id -eq 'minio') {
            Write-Host ("    {0,-26} -> http://localhost:9000 (Bucket: {1})" -f 'S3 Object API', $s3Bucket)
        }
        if ($entry.ContainsKey('AdditionalPorts')) {
            Write-Host ("    {0,-26} -> localhost:{1}" -f 'DEV SMTP Capture', ($entry.AdditionalPorts -join ', '))
        }
    }

    Write-Host ''
    Write-Host '  ENVIRONMENT MATRIX (DEV / QA / PROD URLS & CONFIG):' -ForegroundColor Cyan
    foreach ($envRow in @(Get-EnvironmentCatalog)) {
        Write-Host ("    [{0}] ({1} | {2} | Sandbox={3} | DB={4})" -f $envRow.Name, $envRow.EnvFile, $envRow.Overlay, $envRow.Sandbox, $envRow.Database) -ForegroundColor White
        Write-Host ("      Admin:    {0}" -f $envRow.AdminUrl)
        Write-Host ("      Customer: {0}" -f $envRow.CustomerUrl)
        Write-Host ("      API:      {0}  (Docs: {0}/docs)" -f $envRow.ApiUrl)
        Write-Host ("      Mail:     {0} ({1})" -f $envRow.MailUrl, $envRow.EmailProvider)
        Write-Host ("      Storage:  {0}" -f $envRow.S3Endpoint)
        Write-Host ("      Auth/Env: {0}" -f $envRow.Credentials)
    }

    Write-Host ''
    if ($activeEnvironment -in @('development', 'testing', 'sandbox')) {
        $roles = @(Get-SeededDevRoles)
        Write-Host '  DEV / SANDBOX SEEDED USER ROLES & CREDENTIALS (NON-PRODUCTION ONLY):' -ForegroundColor Yellow
        if ($roles.Count -gt 0) {
            foreach ($role in $roles) {
                Write-Host ("    [{0}] {1} | {2}" -f $role.portal, $role.role, $role.organization)
                Write-Host ("      Email: {0,-32} Password: {1}" -f $role.email, $role.password)
            }
        } else {
            Write-Host '    Seeded role metadata unavailable; inspect scripts/seed_default_accounts.py.'
        }
        Write-Host '    Tip: Run .\enterprise.ps1 -Action seed to provision or refresh these DEV accounts.' -ForegroundColor DarkGray
    } else {
        Write-Host '  USER CREDENTIALS: Seeded DEV demo accounts are disabled outside development/testing/sandbox.' -ForegroundColor Yellow
    }

    Write-Host ''
    Write-Host '  OPERATIONS SHORTCUTS:' -ForegroundColor White
    Write-Host '    Status: .\enterprise.ps1 -Action status | Health: .\enterprise.ps1 -Action health'
    Write-Host '    Logs:   .\enterprise.ps1 -Action logs -Service backend -Tail'
    Write-Host '    Seed:   .\enterprise.ps1 -Action seed | E2E: .\enterprise.ps1 -Action e2e'
    Write-Host '    Stop:   .\enterprise.ps1 -Action stop -StopDocker'
}

function Test-Prerequisites {
    param ([switch]$RequireDocker)
    Write-Host '[1/7] Verifying runtime prerequisites...' -ForegroundColor Cyan
    $missing = @()

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { $missing += 'Git' }
    else { Write-Host "  [PASS] Git: $((git --version) -join ' ')" -ForegroundColor Green }

    $requestedPython = (Get-Content -LiteralPath (Join-Path $Root '.python-version') -Raw).Trim()
    $uvExecutable=Join-Path $Root '.local\tools\uv-0.13.10\bin\uv.exe'
    if (-not (Test-Path -LiteralPath $uvExecutable)) { $uvExecutable='uv' }
    $hasUv=(Test-Path -LiteralPath $uvExecutable) -or [bool](Get-Command uv -ErrorAction SilentlyContinue)
    $hasVenvPython = Test-Path -LiteralPath $VenvPython -PathType Leaf
    $hasPython = $false
    $pythonVersionOutput = ''
    if ($hasVenvPython) {
        $pythonVersionOutput = (& $VenvPython --version 2>&1 | Out-String).Trim()
        if ($LASTEXITCODE -eq 0 -and $pythonVersionOutput -match '^Python\s+(\d+\.\d+\.\d+)') {
            $hasPython = $true
        }
    }
    if (-not $hasPython) {
        $sysPy = Get-Command python -CommandType Application -ErrorAction SilentlyContinue |
            Where-Object { $_.Source -notmatch 'Microsoft\\WindowsApps\\python\.exe$' } |
            Select-Object -First 1
        if ($sysPy) {
            $pythonVersionOutput = (& $sysPy.Source --version 2>&1 | Out-String).Trim()
            if ($LASTEXITCODE -eq 0 -and $pythonVersionOutput -match '^Python\s+(\d+\.\d+\.\d+)') {
                $hasPython = $true
            }
        }
    }
    if (-not $hasUv -and -not $hasPython) {
        $missing += ('uv or Python >= ' + $requestedPython + ' selected by .python-version')
    } else {
        if ($hasUv) {
            $actualUvVersion=(& $uvExecutable --version | Out-String).Trim()
            if ($LASTEXITCODE -ne 0 -or $actualUvVersion -notmatch '^uv\s+(\d+\.\d+\.\d+)' -or ([Version]$Matches[1] -lt [Version]'0.13.10')) {
                $missing+='uv >= 0.13.10 selected for this project'
            } else { Write-Host "  [PASS] Selected uv: $actualUvVersion" -ForegroundColor Green }
        }
        if ($hasPython) { Write-Host "  [PASS] Python: $pythonVersionOutput; selected runtime: $VenvPython (.python-version >= $requestedPython)" -ForegroundColor Green }
    }

    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { $missing += ("Node.js >= $nodeVersion selected by .node-version") }
    else {
        $actualNodeVersion = (node --version).Trim().TrimStart('v')
        if ($LASTEXITCODE -ne 0 -or $actualNodeVersion -notmatch '^\d+\.\d+\.\d+$' -or ([Version]$actualNodeVersion -lt [Version]$nodeVersion)) {
            $missing += "Node.js >= $nodeVersion (found $actualNodeVersion); upgrade Node.js to satisfy .node-version / engines.node"
        } elseif ($actualNodeVersion -ne $nodeVersion) {
            Write-Host "  [PASS] Node.js: v$actualNodeVersion (>= .node-version $nodeVersion)" -ForegroundColor Green
        } else {
            Write-Host "  [PASS] Node.js: v$actualNodeVersion" -ForegroundColor Green
        }
    }

    try {
        $actualPnpmVersion = Test-SelectedPnpmVersion
        Write-Host "  [PASS] pnpm: v$actualPnpmVersion" -ForegroundColor Green
    } catch { $missing += ('pnpm ' + (Get-PnpmVersionPin) + ' selected by package.json') }

    if ($RequireDocker -and -not (Test-DockerAvailable)) {
        $missing += 'Docker Engine / Docker Desktop (daemon running)'
    }

    if ($missing.Count -gt 0) {
        throw "Missing required prerequisites: $($missing -join ', ')"
    }
}

function Initialize-EnvFile {
    param([switch]$Quiet)
    if (-not $Quiet) {
        Write-Host "`n[2/7] Checking root .env configuration..." -ForegroundColor Cyan
    }
    $rootEnv = Join-Path $Root '.env'
    $exampleEnv = Join-Path $Root '.env.example'
    if (-not (Test-Path $rootEnv)) {
        if (-not (Test-Path $exampleEnv)) {
            throw '.env.example is missing from repository root!'
        }
        Copy-Item $exampleEnv $rootEnv
        if (-not $Quiet) {
            Write-Host '  [CREATED] Copied .env.example -> .env' -ForegroundColor Green
        }
    } elseif (-not $Quiet) {
        Write-Host '  [PASS] Root .env exists (preserved).' -ForegroundColor Green
    }
}

function Start-InfrastructureServices {
    Write-Host "`n[3/7] Starting backing infrastructure (PostgreSQL 16, Redis 7.2, Silo/MinIO S3)..." -ForegroundColor Cyan
    $pg = Test-PortInUse 5432
    $redis = Test-PortInUse 6379
    $minio = Test-PortInUse 9000

    $needed = @()
    $singleInfrastructure = $Service -in @('db','redis','minio')
    if ((-not $singleInfrastructure -or $Service -eq 'db') -and ($DockerInfra -or -not $pg.Occupied)) { $needed += 'db' }
    if ((-not $singleInfrastructure -or $Service -eq 'redis') -and ($DockerInfra -or -not $redis.Occupied)) { $needed += 'redis' }
    if ((-not $singleInfrastructure -or $Service -eq 'minio') -and ($DockerInfra -or -not $minio.Occupied)) { $needed += 'minio' }

    $required=@(Get-OperationsServiceCatalog | Where-Object { $_.Id -in @('db','redis','minio') -and (-not $singleInfrastructure -or $_.Id -eq $Service) })
    foreach ($entry in $required) {
        if ($entry.Id -notin $needed -and -not (Test-OperationsServiceReady -Entry $entry -TimeoutSeconds 3)) {
            throw "Existing $($entry.Id) failed protocol readiness; no process was replaced or stopped."
        }
    }
    if ($needed.Count -eq 0) {
        Write-Host '  [PASS] Selected backing infrastructure passed protocol readiness.' -ForegroundColor Green
        return
    }

    if (-not $DockerInfra -and -not $DockerAll) {
        throw "Native backing services ($($needed -join ', ')) are unavailable. Start the native services or explicitly select -DockerInfra."
    }
    if (-not (Test-DockerAvailable)) {
        throw "Docker daemon is not running and required services ($($needed -join ', ')) are not listening locally."
    }

    $composeArgs = (Get-ComposeBaseArgs) + @('up', '-d', '--wait') + $needed
    Write-Host "  [DOCKER] Starting: $($needed -join ', ')..." -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments $composeArgs | Out-Null
    foreach ($entry in $required) {
        if (-not (Test-OperationsServiceReady -Entry $entry -TimeoutSeconds 30)) { throw "Backing service $($entry.Id) failed protocol readiness." }
    }
    Write-Host '  [PASS] Backing infrastructure containers are healthy.' -ForegroundColor Green
}

function Initialize-PythonEnvironment {
    Write-Host "`n[4/7] Preparing Python virtual environment (.venv)..." -ForegroundColor Cyan
    $uvExecutable = Join-Path $Root '.local\tools\uv-0.13.10\bin\uv.exe'
    if (-not (Test-Path -LiteralPath $uvExecutable)) { $uvExecutable = 'uv' }
    $hasUv = (Test-Path -LiteralPath $uvExecutable) -or [bool](Get-Command uv -ErrorAction SilentlyContinue)
    if ($hasUv) {
        $actualUvVersion=(& $uvExecutable --version | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or $actualUvVersion -notmatch '^uv\s+(\d+\.\d+\.\d+)' -or ([Version]$Matches[1] -lt [Version]'0.13.10')) {
            throw 'Select project uv >= 0.13.10 before changing Python dependencies.'
        }
    }

    if (-not (Test-Path $VenvPython)) {
        if ($hasUv) {
            $requestedPython = (Get-Content -LiteralPath (Join-Path $Root '.python-version') -Raw).Trim()
            Invoke-External -Executable $uvExecutable -Arguments @('venv', $VenvDir, '--python', $requestedPython) | Out-Null
        } else {
            throw 'uv is required to select the verified Python version; no implicit runtime fallback is allowed.'
        }
        Write-Host '  [PASS] Created root .venv' -ForegroundColor Green
    } else {
        Write-Host '  [PASS] Root .venv exists.' -ForegroundColor Green
    }

    $pyProject = Join-Path $BackendDir 'pyproject.toml'
    if (-not $SkipInstall -and (Test-Path $pyProject)) {
        Write-Host '  [INSTALL] Syncing backend + dev dependencies...' -ForegroundColor Cyan
        if ($hasUv) {
            Invoke-External -Executable $uvExecutable -Arguments @('pip', 'install', '--python', $VenvPython, '-e', "${BackendDir}[dev]") -Quiet | Out-Null
        } else {
            $pipExe = Join-Path $VenvDir 'Scripts\pip.exe'
            Invoke-External -Executable $pipExe -Arguments @('install', '-e', "${BackendDir}[dev]") -Quiet | Out-Null
        }
        Write-Host '  [PASS] Python dependencies synchronized.' -ForegroundColor Green
    }
}

function Initialize-FrontendDependencies {
    Write-Host "`n[5/7] Checking Node/pnpm monorepo dependencies..." -ForegroundColor Cyan
    $pkgJson = Join-Path $Root 'package.json'
    if (-not (Test-Path $pkgJson)) {
        Write-Host '  [NOTICE] Root package.json not present (skipped).' -ForegroundColor DarkGray
        return
    }
    if (-not $SkipInstall) {
        Write-Host '  [PNPM] Synchronizing workspace dependencies...' -ForegroundColor Cyan
        Invoke-External -Executable 'pnpm' -Arguments @('install') -Quiet | Out-Null
        Write-Host '  [PASS] pnpm workspace dependencies up to date.' -ForegroundColor Green
    } else {
        Write-Host '  [SKIP] -SkipInstall specified.' -ForegroundColor DarkGray
    }
}

function Invoke-Migrations {
    Write-Host "`n[6/7] Running Alembic database migrations..." -ForegroundColor Cyan
    if (-not (Test-Path $AlembicIni)) {
        throw "Alembic configuration not found at '$AlembicIni'."
    }
    $pg = Test-PortInUse 5432
    if (-not $pg.Occupied) {
        throw 'PostgreSQL is not listening on port 5432. Start infrastructure first.'
    }
    $alembicExe = Join-Path $VenvDir 'Scripts\alembic.exe'
    if (-not (Test-Path $alembicExe)) {
        throw "Alembic executable missing in '$VenvDir'. Run without -SkipInstall first."
    }
    $env:PYTHONPATH = $BackendDir
    Invoke-External -Executable $alembicExe -Arguments @('-c', $AlembicIni, 'upgrade', 'head') | Out-Null
    Write-Host '  [PASS] Database schema migrated (alembic upgrade head).' -ForegroundColor Green
}

function Wait-HttpHealthy {
    param ([string]$Url, [int]$TimeoutSeconds = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

function Stop-ProcessTree {
    param([int]$ProcessId, [Parameter(Mandatory)][string]$RecordPath)
    $owned = Get-OwnedTrackedProcess -PidPath $RecordPath
    if (-not $owned -or $owned.Id -ne $ProcessId) { throw 'Process ownership could not be verified; shutdown refused.' }
    if (Get-Command taskkill.exe -ErrorAction SilentlyContinue) {
        $res = Invoke-External -Executable 'taskkill.exe' -Arguments @('/PID', "$ProcessId", '/T', '/F') -Quiet -AllowFailure
        if ($res.ExitCode -ne 0) {
            # Wait briefly in case the launcher stub is exiting right after its child tree died.
            $null = $owned.WaitForExit(1500)
            if (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) {
                Stop-Process -Id $ProcessId -Force -ErrorAction Stop
            }
        }
    } else {
        Stop-Process -Id $ProcessId -ErrorAction Stop
    }
}

function Invoke-DefaultSeed {
    Write-Host "`n[Seed] Provisioning default dev/sandbox role accounts, plans & taxonomy..." -ForegroundColor Cyan
    $seedScript = Join-Path $Root 'scripts\seed_default_accounts.py'
    if (-not (Test-Path $seedScript)) {
        Write-Host '  [NOTICE] seed_default_accounts.py not found (skipped).' -ForegroundColor DarkGray
        return
    }
    $envPath = Resolve-EnvFilePath
    $envMap = Read-EnvMap $envPath
    if ($envMap.ContainsKey('ENVIRONMENT') -and $envMap['ENVIRONMENT'] -eq 'production') {
        Write-Host '  [SKIP] Refusing to seed default accounts when ENVIRONMENT=production.' -ForegroundColor Yellow
        return
    }
    $env:PYTHONPATH = $BackendDir
    Invoke-External -Executable $VenvPython -Arguments @($seedScript) | Out-Null
    Write-Host '  [PASS] Default role accounts, plans, promo coupon (SOCIONAI25), and taxonomy ready.' -ForegroundColor Green
    $demoSeedScript = Join-Path $Root 'scripts\seed_dev_demo_data.py'
    if (Test-Path $demoSeedScript) {
        Invoke-External -Executable $VenvPython -Arguments @($demoSeedScript) | Out-Null
        Write-Host '  [PASS] DEV & Sandbox dummy business, omnichannel, campaign, AI & inbox records ready.' -ForegroundColor Green
    }
}

function Start-TrackedBackgroundProcess {
    param (
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][string]$FilePath,
        [Parameter(Mandatory)][string[]]$ArgumentList,
        [Parameter(Mandatory)][string]$WorkingDirectory,
        [Parameter(Mandatory)][string]$LogFileName,
        [Parameter(Mandatory)][string]$PidFileName
    )
    Ensure-Directory $RunDir
    Ensure-Directory $LogsDir
    $logPath = Join-Path $LogsDir $LogFileName
    $errLogPath = Join-Path $LogsDir ($LogFileName -replace '\.log$', '.err.log')
    $pidPath = Join-Path $RunDir $PidFileName

    if (Test-Path -LiteralPath $pidPath) {
        $owned = Get-OwnedTrackedProcess -PidPath $pidPath
        if ($owned) { return $owned }
        $oldPidRaw = (Get-Content -LiteralPath $pidPath -Raw).Trim()
        if ($oldPidRaw -match '^\d+$' -and (Get-Process -Id ([int]$oldPidRaw) -ErrorAction SilentlyContinue)) {
            throw "Unverified process record for $Name. Refusing to replace or stop that process."
        }
        Remove-TrackedProcessRecord -PidPath $pidPath
    }

    $launchCommand=Get-Command $FilePath -CommandType Application -ErrorAction Stop | Select-Object -First 1
    $launchPath=$launchCommand.Source
    $expectedExecutablePath=$launchPath
    if ([IO.Path]::GetExtension($launchPath) -in @('.cmd','.bat')) {
        # Script wrappers run under the native command host; record only the
        # executable observed by the OS, never the guessed wrapper path.
        $commandHost=if ($env:ComSpec) { $env:ComSpec } else { Join-Path ([Environment]::SystemDirectory) 'cmd.exe' }
        $expectedExecutablePath=(Get-Command $commandHost -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    }
    $proc = Start-Process -FilePath $launchPath `
        -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $logPath `
        -RedirectStandardError $errLogPath `
        -WindowStyle Hidden `
        -PassThru

    try {
        # Keep the newly created handle alive even when metadata acquisition
        # fails. Cleanup below never targets a process found merely by PID.
        $null=$proc.Handle
        Save-TrackedProcessIdentity -PidPath $pidPath -Process $proc -ExpectedExecutablePath $expectedExecutablePath
    } catch {
        try {
            $proc.Refresh()
            if (-not $proc.HasExited) { $proc.Kill() }
            if (-not $proc.WaitForExit(5000)) { throw 'New process did not stop after tracking failed.' }
        } catch {
            throw "Tracking failed for $Name and the newly launched process could not be stopped; inspect its owned launch handle."
        }
        Remove-TrackedProcessRecord -PidPath $pidPath
        throw "Tracking failed for $Name; the newly launched process was stopped and partial records were removed."
    }
    Write-Host "  [STARTED] $Name (PID: $($proc.Id)) -> $logPath" -ForegroundColor Green
    return $proc
}

function Start-LocalApplications {
    param([switch]$SkipBrowserOpen)
    $env:PYTHONPATH = $BackendDir
    $entries = @(Get-OperationsServiceCatalog | Where-Object { $_.File -and ($Service -eq 'all' -or $_.Id -eq $Service) })
    if ($entries.Count -eq 0) { throw 'No native application is configured for this service. Use -DockerInfra for optional infrastructure.' }
    foreach ($entry in $entries) {
        $supportsReadiness=[bool]$entry.Health -or $entry.ContainsKey('Probe')
        if ($supportsReadiness -and (Test-OperationsServiceReady -Entry $entry -TimeoutSeconds 2)) {
            Write-Host "[READY] $($entry.Name): $($entry.Url)"
            continue
        }
        if ($entry.Port -and (Test-PortInUse $entry.Port).Occupied) {
            throw "Port $($entry.Port) is occupied but $($entry.Name) is not ready. Existing process was preserved."
        }
        if (-not (Test-Path -LiteralPath $entry.File) -and -not (Get-Command $entry.File -ErrorAction SilentlyContinue)) {
            throw "Missing executable for $($entry.Name). Initialize the configured runtime first."
        }
        Start-TrackedBackgroundProcess -Name $entry.Name -FilePath $entry.File -ArgumentList $entry.Args -WorkingDirectory $entry.Directory -LogFileName "$($entry.Id).log" -PidFileName "$($entry.Id).pid" | Out-Null
        if ($supportsReadiness -and -not (Test-OperationsServiceReady -Entry $entry -TimeoutSeconds 60)) {
            throw "$($entry.Name) failed readiness. Inspect its local log."
        }
        if (-not $supportsReadiness) {
            if (-not (Get-OwnedTrackedProcess -PidPath (Join-Path $RunDir "$($entry.Id).pid"))) { throw "$($entry.Name) exited during startup." }
            Write-Host "[RUNNING] $($entry.Name); protocol readiness has not been verified."
        }
    }
    if ($OpenBrowser -and -not $NoBrowser -and -not $SkipBrowserOpen) { Open-ConfiguredApplications -SelectedService $Service }
    Show-Dashboard
}

function Start-FullDockerStack {
    Write-Host "`n[DOCKER] Building and starting all containerized services..." -ForegroundColor Cyan
    if (-not (Test-DockerAvailable)) {
        throw 'Docker Engine is required for -DockerAll.'
    }
    $composeBase = Get-ComposeBaseArgs
    $hostScopedKeys = @(
        'SMTP_HOST', 'MAILPIT_WEB_URL',
        'DATABASE_URL', 'DATABASE_URL_SYNC', 'MIGRATION_DATABASE_URL',
        'REDIS_URL', 'CELERY_BROKER_URL', 'CELERY_RESULT_BACKEND',
        'S3_ENDPOINT_URL'
    )
    $savedComposeEnv = @{}
    foreach ($key in $hostScopedKeys) {
        $savedComposeEnv[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, $null, 'Process')
    }
    $savedBuildKitProgress = [Environment]::GetEnvironmentVariable('BUILDKIT_PROGRESS', 'Process')
    $savedComposeAnsi = [Environment]::GetEnvironmentVariable('COMPOSE_ANSI', 'Process')
    [Environment]::SetEnvironmentVariable('BUILDKIT_PROGRESS', 'plain', 'Process')
    [Environment]::SetEnvironmentVariable('COMPOSE_ANSI', 'never', 'Process')
    try {
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('up', '-d', '--build', '--wait')) | Out-Null
        Write-Host '  [ALEMBIC] Ensuring database migrations via one-shot migrate service...' -ForegroundColor Cyan
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('run', '--rm', 'migrate')) | Out-Null
    } finally {
        [Environment]::SetEnvironmentVariable('BUILDKIT_PROGRESS', $savedBuildKitProgress, 'Process')
        [Environment]::SetEnvironmentVariable('COMPOSE_ANSI', $savedComposeAnsi, 'Process')
        foreach ($key in $savedComposeEnv.Keys) {
            [Environment]::SetEnvironmentVariable($key, $savedComposeEnv[$key], 'Process')
        }
    }
    Show-Dashboard
}

function Stop-AllLocalServices {
    param([string[]]$PreserveRecords=@(), [switch]$SkipDockerStop, [string]$OnlyInvocationId='')
    $unverified = 0
    if (Test-Path -LiteralPath $RunDir) {
        foreach ($file in @(Get-ChildItem -LiteralPath $RunDir -Filter '*.pid')) {
            if ($file.FullName -in $PreserveRecords) { continue }
            if ($OnlyInvocationId) {
                try {
                    $record = Get-Content -LiteralPath "$($file.FullName).json" -Raw | ConvertFrom-Json
                    if ($record.OwnerInvocationId -ne $OnlyInvocationId) { continue }
                } catch { continue }
            }
            if ($Service -ne 'all' -and $file.BaseName -ne $Service) { continue }
            $owned = Get-OwnedTrackedProcess -PidPath $file.FullName
            if ($owned) {
                Stop-ProcessTree -ProcessId $owned.Id -RecordPath $file.FullName
                Remove-TrackedProcessRecord -PidPath $file.FullName
            } else {
                $raw = (Get-Content -LiteralPath $file.FullName -Raw).Trim()
                if ($raw -match '^\d+$' -and (Get-Process -Id ([int]$raw) -ErrorAction SilentlyContinue)) {
                    Write-Host "[PRESERVED] Unverified process record: $($file.Name)"
                    $unverified++
                } else { Remove-TrackedProcessRecord -PidPath $file.FullName }
            }
        }
    }
    if (-not $SkipDockerStop -and ($StopDocker -or $DockerAll)) {
        if ($Service -ne 'all') { throw 'Selected Docker service shutdown is not configured; no containers stopped.' }
        if (-not (Test-DockerAvailable)) { throw 'Docker is unavailable; no containers stopped.' }
        Invoke-External -Executable 'docker' -Arguments ((Get-ComposeBaseArgs) + @('stop')) | Out-Null
    }
    if ($unverified -gt 0) { throw 'Some process identities could not be verified; those processes were preserved.' }
}

function Get-DockerServiceContainerState {
    param([Parameter(Mandatory)][string]$ServiceName)
    if (-not (Test-DockerAvailable)) { return $null }
    $result = Invoke-External -Executable 'docker' -Arguments ((Get-ComposeBaseArgs) + @('ps', '--format', 'json', $ServiceName)) -Quiet -AllowFailure
    if ($result.ExitCode -ne 0 -or -not $result.Output) { return $null }
    $lines = @($result.Output | ForEach-Object { ([string]$_).Trim() } | Where-Object { $_ })
    foreach ($line in $lines) {
        try {
            $item = $line | ConvertFrom-Json
            if ($item -is [System.Array]) { $item = $item | Select-Object -First 1 }
            if ($item -and $item.State -eq 'running') { return $item }
        } catch { }
    }
    return $null
}

function Test-DockerServiceProtocolReady {
    param([Parameter(Mandatory)][string]$ServiceName)
    if ($ServiceName -notin @('worker', 'beat')) { return $false }
    if (-not (Get-DockerServiceContainerState -ServiceName $ServiceName)) { return $false }
    $composeBase = Get-ComposeBaseArgs
    if ($ServiceName -eq 'worker') {
        $res = Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'worker', 'sh', '-c', 'celery -A app.core.celery_app inspect ping -d celery@"$HOSTNAME"')) -Quiet -AllowFailure
        return ($res.ExitCode -eq 0 -and (($res.Output | Out-String) -match 'pong'))
    }
    $probe = "from pathlib import Path; from app.core.scheduler import check_scheduler_health; p=Path('/tmp/celerybeat.pid'); v=p.read_text().strip() if p.exists() else ''; raise SystemExit(0 if v.isdigit() and check_scheduler_health(int(v))[0] else 1)"
    $res = Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'beat', 'python', '-c', $probe)) -Quiet -AllowFailure
    return ($res.ExitCode -eq 0)
}

function Show-PlatformStatus {
    Show-Banner 'Service Status Inspector'
    foreach ($entry in @(Get-SelectedOperationsServices)) {
        if (-not $entry.Port) {
            $owned = Get-OwnedTrackedProcess -PidPath (Join-Path $RunDir "$($entry.Id).pid")
            if ($owned) {
                $state = "RUNNING (owned PID $($owned.Id)); protocol readiness unverified"
            } else {
                $containerState = Get-DockerServiceContainerState -ServiceName $entry.Id
                if ($containerState) {
                    $healthText = if ($containerState.Health) { $containerState.Health } else { 'running' }
                    $state = "RUNNING (Docker container; $healthText)"
                } else {
                    $state = 'STOPPED OR UNVERIFIED; no owned process identity'
                }
            }
        } else {
            $listener = Test-PortInUse $entry.Port
            if (-not $listener.Occupied) { $state = 'STOPPED' }
            elseif ($entry.Health) {
                $state = if (Test-OperationsServiceReady -Entry $entry) { 'READY' } else { 'LISTENING; NOT READY' }
            } else { $state = 'LISTENING; protocol readiness unverified' }
        }
        Write-Host ("    {0}: {1}" -f $entry.Name, $state)
    }
    if (Test-DockerAvailable) {
        $arguments = (Get-ComposeBaseArgs) + @('ps', '--format', 'table {{.Name}}\t{{.Status}}\t{{.Ports}}')
        if ($Service -ne 'all') { $arguments += $Service }
        $result = Invoke-External -Executable 'docker' -Arguments $arguments -Quiet -AllowFailure
        if ($result.ExitCode -eq 0 -and $result.Output) { $result.Output | ForEach-Object { Write-Host "    $_" } }
    }
    if ($Service -eq 'all') {
        Show-Dashboard
    }
}

function Show-PlatformLogs {
    $localLogMap = @{
        'backend'      = Join-Path $LogsDir 'backend.log'
        'worker'       = Join-Path $LogsDir 'worker.log'
        'beat'         = Join-Path $LogsDir 'beat.log'
        'mail'         = Join-Path $LogsDir 'mail.log'
        'web-admin'    = Join-Path $LogsDir 'web-admin.log'
        'web-customer' = Join-Path $LogsDir 'web-customer.log'
    }

    $hasLocalLogs = $false
    if (Test-Path $LogsDir) {
        $hasLocalLogs = [bool](Get-ChildItem -Path $LogsDir -Filter '*.log' -ErrorAction SilentlyContinue)
    }

    if ($hasLocalLogs -and -not $DockerAll) {
        if ($Service -eq 'all') {
            foreach ($k in $localLogMap.Keys) {
                $p = $localLogMap[$k]
                if (Test-Path $p) {
                    Write-Host "`n=== Local Log: $k ($p) ===" -ForegroundColor Yellow
                    Get-Content $p -Tail 30
                }
            }
            if ($Tail) {
                Write-Host "`n[INFO] Tip: specify -Service <backend|worker|web-admin|web-customer> -Tail to follow a single local log." -ForegroundColor Cyan
            }
            return
        }
        if ($localLogMap.ContainsKey($Service) -and (Test-Path $localLogMap[$Service])) {
            $p = $localLogMap[$Service]
            Write-Host "`n=== Local Log: $Service ($p) ===" -ForegroundColor Yellow
            if ($Tail) { Get-Content $p -Tail 50 -Wait }
            else { Get-Content $p -Tail 50 }
            return
        }
    }

    if (Test-DockerAvailable) {
        Write-Host '[Logs] Reading Docker Compose logs...' -ForegroundColor Cyan
        $composeArgs = (Get-ComposeBaseArgs) + @('logs', '--tail=50')
        if ($Tail) { $composeArgs += '-f' }
        if ($Service -ne 'all') { $composeArgs += $Service }
        Invoke-External -Executable 'docker' -Arguments $composeArgs | Out-Null
    } else {
        Write-Host '[Logs] No local log files found and Docker daemon is not running.' -ForegroundColor Yellow
    }
}

function Invoke-QualityAndUnitTests {
    $runner = Join-Path $Root 'scripts\testing\run_platform_checks.py'
    $arguments = @($runner, '--python-executable', $VenvPython)
    foreach ($selectedSuite in $Suite) { $arguments += @('--suite', $selectedSuite) }
    Invoke-External -Executable $VenvPython -Arguments $arguments | Out-Null
}

function Invoke-FullStackE2E {
    if ($Service -ne 'all') { throw 'Isolated E2E verification requires -Service all.' }
    $verifier=Join-Path $Root 'scripts\testing\verify_backend_services.ps1'
    if (-not (Test-Path -LiteralPath $verifier -PathType Leaf)) { throw 'The isolated backend and portal verifier is missing.' }
    Write-Host '[E2E] Verifying new invocation-owned DEV services and production portal bundles; existing services and data are preserved.'
    Invoke-External -Executable 'powershell.exe' -Arguments @('-NoProfile','-NonInteractive','-File',$verifier,'-PythonExecutable',$VenvPython,'-VerifyPortals') | Out-Null
}

function Invoke-DatabaseBackup {
    param ([switch]$ProductionPreferred)
    Write-Host "`n[Backup] Creating UTF-8 PostgreSQL database snapshot..." -ForegroundColor Cyan
    Ensure-Directory $BackupDir
    $envPath = Resolve-EnvFilePath -ProductionPreferred:$ProductionPreferred
    $envMap = Read-EnvMap $envPath
    $pgUser = if ($envMap.ContainsKey('POSTGRES_USER')) { $envMap['POSTGRES_USER'] } else { 'postgres' }
    $pgDb = if ($envMap.ContainsKey('POSTGRES_DB')) { $envMap['POSTGRES_DB'] } else { 'marketing_platform' }

    $timestamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $destFile = Join-Path $BackupDir "db_backup_$timestamp.sql"
    $composeBase = Get-ComposeBaseArgs -ProductionPreferred:$ProductionPreferred

    $dbIdRes = Invoke-External -Executable 'docker' -Arguments ($composeBase + @('ps', '-q', 'db')) -Quiet -AllowFailure
    if (-not ($dbIdRes.Output | Out-String).Trim()) {
        throw 'Backup unavailable: no configured running DB container. No backup was created.'
    }

    try {
        $containerTmp = "/tmp/backup_$timestamp.sql"
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'sh', '-c', 'PGPASSWORD="$POSTGRES_PASSWORD" exec pg_dump -w -U "$1" -d "$2" -f "$3"', '--', $pgUser, $pgDb, $containerTmp)) -Quiet | Out-Null
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('cp', "db:$containerTmp", $destFile)) -Quiet | Out-Null
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'rm', '-f', $containerTmp)) -Quiet -AllowFailure | Out-Null
        Write-Host "  [PASS] Backup saved (UTF-8): $destFile" -ForegroundColor Green
        return $destFile
    } catch {
        Write-Host "  [WARNING] Backup failed: $_" -ForegroundColor Yellow
        throw 'Backup failed; no unbacked database operation is permitted.'
    }
}

function Invoke-Deploy {
    throw 'Remote deployment is BLOCKED: verified artifact delivery, release approval and completion integration are not implemented. -Force cannot bypass this gate. See docs/deployment/CI_CD_AND_RELEASE_GOVERNANCE.md.'
}

function Invoke-HealthCheck {
    Write-Host '[Health] Checking selected services against the shared service catalogue...'
    $unhealthy = 0
    $unverified = 0
    foreach ($entry in @(Get-SelectedOperationsServices)) {
        if (-not $entry.Health -and -not $entry.ContainsKey('Probe')) {
            $unverified++
            Write-Host "[UNVERIFIED] $($entry.Name): no supported scheduler heartbeat protocol. Use -Action status for ownership/listener details."
        } elseif (Test-OperationsServiceReady -Entry $entry -TimeoutSeconds 20) {
            Write-Host "[HEALTHY] $($entry.Name): protocol readiness verified."
        } elseif (($entry.Id -in @('worker', 'beat')) -and (Test-DockerServiceProtocolReady -ServiceName $entry.Id)) {
            Write-Host "[HEALTHY] $($entry.Name): Docker container protocol readiness verified."
        } else {
            $unhealthy++
            $detail = if ($entry.Health) { $entry.Health } elseif ($entry.ContainsKey('Probe')) { $entry.Probe } else { 'protocol readiness failed' }
            Write-Host "[UNHEALTHY] $($entry.Name): $detail"
        }
    }
    if ($unhealthy -or $unverified) { throw "$unhealthy service health checks failed; $unverified protocol readiness checks remain unverified." }
    Write-Host '[PASS] All selected service readiness checks passed.' -ForegroundColor Green
}

function Invoke-Rollback {
    throw 'Remote restore is BLOCKED: a verified backup, authorized executor and completion evidence are required. -Force cannot bypass this gate. See docs/deployment/BACKUP_ROLLBACK_AND_DR.md.'
}

function Invoke-LocalDatabaseRestore {
    if ($TargetEnv -in @('qa', 'prod')) {
        throw 'Remote/QA/PROD database restore is BLOCKED: use governed release/DR runbooks. -Force cannot bypass this gate.'
    }
    if (-not $BackupFile) {
        throw 'Restore requires -BackupFile <path-inside-backups>.'
    }
    $resolvedBackup = [IO.Path]::GetFullPath($BackupFile)
    $resolvedBackupDir = [IO.Path]::GetFullPath($BackupDir).TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    if (-not $resolvedBackup.StartsWith($resolvedBackupDir, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'BackupFile must reside inside the repository backups/ directory.'
    }
    if (-not (Test-Path -LiteralPath $resolvedBackup -PathType Leaf)) {
        throw "Backup file not found: $resolvedBackup"
    }
    if (-not $Force) {
        if ($NonInteractive -or $env:CI -or [Console]::IsInputRedirected) {
            throw 'Non-interactive local DEV restore requires -Force after reviewing BackupFile.'
        }
        $phrase = (Read-Host "Type RESTORE-LOCAL to overwrite local DEV database from '$BackupFile'").Trim()
        if ($phrase -ne 'RESTORE-LOCAL') {
            throw 'Restore aborted: confirmation phrase did not match RESTORE-LOCAL.'
        }
    }
    if (-not (Test-DockerAvailable)) {
        throw 'Local DEV restore requires a running Docker PostgreSQL container or manual psql execution.'
    }
    $composeBase = Get-ComposeBaseArgs
    $dbIdRes = Invoke-External -Executable 'docker' -Arguments ($composeBase + @('ps', '-q', 'db')) -Quiet -AllowFailure
    if (-not ($dbIdRes.Output | Out-String).Trim()) {
        throw 'Restore unavailable: no configured running local DB container.'
    }
    $envPath = Resolve-EnvFilePath
    $envMap = Read-EnvMap $envPath
    $pgUser = if ($envMap.ContainsKey('POSTGRES_USER')) { $envMap['POSTGRES_USER'] } else { 'postgres' }
    $pgDb = if ($envMap.ContainsKey('POSTGRES_DB')) { $envMap['POSTGRES_DB'] } else { 'marketing_platform' }
    $containerTmp = '/tmp/restore_local.sql'
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('cp', $resolvedBackup, "db:$containerTmp")) -Quiet | Out-Null
    try {
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'sh', '-c', 'PGPASSWORD="$POSTGRES_PASSWORD" exec psql -w -v ON_ERROR_STOP=1 -U "$1" -d "$2" -f "$3"', '--', $pgUser, $pgDb, $containerTmp)) -Quiet | Out-Null
    } finally {
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'rm', '-f', $containerTmp)) -Quiet -AllowFailure | Out-Null
    }
    Write-Host "  [PASS] Local DEV database restored from: $resolvedBackup" -ForegroundColor Green
}

function Show-ReleaseReadinessReport {
    Show-Banner 'Release & Deployment Readiness Report'
    $envCatalog = Get-EnvironmentCatalog
    foreach ($row in $envCatalog) {
        Write-Host ("  [{0}] mode={1} sandbox={2} envFile={3}" -f $row.Name, $row.Environment, $row.Sandbox, $row.EnvFile)
    }
    Show-LatestAuditReport
}

function Invoke-Clean {
    Stop-AllLocalServices
    $base = [IO.Path]::GetFullPath($Root).TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    foreach ($directory in @($RunDir,$LogsDir,(Join-Path $Root '.ruff_cache'),(Join-Path $BackendDir '.ruff_cache'),(Join-Path $BackendDir '.pytest_cache'))) {
        $resolved = [IO.Path]::GetFullPath($directory)
        if (-not $resolved.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)) { throw 'Cleanup target escapes the repository.' }
        if (Test-Path -LiteralPath $resolved -PathType Container) { Remove-Item -LiteralPath $resolved -Recurse -Force }
    }
}

# ── Main Dispatcher ────────────────────────────────────────────────────────────
$operationFailed = $false
Push-Location $Root
try {
    if ($TargetEnv -in @('qa','prod') -and $Action -notin @('validate','audit','report','documentation','deploy','rollback')) { throw 'Local operational actions cannot target QA or PROD.' }
    if ($Action -in @('start','restart','infra','migrate','seed','test','backend-test','integration-test','build','health','env-validate','restore')) { Import-LocalRuntimeEnvironment }
    switch ($Action) {
        'menu' { Show-EnterpriseMenu }
        'audit' {
            $auditEnv = if ($TargetEnv -eq 'qa') { 'QA' } elseif ($TargetEnv -eq 'prod') { 'PROD' } else { 'DEV' }
            Invoke-External -Executable $VenvPython -Arguments @((Join-Path $Root 'scripts\testing\platform_audit.py'), '--environment', $auditEnv) | Out-Null
        }
        'report' { Show-LatestAuditReport }
        'release-report' { Show-ReleaseReadinessReport }
        'env-validate' {
            Assert-LocalRuntimeEndpoints -Map (Read-EnvMap (Resolve-EnvFilePath))
            Write-Host '[PASS] Local runtime environment and endpoint routing validated.' -ForegroundColor Green
            $validateScript = Join-Path $Root 'scripts\validate_infrastructure.ps1'
            Invoke-External -Executable 'powershell' -Arguments @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $validateScript) | Out-Null
        }
        'openbrowser' { Open-ConfiguredApplications -SelectedService $Service }
        'build' { Invoke-External -Executable 'pnpm' -Arguments @('build') | Out-Null }
        'ui-test' { Invoke-External -Executable 'powershell' -Arguments @('-NoProfile','-NonInteractive','-File',(Join-Path $Root 'scripts\testing\verify_portal_themes.ps1'),'-PythonExecutable',$VenvPython) | Out-Null }
        'documentation' {
            $readmePath = Join-Path $Root 'README.md'
            Write-Host "[DOCS] $readmePath"
            try {
                Start-Process -FilePath $readmePath -ErrorAction Stop | Out-Null
            } catch {
                Write-Host '[INFO] No default handler for .md files; open README.md in your editor.' -ForegroundColor Yellow
            }
        }
        'start' {
            Invoke-LocalStart
        }
        'infra' {
            Show-Banner 'Infrastructure Bootstrap'
            Test-Prerequisites -RequireDocker:$DockerInfra
            Start-InfrastructureServices
        }
        'migrate' {
            Show-Banner 'Database Migration Runner'
            if ($DockerInfra) { Start-InfrastructureServices }
            Initialize-PythonEnvironment
            Invoke-Migrations
        }
        'seed' {
            Show-Banner 'Dev & Sandbox Role Account Seeder'
            if ($DockerInfra) { Start-InfrastructureServices }
            Initialize-PythonEnvironment
            Invoke-Migrations
            Invoke-DefaultSeed
        }
        'stop' {
            Stop-AllLocalServices
        }
        'status' {
            Show-PlatformStatus
        }
        'logs' {
            Show-PlatformLogs
        }
        'restart' {
            Stop-AllLocalServices
            Invoke-LocalStart
        }
        'validate' {
            $validateScript = Join-Path $Root 'scripts\validate_infrastructure.ps1'
            Invoke-External -Executable 'powershell' -Arguments @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $validateScript) | Out-Null
        }
        'test' {
            Invoke-QualityAndUnitTests
        }
        'backend-test' {
            $env:PYTHONPATH = $BackendDir
            Invoke-External -Executable $VenvPython -Arguments @('-m', 'pytest', (Join-Path $BackendDir 'tests'), '--ignore=' + (Join-Path $BackendDir 'tests\e2e'), '-q') | Out-Null
        }
        'frontend-test' {
            Invoke-External -Executable 'pnpm' -Arguments @('lint') | Out-Null
            Invoke-External -Executable 'pnpm' -Arguments @('type-check') | Out-Null
            Invoke-External -Executable 'pnpm' -Arguments @('test') | Out-Null
        }
        'integration-test' {
            $env:PYTHONPATH = $BackendDir
            Invoke-External -Executable $VenvPython -Arguments @('-m', 'pytest', (Join-Path $BackendDir 'tests\test_platform_ops.py'), (Join-Path $BackendDir 'tests\test_platform_ops_comprehensive.py'), (Join-Path $BackendDir 'tests\test_tenant_isolation.py'), '-q') | Out-Null
        }
        'e2e' {
            Invoke-FullStackE2E
        }
        'clean' {
            Invoke-Clean
        }
        'deploy' {
            Invoke-Deploy
        }
        'backup' {
            Invoke-DatabaseBackup | Out-Null
        }
        'restore' {
            Invoke-LocalDatabaseRestore
        }
        'health' {
            Invoke-HealthCheck
        }
        'rollback' {
            Invoke-Rollback
        }
    }
} catch {
    $operationFailed = $true
    Write-Host "[FAILED] $($_.Exception.Message)" -ForegroundColor Red
} finally {
    Pop-Location
    $env:PATH = $previousNodePath
    $env:PNPM_CONFIG_PM_ON_FAIL = $previousPnpmManagerPolicy
}
if ($operationFailed) { exit 1 }
exit 0
