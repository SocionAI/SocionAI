<#
.SYNOPSIS
    Real-time status diagnostic inspector for local platform services.
#>

[CmdletBinding()]
param ()

$ErrorActionPreference = 'Continue'
$Root = $PSScriptRoot
$RunDir = Join-Path $Root '.local\run'

Write-Host ''
Write-Host '  ===============================================================' -ForegroundColor Cyan
Write-Host '  |     ENTERPRISE AI PLATFORM - Service Status Inspector        |' -ForegroundColor White
Write-Host '  ===============================================================' -ForegroundColor Cyan
Write-Host ''

$services = @(
    @{ Name = 'FastAPI Backend API'; Port = 8000; HealthUrl = 'http://localhost:8000/api/v1/health/live' },
    @{ Name = 'Web Admin Portal'; Port = 3000; HealthUrl = 'http://localhost:3000' },
    @{ Name = 'Web Customer Portal'; Port = 3001; HealthUrl = 'http://localhost:3001' },
    @{ Name = 'PostgreSQL 16 (DB)'; Port = 5432; HealthUrl = $null },
    @{ Name = 'Redis 7.2 (Cache)'; Port = 6379; HealthUrl = $null },
    @{ Name = 'MinIO Media Storage'; Port = 9000; HealthUrl = 'http://localhost:9000/minio/health/live' }
)

Write-Host '  SERVICE STATUS REPORT:' -ForegroundColor White
foreach ($s in $services) {
    $conn = Get-NetTCPConnection -LocalPort $s.Port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $pidVal = $conn[0].OwningProcess
        $pName = (Get-Process -Id $pidVal -ErrorAction SilentlyContinue).ProcessName
        $statusStr = "LISTENING (PID: $pidVal - $pName)"
        $color = 'Green'

        # Check HTTP health if endpoint available
        if ($s.HealthUrl) {
            try {
                $resp = Invoke-WebRequest -Uri $s.HealthUrl -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
                if ($resp.StatusCode -eq 200) {
                    $statusStr += ' [HEALTHY]'
                }
            } catch {
                $statusStr += ' [STARTING / INITIALIZING]'
                $color = 'Yellow'
            }
        }
        Write-Host "    $($s.Name.PadRight(24)) Port: $($s.Port.ToString().PadRight(6)) Status: $statusStr" -ForegroundColor $color
    } else {
        Write-Host "    $($s.Name.PadRight(24)) Port: $($s.Port.ToString().PadRight(6)) Status: STOPPED / NOT LISTENING" -ForegroundColor DarkGray
    }
}

# Check Docker Container status if Docker is present
if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Host ''
    Write-Host '  DOCKER INFRASTRUCTURE CONTAINERS:' -ForegroundColor White
    $containers = docker compose ps --format 'table {{.Name}}\t{{.Status}}\t{{.Ports}}' 2>&1
    if ($containers -and $LASTEXITCODE -eq 0) {
        $containers | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
    } else {
        Write-Host '    No active containers running.' -ForegroundColor DarkGray
    }
}

Write-Host ''
