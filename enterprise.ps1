<#
.SYNOPSIS
    Enterprise AI Business Growth Platform - Unified Enterprise CLI Orchestrator
.DESCRIPTION
    Single unified PowerShell orchestrator replacing legacy root scripts
    (local_setup.ps1, setup_local.ps1, local_status.ps1, local_stop.ps1,
    local_logs.ps1, setup_deployment.ps1) for Windows PowerShell 5.1 & PowerShell 7+:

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
      deploy   - Validate prod env, backup DB, migrate, build & rolling-restart stack
      backup   - Create UTF-8 PostgreSQL pg_dump snapshot in backups/
      health   - Verify live HTTP & container readiness across all 7 services
      rollback - Restore containers / optional SQL backup snapshot cleanly
#>

[CmdletBinding()]
param (
    [ValidateSet(
        'start', 'stop', 'status', 'logs', 'restart', 'infra', 'migrate', 'seed',
        'test', 'e2e', 'clean', 'validate', 'deploy', 'backup', 'health', 'rollback'
    )]
    [string]$Action = 'start',

    [ValidateSet('all', 'db', 'redis', 'minio', 'mail', 'backend', 'worker', 'web-admin', 'web-customer')]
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
    [string]$EnvFile = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Root = $PSScriptRoot
$RunDir = Join-Path $Root '.local\run'
$LogsDir = Join-Path $Root 'logs'
$BackupDir = Join-Path $Root 'backups'
$VenvDir = Join-Path $Root '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$AlembicIni = Join-Path $Root 'apps\backend\alembic.ini'
$BackendDir = Join-Path $Root 'apps\backend'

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
    param ([switch]$ProductionPreferred)
    if ($EnvFile -and (Test-Path $EnvFile)) {
        return (Resolve-Path $EnvFile).Path
    }
    if ($TargetEnv -eq 'prod' -or $ProductionPreferred) {
        $prodEnv = Join-Path $Root '.env.production'
        if (Test-Path $prodEnv) { return $prodEnv }
    } elseif ($TargetEnv -eq 'qa') {
        $qaEnv = Join-Path $Root '.env.qa'
        if (Test-Path $qaEnv) { return $qaEnv }
    } elseif ($TargetEnv -eq 'dev') {
        $devTargetEnv = Join-Path $Root '.env.dev'
        if (Test-Path $devTargetEnv) { return $devTargetEnv }
    }
    $prodEnv = Join-Path $Root '.env.production'
    $devEnv = Join-Path $Root '.env'
    if ($ProductionPreferred -and (Test-Path $prodEnv)) {
        return $prodEnv
    }
    if (Test-Path $devEnv) {
        return $devEnv
    }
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
    $composeArgs = @('compose', '-f', (Join-Path $Root 'docker-compose.yml'))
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
    Write-Host "  |  DAMCO ENTERPRISE AI PLATFORM - $Subtitle" -ForegroundColor White
    Write-Host '  |  Architecture: Option C (Enterprise + Multi-Tenant + Sandbox)   |' -ForegroundColor DarkGray
    Write-Host '  ===================================================================' -ForegroundColor Cyan
    Write-Host ''
}

function Show-Dashboard {
    Write-Host ''
    Write-Host '  SERVICES & ENDPOINT DIRECTORY:' -ForegroundColor White
    Write-Host '    FastAPI Backend API     -> http://localhost:8000' -ForegroundColor Green
    Write-Host '    OpenAPI Swagger Docs    -> http://localhost:8000/docs' -ForegroundColor Green
    Write-Host '    Admin Web Console       -> http://localhost:3000' -ForegroundColor Green
    Write-Host '    Customer/Agency Portal  -> http://localhost:3001' -ForegroundColor Green
    Write-Host '    DEV Email Web Inbox     -> http://localhost:8025 (SMTP localhost:1025)' -ForegroundColor Green
    Write-Host '    Silo/MinIO S3 Console   -> http://localhost:9001 (minioadmin / minioadmin)' -ForegroundColor DarkYellow
    Write-Host '    PostgreSQL 16 (DB)      -> localhost:5432 (marketing_platform)' -ForegroundColor DarkYellow
    Write-Host '    Redis 7.2 (Broker)      -> localhost:6379' -ForegroundColor DarkYellow
    Write-Host ''
    Write-Host '  UNIFIED CLI COMMANDS:' -ForegroundColor White
    Write-Host '    Status:   .\enterprise.ps1 -Action status' -ForegroundColor Gray
    Write-Host '    Logs:     .\enterprise.ps1 -Action logs -Service backend -Tail' -ForegroundColor Gray
    Write-Host '    E2E:      .\enterprise.ps1 -Action e2e' -ForegroundColor Gray
    Write-Host '    Stop:     .\enterprise.ps1 -Action stop' -ForegroundColor Gray
    Write-Host ''
}

function Test-Prerequisites {
    param ([switch]$RequireDocker)
    Write-Host '[1/7] Verifying runtime prerequisites...' -ForegroundColor Cyan
    $missing = @()

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { $missing += 'Git' }
    else { Write-Host "  [PASS] Git: $((git --version) -join ' ')" -ForegroundColor Green }

    $hasUv = Get-Command uv -ErrorAction SilentlyContinue
    $hasPython = Get-Command python -ErrorAction SilentlyContinue
    if (-not $hasUv -and -not $hasPython) {
        $missing += 'uv or Python 3.12+'
    } else {
        if ($hasUv) { Write-Host "  [PASS] uv: $(uv --version)" -ForegroundColor Green }
        if ($hasPython) { Write-Host "  [PASS] Python: $(python --version)" -ForegroundColor Green }
    }

    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { $missing += 'Node.js 22+' }
    else { Write-Host "  [PASS] Node.js: $(node --version)" -ForegroundColor Green }

    if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) { $missing += 'pnpm 11+' }
    else { Write-Host "  [PASS] pnpm: v$(pnpm --version)" -ForegroundColor Green }

    if ($RequireDocker -and -not (Test-DockerAvailable)) {
        $missing += 'Docker Engine / Docker Desktop (daemon running)'
    }

    if ($missing.Count -gt 0) {
        throw "Missing required prerequisites: $($missing -join ', ')"
    }
}

function Initialize-EnvFile {
    Write-Host "`n[2/7] Checking root .env configuration..." -ForegroundColor Cyan
    $rootEnv = Join-Path $Root '.env'
    $exampleEnv = Join-Path $Root '.env.example'
    if (-not (Test-Path $rootEnv)) {
        if (-not (Test-Path $exampleEnv)) {
            throw '.env.example is missing from repository root!'
        }
        Copy-Item $exampleEnv $rootEnv
        Write-Host '  [CREATED] Copied .env.example -> .env' -ForegroundColor Green
    } else {
        Write-Host '  [PASS] Root .env exists (preserved).' -ForegroundColor Green
    }
}

function Start-InfrastructureServices {
    Write-Host "`n[3/7] Starting backing infrastructure (PostgreSQL 16, Redis 7.2, Silo/MinIO S3)..." -ForegroundColor Cyan
    $pg = Test-PortInUse 5432
    $redis = Test-PortInUse 6379
    $minio = Test-PortInUse 9000

    $needed = @()
    if ($DockerInfra -or -not $pg.Occupied) { $needed += 'db' }
    if ($DockerInfra -or -not $redis.Occupied) { $needed += 'redis' }
    if ($DockerInfra -or -not $minio.Occupied) { $needed += 'minio' }

    if ($needed.Count -eq 0) {
        Write-Host '  [PASS] Ports 5432 (DB), 6379 (Redis), and 9000 (S3) are already active.' -ForegroundColor Green
        return
    }

    if (-not (Test-DockerAvailable)) {
        throw "Docker daemon is not running and required services ($($needed -join ', ')) are not listening locally."
    }

    $composeArgs = (Get-ComposeBaseArgs) + @('up', '-d', '--wait') + $needed
    Write-Host "  [DOCKER] Starting: $($needed -join ', ')..." -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments $composeArgs | Out-Null
    Write-Host '  [PASS] Backing infrastructure containers are healthy.' -ForegroundColor Green
}

function Initialize-PythonEnvironment {
    Write-Host "`n[4/7] Preparing Python virtual environment (.venv)..." -ForegroundColor Cyan
    $hasUv = [bool](Get-Command uv -ErrorAction SilentlyContinue)

    if (-not (Test-Path $VenvPython)) {
        if ($hasUv) {
            # Prefer Python 3.12 if available; fallback to available >=3.12 interpreter
            $py312 = Invoke-External -Executable 'uv' -Arguments @('venv', $VenvDir, '--python', '3.12') -Quiet -AllowFailure
            if ($py312.ExitCode -ne 0) {
                Invoke-External -Executable 'uv' -Arguments @('venv', $VenvDir) | Out-Null
            }
        } else {
            Invoke-External -Executable 'python' -Arguments @('-m', 'venv', $VenvDir) | Out-Null
        }
        Write-Host '  [PASS] Created root .venv' -ForegroundColor Green
    } else {
        Write-Host '  [PASS] Root .venv exists.' -ForegroundColor Green
    }

    $pyProject = Join-Path $BackendDir 'pyproject.toml'
    if (-not $SkipInstall -and (Test-Path $pyProject)) {
        Write-Host '  [INSTALL] Syncing backend + dev dependencies...' -ForegroundColor Cyan
        if ($hasUv) {
            Invoke-External -Executable 'uv' -Arguments @('pip', 'install', '--python', $VenvPython, '-e', "${BackendDir}[dev]") -Quiet | Out-Null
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

function Stop-ProcessTree([int]$ProcessId) {
    $proc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if (-not $proc) { return }
    if (Get-Command taskkill.exe -ErrorAction SilentlyContinue) {
        Invoke-External -Executable 'taskkill.exe' -Arguments @('/PID', "$ProcessId", '/T', '/F') -Quiet -AllowFailure | Out-Null
    } else {
        Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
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
    Write-Host '  [PASS] Default role accounts, plans, promo coupon (DAMCO25), and taxonomy ready.' -ForegroundColor Green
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

    if (Test-Path $pidPath) {
        $oldPidRaw = (Get-Content $pidPath -Raw -ErrorAction SilentlyContinue)
        if ($oldPidRaw -and ($oldPidRaw.Trim() -match '^\d+$')) {
            Stop-ProcessTree -ProcessId ([int]$oldPidRaw.Trim())
        }
        Remove-Item $pidPath -Force -ErrorAction SilentlyContinue
    }

    $proc = Start-Process -FilePath $FilePath `
        -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $logPath `
        -RedirectStandardError $errLogPath `
        -WindowStyle Hidden `
        -PassThru

    Set-Content -Path $pidPath -Value $proc.Id
    Write-Host "  [STARTED] $Name (PID: $($proc.Id)) -> $logPath" -ForegroundColor Green
    return $proc
}

function Start-LocalApplications {
    param ([switch]$SkipBrowserOpen)
    Write-Host "`n[7/7] Starting platform services (Mail Capture, FastAPI, Celery Worker, Web Admin, Web Customer)..." -ForegroundColor Cyan
    $env:PYTHONPATH = $BackendDir

    $uvicornExe = Join-Path $VenvDir 'Scripts\uvicorn.exe'
    $celeryExe = Join-Path $VenvDir 'Scripts\celery.exe'

    $mailSmtpInUse = Test-PortInUse 1025
    $mailWebInUse = Test-PortInUse 8025
    $mailPidFile = Join-Path $RunDir 'mail.pid'
    if (($mailSmtpInUse.Occupied -or $mailWebInUse.Occupied) -and -not (Test-Path $mailPidFile)) {
        $holder = if ($mailWebInUse.Occupied) { $mailWebInUse } else { $mailSmtpInUse }
        Write-Host "  [REUSE] Port $($holder.Port) (DEV Email Capture) already active (PID $($holder.ProcessId) - $($holder.ProcessName))." -ForegroundColor DarkYellow
    } elseif (Test-Path (Join-Path $BackendDir 'app\modules\notifications\dev_mail_server.py')) {
        Start-TrackedBackgroundProcess `
            -Name 'DEV Email Capture & Web Inbox (1025/8025)' `
            -FilePath $VenvPython `
            -ArgumentList @('-m', 'app.modules.notifications.dev_mail_server', '--host', '127.0.0.1', '--smtp-port', '1025', '--web-port', '8025') `
            -WorkingDirectory $BackendDir `
            -LogFileName 'mail.log' `
            -PidFileName 'mail.pid' | Out-Null
    }

    $apiInUse = Test-PortInUse 8000
    $apiPidFile = Join-Path $RunDir 'backend.pid'
    if ($apiInUse.Occupied -and -not (Test-Path $apiPidFile)) {
        Write-Host "  [REUSE] Port 8000 (FastAPI Backend) already active (PID $($apiInUse.ProcessId) - $($apiInUse.ProcessName))." -ForegroundColor DarkYellow
    } elseif (Test-Path (Join-Path $BackendDir 'app\main.py')) {
        Start-TrackedBackgroundProcess `
            -Name 'FastAPI Backend API (8000)' `
            -FilePath $uvicornExe `
            -ArgumentList @('app.main:app', '--host', '0.0.0.0', '--port', '8000') `
            -WorkingDirectory $BackendDir `
            -LogFileName 'backend.log' `
            -PidFileName 'backend.pid' | Out-Null
    }

    $workerPidFile = Join-Path $RunDir 'worker.pid'
    $workerAlreadyRunning = $false
    if (Test-Path $workerPidFile) {
        $existingWorkerPid = (Get-Content $workerPidFile -Raw -ErrorAction SilentlyContinue).Trim()
        if ($existingWorkerPid -match '^\d+$' -and (Get-Process -Id ([int]$existingWorkerPid) -ErrorAction SilentlyContinue)) {
            $workerAlreadyRunning = $true
        }
    }
    if (-not $workerAlreadyRunning -and (Test-Path $celeryExe)) {
        Start-TrackedBackgroundProcess `
            -Name 'Celery Background Worker' `
            -FilePath $celeryExe `
            -ArgumentList @('-A', 'app.core.celery_app', 'worker', '--pool=solo', '-l', 'info', '-Q', 'default,publishing,ai_gen,sync') `
            -WorkingDirectory $BackendDir `
            -LogFileName 'worker.log' `
            -PidFileName 'worker.pid' | Out-Null
    }

    $pnpmExe = (Get-Command pnpm.cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -First 1)
    if (-not $pnpmExe) { $pnpmExe = (Get-Command pnpm -ErrorAction Stop).Source }

    $adminInUse = Test-PortInUse 3000
    $adminPidFile = Join-Path $RunDir 'web-admin.pid'
    if ($adminInUse.Occupied -and -not (Test-Path $adminPidFile)) {
        Write-Host "  [REUSE] Port 3000 (Admin Web Console) already active (PID $($adminInUse.ProcessId) - $($adminInUse.ProcessName))." -ForegroundColor DarkYellow
    } elseif (Test-Path (Join-Path $Root 'apps\web-admin\package.json')) {
        Start-TrackedBackgroundProcess `
            -Name 'Admin Web Console (3000)' `
            -FilePath $pnpmExe `
            -ArgumentList @('--filter', 'web-admin', 'dev', '--port', '3000') `
            -WorkingDirectory $Root `
            -LogFileName 'web-admin.log' `
            -PidFileName 'web-admin.pid' | Out-Null
    }

    $custInUse = Test-PortInUse 3001
    $custPidFile = Join-Path $RunDir 'web-customer.pid'
    if ($custInUse.Occupied -and -not (Test-Path $custPidFile)) {
        Write-Host "  [REUSE] Port 3001 (Customer Web Portal) already active (PID $($custInUse.ProcessId) - $($custInUse.ProcessName))." -ForegroundColor DarkYellow
    } elseif (Test-Path (Join-Path $Root 'apps\web-customer\package.json')) {
        Start-TrackedBackgroundProcess `
            -Name 'Customer Web Portal (3001)' `
            -FilePath $pnpmExe `
            -ArgumentList @('--filter', 'web-customer', 'dev', '--port', '3001') `
            -WorkingDirectory $Root `
            -LogFileName 'web-customer.log' `
            -PidFileName 'web-customer.pid' | Out-Null
    }

    Write-Host '  [WAIT] Verifying service startup health...' -ForegroundColor Cyan
    $mailOk = Wait-HttpHealthy -Url 'http://localhost:8025/livez' -TimeoutSeconds 15
    if ($mailOk) { Write-Host '  [HEALTHY] DEV Email Capture Web Inbox responding on :8025 (SMTP :1025)' -ForegroundColor Green }
    else { Write-Host '  [WARN] DEV Email Capture did not respond on :8025 (inspect logs/mail.log)' -ForegroundColor Yellow }
    $apiOk = Wait-HttpHealthy -Url 'http://localhost:8000/api/v1/health/live' -TimeoutSeconds 30
    if ($apiOk) { Write-Host '  [HEALTHY] FastAPI Backend responding on :8000' -ForegroundColor Green }
    else { Write-Host '  [WARN] FastAPI Backend did not respond within 30s (inspect logs/backend.log)' -ForegroundColor Yellow }

    if (Test-Path (Join-Path $Root 'apps\web-admin\package.json')) {
        $adminOk = Wait-HttpHealthy -Url 'http://localhost:3000' -TimeoutSeconds 45
        if ($adminOk) { Write-Host '  [HEALTHY] Admin Web Console responding on :3000' -ForegroundColor Green }
        else { Write-Host '  [WARN] Admin Web Console still compiling (inspect logs/web-admin.log)' -ForegroundColor Yellow }
    }
    if (Test-Path (Join-Path $Root 'apps\web-customer\package.json')) {
        $custOk = Wait-HttpHealthy -Url 'http://localhost:3001' -TimeoutSeconds 45
        if ($custOk) { Write-Host '  [HEALTHY] Customer Web Portal responding on :3001' -ForegroundColor Green }
        else { Write-Host '  [WARN] Customer Web Portal still compiling (inspect logs/web-customer.log)' -ForegroundColor Yellow }
    }

    Show-Dashboard

    if ($OpenBrowser -and -not $NoBrowser -and -not $SkipBrowserOpen) {
        Start-Process 'http://localhost:3001'
    }
}

function Start-FullDockerStack {
    Write-Host "`n[DOCKER] Building and starting all 7 containerized services..." -ForegroundColor Cyan
    if (-not (Test-DockerAvailable)) {
        throw 'Docker Engine is required for -DockerAll.'
    }
    $composeBase = Get-ComposeBaseArgs
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('up', '-d', '--build', '--wait')) | Out-Null
    Write-Host '  [ALEMBIC] Applying database migrations inside backend container...' -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'backend', 'alembic', '-c', '/app/apps/backend/alembic.ini', 'upgrade', 'head')) | Out-Null
    Show-Dashboard
}

function Stop-AllLocalServices {
    Write-Host '[Stop] Terminating tracked local platform processes...' -ForegroundColor Cyan
    if (Test-Path $RunDir) {
        $pidFiles = Get-ChildItem -Path $RunDir -Filter '*.pid' -ErrorAction SilentlyContinue
        foreach ($file in $pidFiles) {
            $raw = Get-Content $file.FullName -Raw -ErrorAction SilentlyContinue
            if ($raw -and ($raw.Trim() -match '^\d+$')) {
                $pidInt = [int]$raw.Trim()
                $proc = Get-Process -Id $pidInt -ErrorAction SilentlyContinue
                if ($proc) {
                    Write-Host "  [STOP] Terminating '$($proc.ProcessName)' tree (PID: $pidInt) from $($file.Name)" -ForegroundColor Yellow
                    Stop-ProcessTree -ProcessId $pidInt
                }
            }
            Remove-Item $file.FullName -Force -ErrorAction SilentlyContinue
        }
    }

    if ($StopDocker -or $DockerAll) {
        if (Test-DockerAvailable) {
            Write-Host '  [DOCKER] Stopping Docker Compose stack...' -ForegroundColor Cyan
            $composeBase = Get-ComposeBaseArgs
            Invoke-External -Executable 'docker' -Arguments ($composeBase + @('stop')) | Out-Null
            Write-Host '  [PASS] Docker Compose containers stopped.' -ForegroundColor Green
        }
    }
    Write-Host '[Stop] Shutdown sequence complete.' -ForegroundColor Green
}

function Show-PlatformStatus {
    Show-Banner 'Service Status Inspector'
    $endpoints = @(
        @{ Name = 'FastAPI Backend API'; Port = 8000; Url = 'http://localhost:8000/api/v1/health/ready' },
        @{ Name = 'Admin Web Console'; Port = 3000; Url = 'http://localhost:3000' },
        @{ Name = 'Customer Web Portal'; Port = 3001; Url = 'http://localhost:3001' },
        @{ Name = 'DEV Mail SMTP'; Port = 1025; Url = $null },
        @{ Name = 'DEV Mail Web Inbox'; Port = 8025; Url = 'http://localhost:8025/livez' },
        @{ Name = 'PostgreSQL 16 (DB)'; Port = 5432; Url = $null },
        @{ Name = 'Redis 7.2 (Broker)'; Port = 6379; Url = $null },
        @{ Name = 'Silo / MinIO S3'; Port = 9000; Url = 'http://localhost:9000/minio/health/live' }
    )

    Write-Host '  HOST PORT & HTTP PROBE STATUS:' -ForegroundColor White
    foreach ($ep in $endpoints) {
        $info = Test-PortInUse $ep.Port
        if ($info.Occupied) {
            $statusStr = "LISTENING (PID: $($info.ProcessId) - $($info.ProcessName))"
            $color = 'Green'
            if ($ep.Url) {
                try {
                    $resp = Invoke-WebRequest -Uri $ep.Url -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
                    $statusStr += " [HTTP $($resp.StatusCode)]"
                } catch {
                    $statusStr += ' [NOT READY]'
                    $color = 'Yellow'
                }
            }
            Write-Host "    $($ep.Name.PadRight(24)) Port: $($ep.Port.ToString().PadRight(6)) $statusStr" -ForegroundColor $color
        } else {
            Write-Host "    $($ep.Name.PadRight(24)) Port: $($ep.Port.ToString().PadRight(6)) STOPPED" -ForegroundColor DarkGray
        }
    }

    $workerPidFile = Join-Path $RunDir 'worker.pid'
    if (Test-Path $workerPidFile) {
        $wPid = (Get-Content $workerPidFile -Raw).Trim()
        $wProc = Get-Process -Id ([int]$wPid) -ErrorAction SilentlyContinue
        if ($wProc) {
            Write-Host "    $('Celery Local Worker'.PadRight(24)) PID: $($wPid.PadRight(7)) RUNNING ($($wProc.ProcessName))" -ForegroundColor Green
        } else {
            Write-Host "    $('Celery Local Worker'.PadRight(24)) PID: $($wPid.PadRight(7)) STALE PID FILE" -ForegroundColor Yellow
        }
    }

    if (Test-DockerAvailable) {
        Write-Host "`n  DOCKER COMPOSE CONTAINERS:" -ForegroundColor White
        $composeBase = Get-ComposeBaseArgs
        $res = Invoke-External -Executable 'docker' -Arguments ($composeBase + @('ps', '--format', 'table {{.Name}}\t{{.Status}}\t{{.Ports}}')) -Quiet -AllowFailure
        if ($res.ExitCode -eq 0 -and $res.Output) {
            $res.Output | ForEach-Object { Write-Host "    $_" -ForegroundColor Gray }
        } else {
            Write-Host '    No active compose containers.' -ForegroundColor DarkGray
        }
    }
    Write-Host ''
}

function Show-PlatformLogs {
    $localLogMap = @{
        'backend'      = Join-Path $LogsDir 'backend.log'
        'worker'       = Join-Path $LogsDir 'worker.log'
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
    Show-Banner 'Quality Gates & Unit/Integration Tests'
    Test-Prerequisites
    Initialize-PythonEnvironment
    Initialize-FrontendDependencies
    $env:PYTHONPATH = $BackendDir

    Ensure-Directory (Join-Path $Root 'reports\e2e\evidence')
    $unitJunit = Join-Path $Root 'reports\e2e\evidence\backend-unit-junit.xml'

    Write-Host "`n[Test 1/5] Python Ruff lint & format check..." -ForegroundColor Cyan
    $ruffExe = Join-Path $VenvDir 'Scripts\ruff.exe'
    Invoke-External -Executable $ruffExe -Arguments @('check', 'apps/backend', 'scripts') | Out-Null
    Invoke-External -Executable $ruffExe -Arguments @('format', '--check', 'apps/backend', 'scripts') | Out-Null
    Write-Host '  [PASS] Ruff checks clean.' -ForegroundColor Green

    Write-Host "`n[Test 2/5] Backend Pytest unit & integration suite..." -ForegroundColor Cyan
    $pytestExe = Join-Path $VenvDir 'Scripts\pytest.exe'
    Invoke-External -Executable $pytestExe -Arguments @('apps/backend/tests', '--ignore=apps/backend/tests/e2e', '-v', "--junitxml=$unitJunit") | Out-Null

    if (Test-Path (Join-Path $Root 'package.json')) {
        Write-Host "`n[Test 3/5] TypeScript type-check & lint..." -ForegroundColor Cyan
        Invoke-External -Executable 'pnpm' -Arguments @('lint') | Out-Null
        Invoke-External -Executable 'pnpm' -Arguments @('type-check') | Out-Null

        Write-Host "`n[Test 4/5] Frontend unit/component tests..." -ForegroundColor Cyan
        Invoke-External -Executable 'pnpm' -Arguments @('test') | Out-Null
    }

    if (Test-Path (Join-Path $Root 'cspell.json')) {
        Write-Host "`n[Test 5/5] cSpell dictionary check..." -ForegroundColor Cyan
        Invoke-External -Executable 'pnpm' -Arguments @('cspell') | Out-Null
    }
    Write-Host "`n[PASS] All quality gates & tests passed!" -ForegroundColor Green
}

function Invoke-FullStackE2E {
    Show-Banner 'Full-Stack E2E Automation & HTML Report'
    Test-Prerequisites -RequireDocker
    Initialize-EnvFile
    Start-InfrastructureServices
    Initialize-PythonEnvironment
    Initialize-FrontendDependencies
    Invoke-Migrations

    $env:PYTHONPATH = $BackendDir
    Ensure-Directory (Join-Path $Root 'reports\e2e')
    $evidenceDir = Join-Path $Root 'reports\e2e\evidence'
    Ensure-Directory $evidenceDir
    Ensure-Directory (Join-Path $evidenceDir 'screenshots')

    $apiWasUp = Wait-HttpHealthy -Url 'http://localhost:8000/api/v1/health/ready' -TimeoutSeconds 2
    $adminWasUp = Wait-HttpHealthy -Url 'http://localhost:3000' -TimeoutSeconds 2
    $custWasUp = Wait-HttpHealthy -Url 'http://localhost:3001' -TimeoutSeconds 2
    $mailWasUp = Wait-HttpHealthy -Url 'http://localhost:8025/livez' -TimeoutSeconds 2
    $startedByE2E = $false

    if (-not ($apiWasUp -and $adminWasUp -and $custWasUp)) {
        Write-Host "`n[E2E Prep] Starting local API, Celery Worker, and Next.js portals for E2E..." -ForegroundColor Cyan
        Start-LocalApplications -SkipBrowserOpen
        $startedByE2E = $true
    } else {
        if (-not $mailWasUp -and (Test-Path (Join-Path $BackendDir 'app\modules\notifications\dev_mail_server.py'))) {
            $mailSmtp = Test-PortInUse 1025
            $mailWeb = Test-PortInUse 8025
            if (-not $mailSmtp.Occupied -and -not $mailWeb.Occupied) {
                Start-TrackedBackgroundProcess `
                    -Name 'DEV Email Capture & Web Inbox (1025/8025)' `
                    -FilePath $VenvPython `
                    -ArgumentList @('-m', 'app.modules.notifications.dev_mail_server', '--host', '127.0.0.1', '--smtp-port', '1025', '--web-port', '8025') `
                    -WorkingDirectory $BackendDir `
                    -LogFileName 'mail.log' `
                    -PidFileName 'mail.pid' | Out-Null
                Start-Sleep -Seconds 1
                $startedByE2E = $true
            }
        }
        # Ensure at least one Celery worker responds on broker (start local worker if none)
        $celeryExe = Join-Path $VenvDir 'Scripts\celery.exe'
        if (Test-Path $celeryExe) {
            $pingRes = Invoke-External -Executable $celeryExe -Arguments @('-A', 'app.core.celery_app', 'inspect', 'ping', '--timeout', '3') -Quiet -AllowFailure
            if ($pingRes.ExitCode -ne 0) {
                Start-TrackedBackgroundProcess `
                    -Name 'Celery Background Worker' `
                    -FilePath $celeryExe `
                    -ArgumentList @('-A', 'app.core.celery_app', 'worker', '--pool=solo', '-l', 'info', '-Q', 'default,publishing,ai_gen,sync') `
                    -WorkingDirectory $BackendDir `
                    -LogFileName 'worker.log' `
                    -PidFileName 'worker.pid' | Out-Null
                Start-Sleep -Seconds 3
                $startedByE2E = $true
            }
        }
    }

    try {
        Write-Host "`n[E2E Prep] Ensuring deterministic E2E Platform Admin user..." -ForegroundColor Cyan
        $ensureAdmin = Join-Path $Root 'scripts\testing\ensure_e2e_admin.py'
        Invoke-External -Executable $VenvPython -Arguments @($ensureAdmin, 'admin@damco.example.com', 'AdminPass123!') | Out-Null

        Write-Host "`n[E2E 1/3] Running Backend Real-Service E2E Suite (DB + Redis + Celery + Silo + FastAPI)..." -ForegroundColor Cyan
        $pytestExe = Join-Path $VenvDir 'Scripts\pytest.exe'
        $backendJunit = Join-Path $evidenceDir 'backend-e2e-junit.xml'
        $env:E2E_EVIDENCE_DIR = $evidenceDir
        Invoke-External -Executable $pytestExe -Arguments @(
            'apps/backend/tests/e2e',
            '-v',
            "--junitxml=$backendJunit"
        ) | Out-Null

        if (Test-Path (Join-Path $Root 'playwright.config.ts')) {
            Write-Host "`n[E2E 2/3] Running Frontend + Full-Stack Playwright E2E Suite..." -ForegroundColor Cyan
            $env:PLAYWRIGHT_JUNIT_OUTPUT_NAME = (Join-Path $evidenceDir 'playwright-junit.xml')
            Invoke-External -Executable 'pnpm' -Arguments @('test:e2e') | Out-Null
        }
    } finally {
        $reportGenerator = Join-Path $Root 'scripts\testing\generate_e2e_report.py'
        if (Test-Path $reportGenerator) {
            Write-Host "`n[E2E 3/3] Generating Unified HTML Evidence Report..." -ForegroundColor Cyan
            Invoke-External -Executable $VenvPython -Arguments @($reportGenerator) | Out-Null
            $reportPath = Join-Path $Root 'reports\e2e\e2e_report.html'
            Write-Host "  [REPORT READY] $reportPath" -ForegroundColor Green
            if ($OpenBrowser -and -not $NoBrowser -and (Test-Path $reportPath)) {
                Start-Process $reportPath
            }
        }
        if ($startedByE2E) {
            Write-Host "`n[E2E Cleanup] Stopping temporary local E2E processes..." -ForegroundColor Cyan
            Stop-AllLocalServices
        }
    }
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
        Write-Host '  [NOTICE] DB container not running; skipping pre-deploy backup.' -ForegroundColor Yellow
        return ''
    }

    try {
        $containerTmp = "/tmp/backup_$timestamp.sql"
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'pg_dump', '-U', $pgUser, '-d', $pgDb, '-f', $containerTmp)) -Quiet | Out-Null
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('cp', "db:$containerTmp", $destFile)) -Quiet | Out-Null
        Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'rm', '-f', $containerTmp)) -Quiet -AllowFailure | Out-Null
        Write-Host "  [PASS] Backup saved (UTF-8): $destFile" -ForegroundColor Green
        return $destFile
    } catch {
        Write-Host "  [WARNING] Backup failed: $_" -ForegroundColor Yellow
        if (-not $Force) {
            throw 'Halting to prevent unbacked database mutation. Pass -Force to override.'
        }
        return ''
    }
}

function Invoke-Deploy {
    $isProd = ($TargetEnv -eq 'prod' -or $TargetEnv -eq 'local')
    $envLabel = if ($TargetEnv -eq 'local') { 'Production VPS' } else { "$($TargetEnv.ToUpper())" }
    Show-Banner "$envLabel Deployment"
    Test-Prerequisites -RequireDocker
    $envPath = Resolve-EnvFilePath -ProductionPreferred:$isProd
    if (-not $envPath) {
        throw "No resolved environment file found for TargetEnv='$TargetEnv'! Cannot deploy safely."
    }
    if ($TargetEnv -eq 'prod' -and -not $Force) {
        $confirmProd = Read-Host "Confirm PROD deployment using '$envPath'? Type DEPLOY-PROD to continue"
        if ($confirmProd -ne 'DEPLOY-PROD') {
            throw 'PROD deployment aborted: confirmation phrase mismatch.'
        }
    }
    Write-Host "  [ENV] Target: $($TargetEnv.ToUpper()) | Config: $envPath" -ForegroundColor Green

    if (-not $SkipBackup) {
        Invoke-DatabaseBackup -ProductionPreferred:$isProd | Out-Null
    }

    $composeBase = Get-ComposeBaseArgs -ProductionPreferred:$isProd
    Write-Host "`n[Deploy 1/4] Starting DB, Redis, and Silo S3..." -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('up', '-d', '--wait', 'db', 'redis', 'minio')) | Out-Null

    Write-Host "`n[Deploy 2/4] Building runtime images..." -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('build', 'backend', 'worker', 'beat', 'web-admin', 'web-customer')) | Out-Null

    Write-Host "`n[Deploy 3/4] Running expand-and-contract Alembic migrations..." -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('run', '--rm', 'backend', 'alembic', '-c', '/app/apps/backend/alembic.ini', 'upgrade', 'head')) | Out-Null

    Write-Host "`n[Deploy 4/4] Performing rolling restart across all services..." -ForegroundColor Cyan
    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('up', '-d', '--remove-orphans', '--wait')) | Out-Null

    Invoke-HealthCheck
}

function Invoke-HealthCheck {
    Write-Host "`n[Health] Verifying live HTTP endpoints..." -ForegroundColor Cyan
    $checks = @(
        @{ Name = 'Backend Liveness'; Url = 'http://localhost:8000/api/v1/health/live' },
        @{ Name = 'Backend Readiness'; Url = 'http://localhost:8000/api/v1/health/ready' },
        @{ Name = 'Silo/MinIO S3 Live'; Url = 'http://localhost:9000/minio/health/live' },
        @{ Name = 'Web Admin Portal'; Url = 'http://localhost:3000' },
        @{ Name = 'Web Customer Portal'; Url = 'http://localhost:3001' }
    )
    $allOk = $true
    foreach ($c in $checks) {
        if (Wait-HttpHealthy -Url $c.Url -TimeoutSeconds 20) {
            Write-Host "  [HEALTHY] $($c.Name) ($($c.Url))" -ForegroundColor Green
        } else {
            Write-Host "  [UNHEALTHY] $($c.Name) ($($c.Url))" -ForegroundColor Red
            $allOk = $false
        }
    }
    if (-not $allOk) {
        throw 'One or more health probes failed.'
    }
    Write-Host '[PASS] All services passed health verification.' -ForegroundColor Green
}

function Invoke-Rollback {
    Show-Banner 'Production Rollback Recovery'
    if (-not (Test-DockerAvailable)) {
        throw 'Docker Engine is required for rollback.'
    }
    $composeBase = Get-ComposeBaseArgs -ProductionPreferred

    $targetBackup = $BackupFile
    if (-not $targetBackup -and (Test-Path $BackupDir)) {
        $latest = Get-ChildItem -Path $BackupDir -Filter 'db_backup_*.sql' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($latest) { $targetBackup = $latest.FullName }
    }

    if ($targetBackup -and (Test-Path $targetBackup)) {
        if (-not $Force) {
            $confirm = Read-Host "Restore SQL snapshot '$targetBackup'? Type YES to confirm"
            if ($confirm -ne 'YES') {
                Write-Host '[Rollback] SQL restore skipped by operator.' -ForegroundColor Yellow
                $targetBackup = ''
            }
        }
        if ($targetBackup) {
            $envPath = Resolve-EnvFilePath -ProductionPreferred
            $envMap = Read-EnvMap $envPath
            $pgUser = if ($envMap.ContainsKey('POSTGRES_USER')) { $envMap['POSTGRES_USER'] } else { 'postgres' }
            $pgDb = if ($envMap.ContainsKey('POSTGRES_DB')) { $envMap['POSTGRES_DB'] } else { 'marketing_platform' }
            Invoke-External -Executable 'docker' -Arguments ($composeBase + @('up', '-d', '--wait', 'db')) | Out-Null
            Invoke-External -Executable 'docker' -Arguments ($composeBase + @('cp', $targetBackup, 'db:/tmp/restore.sql')) -Quiet | Out-Null
            Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'psql', '-U', $pgUser, '-d', $pgDb, '-f', '/tmp/restore.sql')) -Quiet | Out-Null
            Invoke-External -Executable 'docker' -Arguments ($composeBase + @('exec', '-T', 'db', 'rm', '-f', '/tmp/restore.sql')) -Quiet -AllowFailure | Out-Null
            Write-Host "  [PASS] Restored database from $targetBackup" -ForegroundColor Green
        }
    } else {
        Write-Host '  [NOTICE] No SQL backup specified or found; performing container restart rollback.' -ForegroundColor Yellow
    }

    Invoke-External -Executable 'docker' -Arguments ($composeBase + @('up', '-d', '--remove-orphans', '--wait')) | Out-Null
    Invoke-HealthCheck
}

function Invoke-Clean {
    Stop-AllLocalServices
    foreach ($dir in @($RunDir, $LogsDir, (Join-Path $Root '.ruff_cache'), (Join-Path $BackendDir '.ruff_cache'), (Join-Path $BackendDir '.pytest_cache'))) {
        if (Test-Path $dir) {
            Remove-Item -Recurse -Force $dir
            Write-Host "  [CLEAN] Removed $dir" -ForegroundColor Green
        }
    }
    Get-ChildItem -Path $Root -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
    Write-Host '[CLEAN] Workspace state cleaned.' -ForegroundColor Green
}

# ── Main Dispatcher ────────────────────────────────────────────────────────────
Push-Location $Root
try {
    switch ($Action) {
        'start' {
            Show-Banner 'Local Platform Orchestrator'
            Test-Prerequisites
            Initialize-EnvFile
            if ($DockerAll) {
                Start-FullDockerStack
            } else {
                Start-InfrastructureServices
                Initialize-PythonEnvironment
                Initialize-FrontendDependencies
                Invoke-Migrations
                Invoke-DefaultSeed
                Start-LocalApplications
            }
        }
        'infra' {
            Show-Banner 'Infrastructure Bootstrap'
            Test-Prerequisites -RequireDocker
            Initialize-EnvFile
            $DockerInfra = $true
            Start-InfrastructureServices
        }
        'migrate' {
            Show-Banner 'Database Migration Runner'
            Initialize-PythonEnvironment
            Invoke-Migrations
        }
        'seed' {
            Show-Banner 'Dev & Sandbox Role Account Seeder'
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
            Start-Sleep -Seconds 2
            if ($DockerAll) {
                Start-FullDockerStack
            } else {
                Test-Prerequisites
                Initialize-EnvFile
                Start-InfrastructureServices
                Initialize-PythonEnvironment
                Initialize-FrontendDependencies
                Invoke-Migrations
                Start-LocalApplications
            }
        }
        'validate' {
            $validateScript = Join-Path $Root 'scripts\validate_infrastructure.ps1'
            Invoke-External -Executable 'powershell' -Arguments @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $validateScript) | Out-Null
        }
        'test' {
            Invoke-QualityAndUnitTests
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
            Invoke-DatabaseBackup -ProductionPreferred | Out-Null
        }
        'health' {
            Invoke-HealthCheck
        }
        'rollback' {
            Invoke-Rollback
        }
    }
} finally {
    Pop-Location
}
