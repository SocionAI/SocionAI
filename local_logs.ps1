<#
.SYNOPSIS
    Unified log viewer and tailing tool for local development.
#>

[CmdletBinding()]
param (
    [ValidateSet('all', 'backend', 'worker', 'admin', 'customer')]
    [string]$Service = 'all',
    [switch]$Tail
)

$ErrorActionPreference = 'Continue'
$Root = $PSScriptRoot
$LogsDir = Join-Path $Root 'logs'

Write-Host "[Logs] Inspecting service logs in '$LogsDir'..." -ForegroundColor Cyan

if (-not (Test-Path $LogsDir)) {
    Write-Host '  No logs directory found.' -ForegroundColor Yellow
    exit 0
}

$logFiles = @{
    'backend' = Join-Path $LogsDir 'backend.log'
    'worker' = Join-Path $LogsDir 'worker.log'
    'admin' = Join-Path $LogsDir 'web-admin.log'
    'customer' = Join-Path $LogsDir 'web-customer.log'
}

if ($Service -eq 'all') {
    foreach ($k in $logFiles.Keys) {
        $f = $logFiles[$k]
        if (Test-Path $f) {
            Write-Host "`n=== Log: $k ($f) ===" -ForegroundColor Yellow
            Get-Content $f -Tail 25
        }
    }
} else {
    $f = $logFiles[$Service]
    if (Test-Path $f) {
        Write-Host "`n=== Log: $Service ($f) ===" -ForegroundColor Yellow
        if ($Tail) {
            Get-Content $f -Tail 50 -Wait
        } else {
            Get-Content $f -Tail 50
        }
    } else {
        Write-Host "  No active log file found for service '$Service' at '$f'" -ForegroundColor DarkGray
    }
}
