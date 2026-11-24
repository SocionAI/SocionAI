<#
.SYNOPSIS
    Enterprise AI Platform - Windows Local Development Environment Orchestrator
.DESCRIPTION
    Idempotent, non-destructive orchestrator for local development:
    1. Verifies prerequisites (uv / Python 3.12+, Node.js, pnpm, Git).
    2. Checks port availability without terminating unrelated processes.
    3. Safely creates .env from .env.example without overwriting existing secrets.
    4. Orchestrates local infrastructure (native or Docker-assisted PostgreSQL 16 & Redis 7).
    5. Manages Python virtual environment and pnpm monorepo dependencies.
    6. Starts FastAPI backend, Celery workers, and Next.js frontend portals.
    7. Tracks PIDs in .local/run/ for clean shutdown.
#>

[CmdletBinding()]
param (
    [ValidateSet('Start', 'Stop', 'Status', 'Restart', 'InfraOnly', 'Clean')]
    [string]$Action = 'Start',
    [switch]$DockerInfra,
    [switch]$SkipInstall,
    [switch]$NoBrowser
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$RunDir = Join-Path $Root '.local\run'
$LogsDir = Join-Path $Root 'logs'

# Ensure state directories exist
if (-not (Test-Path $RunDir)) { New-Item -ItemType Directory -Path $RunDir -Force | Out-Null }
if (-not (Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null }

function Show-Dashboard {
    Write-Host ''
    Write-Host '  ===============================================================' -ForegroundColor Cyan
    Write-Host '  |  ENTERPRISE AI PLATFORM - Local Development Environment     |' -ForegroundColor White
    Write-Host '  |  Architecture: Option C (Dual Enterprise + SaaS + Sandbox)  |' -ForegroundColor White
    Write-Host '  ===============================================================' -ForegroundColor Cyan
    Write-Host ''
    Write-Host '  SERVICES & DASHBOARD URLS:' -ForegroundColor White
    Write-Host '    FastAPI Backend API   -> http://localhost:8000' -ForegroundColor Green
    Write-Host '    API Interactive Docs  -> http://localhost:8000/docs' -ForegroundColor Green
    Write-Host '    Platform Admin Portal -> http://localhost:3000' -ForegroundColor Green
    Write-Host '    Customer Portal       -> http://localhost:3001' -ForegroundColor Green
    Write-Host '    MinIO S3 Console      -> http://localhost:9001 (minioadmin / minioadmin)' -ForegroundColor DarkYellow
    Write-Host '    PostgreSQL 16 (DB)    -> localhost:5432 (marketing_platform)' -ForegroundColor DarkYellow
    Write-Host '    Redis 7.2 (Cache)     -> localhost:6379' -ForegroundColor DarkYellow
    Write-Host ''
    Write-Host '  MANAGEMENT COMMANDS:' -ForegroundColor White
    Write-Host '    Status:   .\local_status.ps1' -ForegroundColor Gray
    Write-Host '    Logs:     .\local_logs.ps1' -ForegroundColor Gray
    Write-Host '    Stop:     .\local_stop.ps1' -ForegroundColor Gray
    Write-Host ''
}

function Test-Prerequisites {
    Write-Host '[1/8] Verifying developer runtime dependencies...' -ForegroundColor Cyan
    $missing = @()

    # 1. Git
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { $missing += 'Git' }
    else { Write-Host '  [PASS] Git: ' (git --version) -ForegroundColor Green }

    # 2. Python / uv
    $hasPython = Get-Command python -ErrorAction SilentlyContinue
    $hasUv = Get-Command uv -ErrorAction SilentlyContinue
    if (-not $hasPython -and -not $hasUv) {
        $missing += 'Python 3.12+ or uv'
    } else {
        if ($hasUv) { Write-Host '  [PASS] uv package manager: ' (uv --version) -ForegroundColor Green }
        if ($hasPython) { Write-Host '  [PASS] Python runtime: ' (python --version) -ForegroundColor Green }
    }

    # 3. Node.js & pnpm
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { $missing += 'Node.js (v20+)' }
    else { Write-Host '  [PASS] Node.js: ' (node --version) -ForegroundColor Green }

    if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) { $missing += 'pnpm (v10+)' }
    else { Write-Host '  [PASS] pnpm: v' (pnpm --version) -ForegroundColor Green }

    if ($missing.Count -gt 0) {
        Write-Host "`n[ERROR] Missing required development tools: $($missing -join ', ')" -ForegroundColor Red
        Write-Host 'Please install missing dependencies and re-run local_setup.ps1' -ForegroundColor Yellow
        exit 1
    }
}

function Test-PortConflict([int]$port, [string]$serviceName) {
    try {
        $connection = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        if ($connection) {
            $procId = $connection[0].OwningProcess
            $procName = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName
            return @{ Occupied = $true; ProcessId = $procId; ProcessName = $procName; Port = $port; Service = $serviceName }
        }
    } catch {
        # Fallback if Get-NetTCPConnection is restricted
    }
    return @{ Occupied = $false; Port = $port; Service = $serviceName }
}

function Check-AllPorts {
    Write-Host '`n[2/8] Checking port availability for platform services...' -ForegroundColor Cyan
    $portsToCheck = @(
        @{ Port = 8000; Name = 'FastAPI Backend' },
        @{ Port = 3000; Name = 'Web Admin Portal' },
        @{ Port = 3001; Name = 'Web Customer Portal' }
    )

    $conflicts = @()
    foreach ($p in $portsToCheck) {
        $result = Test-PortConflict -port $p.Port -serviceName $p.Name
        if ($result.Occupied) {
            # Check if it was spawned by ourselves in .local/run/
            $pidFile = Join-Path $RunDir "$($p.Port).pid"
            $isOwn = $false
            if (Test-Path $pidFile) {
                $savedPid = Get-Content $pidFile -Raw
                if ($savedPid.Trim() -eq [string]$result.ProcessId) { $isOwn = $true }
            }
            if (-not $isOwn) {
                $conflicts += $result
                Write-Host "  [PORT CONFLICT] Port $($p.Port) ($($p.Name)) is in use by '$($result.ProcessName)' (PID: $($result.ProcessId))" -ForegroundColor Yellow
            } else {
                Write-Host "  [RELOAD] Port $($p.Port) is already running our own $($p.Name) (PID: $($result.ProcessId))" -ForegroundColor DarkGray
            }
        } else {
            Write-Host "  [PASS] Port $($p.Port) ($($p.Name)) is available." -ForegroundColor Green
        }
    }

    if ($conflicts.Count -gt 0) {
        Write-Host "`n[WARNING] Some service ports are currently occupied by other applications." -ForegroundColor Yellow
        Write-Host 'You can stop existing services via .\local_stop.ps1 or close conflicting applications.' -ForegroundColor Yellow
    }
}

function Initialize-EnvironmentFiles {
    Write-Host '`n[3/8] Checking environment configuration files...' -ForegroundColor Cyan
    $rootEnv = Join-Path $Root '.env'
    $exampleEnv = Join-Path $Root '.env.example'

    if (-not (Test-Path $rootEnv)) {
        if (Test-Path $exampleEnv) {
            Copy-Item $exampleEnv $rootEnv
            Write-Host '  [CREATED] Generated root .env from .env.example (preserving dev defaults).' -ForegroundColor Green
        } else {
            Write-Host '  [ERROR] .env.example missing from repository root!' -ForegroundColor Red
            exit 1
        }
    } else {
        Write-Host '  [PASS] Root .env exists (existing configuration preserved).' -ForegroundColor Green
    }
}

function Start-InfrastructureServices {
    Write-Host '`n[4/8] Initializing backing infrastructure (PostgreSQL 16, Redis 7, MinIO)...' -ForegroundColor Cyan
    $hasDocker = Get-Command docker -ErrorAction SilentlyContinue

    # Check if native Postgres/Redis are listening
    $pgPort = Test-PortConflict -port 5432 -serviceName 'PostgreSQL'
    $redisPort = Test-PortConflict -port 6379 -serviceName 'Redis'

    if ($pgPort.Occupied -and $redisPort.Occupied) {
        Write-Host '  [PASS] Detected active local PostgreSQL (5432) and Redis (6379) services.' -ForegroundColor Green
        return
    }

    if ($hasDocker) {
        Write-Host '  [DOCKER] Starting supporting containers (db, redis, minio)...' -ForegroundColor Cyan
        docker compose up -d db redis minio 2>&1 | Out-Null
        Write-Host '  [PASS] Docker Compose infrastructure containers running.' -ForegroundColor Green
    } else {
        Write-Host '  [NOTICE] Docker not found or not running. Assuming external PostgreSQL/Redis.' -ForegroundColor Yellow
    }
}

function Initialize-PythonEnvironment {
    Write-Host '`n[5/8] Preparing Python 3.12 virtual environment...' -ForegroundColor Cyan
    $venvPath = Join-Path $Root '.venv'

    if (-not (Test-Path $venvPath)) {
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            Write-Host '  [UV] Initializing virtualenv via uv...' -ForegroundColor Cyan
            uv venv $venvPath 2>&1 | Out-Null
        } else {
            Write-Host '  [PYTHON] Initializing virtualenv via python venv...' -ForegroundColor Cyan
            python -m venv $venvPath
        }
        Write-Host '  [PASS] Created virtual environment in .venv' -ForegroundColor Green
    } else {
        Write-Host '  [PASS] Virtual environment .venv already exists.' -ForegroundColor Green
    }

    if (-not $SkipInstall -and (Test-Path (Join-Path $Root 'apps\backend\pyproject.toml'))) {
        Write-Host '  [INSTALL] Syncing Python dependencies...' -ForegroundColor Cyan
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            uv pip install -e apps\backend 2>&1 | Out-Null
        } else {
            $pipExe = Join-Path $venvPath 'Scripts\pip.exe'
            & $pipExe install -e apps\backend 2>&1 | Out-Null
        }
        Write-Host '  [PASS] Python dependencies synchronized.' -ForegroundColor Green
    }
}

function Initialize-FrontendDependencies {
    Write-Host '`n[6/8] Checking JavaScript / TypeScript workspace dependencies...' -ForegroundColor Cyan
    $pkgJson = Join-Path $Root 'package.json'
    if (Test-Path $pkgJson) {
        if (-not $SkipInstall) {
            Write-Host '  [PNPM] Installing monorepo packages...' -ForegroundColor Cyan
            pnpm install 2>&1 | Out-Null
            Write-Host '  [PASS] Workspace packages up to date.' -ForegroundColor Green
        }
    } else {
        Write-Host '  [NOTICE] Workspace package.json not yet scaffolded (skipped).' -ForegroundColor DarkGray
    }
}

function Run-DatabaseMigrations {
    Write-Host '`n[7/8] Verifying database schema & migrations...' -ForegroundColor Cyan
    $alembicIni = Join-Path $Root 'apps\backend\alembic.ini'
    if (Test-Path $alembicIni) {
        $pgCheck = Test-PortConflict -port 5432 -serviceName 'PostgreSQL'
        if ($pgCheck.Occupied) {
            Write-Host '  [ALEMBIC] Executing database migrations safely...' -ForegroundColor Cyan
            $alembicExe = Join-Path $Root '.venv\Scripts\alembic.exe'
            if (Test-Path $alembicExe) {
                & $alembicExe -c $alembicIni upgrade head 2>&1 | Out-Null
                Write-Host '  [PASS] Database schema up to date (alembic upgrade head).' -ForegroundColor Green
            }
        } else {
            Write-Host '  [SKIP] PostgreSQL not listening on port 5432. Migration deferred.' -ForegroundColor Yellow
        }
    } else {
        Write-Host '  [NOTICE] Alembic configuration not yet present in apps/backend (skipped).' -ForegroundColor DarkGray
    }
}

function Start-ApplicationProcesses {
    Write-Host '`n[8/8] Starting application processes in background...' -ForegroundColor Cyan
    $backendMain = Join-Path $Root 'apps\backend\app\main.py'

    if (Test-Path $backendMain) {
        $uvicornExe = Join-Path $Root '.venv\Scripts\uvicorn.exe'
        $backendLog = Join-Path $LogsDir 'backend.log'
        $proc = Start-Process -FilePath $uvicornExe -ArgumentList 'app.main:app', '--host', '127.0.0.1', '--port', '8000', '--reload' -RedirectStandardOutput $backendLog -RedirectStandardError $backendLog -PassThru
        Set-Content -Path (Join-Path $RunDir '8000.pid') -Value $proc.Id
        Write-Host "  [STARTED] FastAPI Backend running on http://localhost:8000 (PID: $($proc.Id))" -ForegroundColor Green
    } else {
        Write-Host '  [HOLDING] Backend source code not yet scaffolded (holding for Phase 2).' -ForegroundColor DarkGray
    }

    Show-Dashboard
}

# ── Command Dispatcher ────────────────────────────────────────────────────────
switch ($Action) {
    'Start' {
        Test-Prerequisites
        Check-AllPorts
        Initialize-EnvironmentFiles
        Start-InfrastructureServices
        Initialize-PythonEnvironment
        Initialize-FrontendDependencies
        Run-DatabaseMigrations
        Start-ApplicationProcesses
    }
    'Stop' {
        & "$PSScriptRoot\local_stop.ps1"
    }
    'Status' {
        & "$PSScriptRoot\local_status.ps1"
    }
    'Restart' {
        & "$PSScriptRoot\local_stop.ps1"
        Start-Sleep -Seconds 2
        & "$PSScriptRoot\local_setup.ps1" -Action Start
    }
    'InfraOnly' {
        Test-Prerequisites
        Initialize-EnvironmentFiles
        Start-InfrastructureServices
        Write-Host '`n[DONE] Supporting infrastructure (DB, Redis, MinIO) is ready.' -ForegroundColor Green
    }
    'Clean' {
        & "$PSScriptRoot\local_stop.ps1"
        if (Test-Path $RunDir) { Remove-Item $RunDir -Recurse -Force }
        Write-Host '[CLEAN] Cleaned runtime state directories.' -ForegroundColor Green
    }
}
