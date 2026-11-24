<#
.SYNOPSIS
    Gracefully stops local background development services.
.DESCRIPTION
    Reads tracked PIDs from .local/run/*.pid and terminates only our spawned processes.
    Optionally stops Docker infrastructure containers.
#>

[CmdletBinding()]
param (
    [switch]$StopDocker
)

$ErrorActionPreference = 'Continue'
$Root = $PSScriptRoot
$RunDir = Join-Path $Root '.local\run'

Write-Host '[Stop] Terminating tracked local development processes...' -ForegroundColor Cyan

if (Test-Path $RunDir) {
    $pidFiles = Get-ChildItem -Path $RunDir -Filter '*.pid'
    foreach ($file in $pidFiles) {
        $pidVal = Get-Content $file.FullName -Raw -ErrorAction SilentlyContinue
        if ($pidVal) {
            $pidInt = [int]$pidVal.Trim()
            $proc = Get-Process -Id $pidInt -ErrorAction SilentlyContinue
            if ($proc) {
                Write-Host "  [STOPPED] Terminating process '$($proc.ProcessName)' (PID: $pidInt) from $($file.Name)..." -ForegroundColor Yellow
                Stop-Process -Id $pidInt -Force -ErrorAction SilentlyContinue
            }
        }
        Remove-Item $file.FullName -Force -ErrorAction SilentlyContinue
    }
}

if ($StopDocker) {
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        Write-Host '  [DOCKER] Stopping local infrastructure containers...' -ForegroundColor Cyan
        docker compose stop db redis minio 2>&1 | Out-Null
        Write-Host '  [PASS] Local containers stopped.' -ForegroundColor Green
    }
}

Write-Host '[Stop] Local processes stopped safely.' -ForegroundColor Green
