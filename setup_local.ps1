<#
.SYNOPSIS
    Social_Media_Tool (SocionAI) Local Orchestrator Compatibility Wrapper (setup_local.ps1)
.DESCRIPTION
    Delegates local development, Docker backing infrastructure, verification, and E2E testing
    cleanly to the authoritative `.\enterprise.ps1` orchestrator without duplicating process or DB logic.
#>
[CmdletBinding()]
param(
    [ValidateSet('status', 'infra', 'start', 'stop', 'restart', 'migrate', 'validate', 'test', 'e2e', 'clean')]
    [string]$Action = 'start',
    [switch]$DockerInfra,
    [switch]$SkipInstall,
    [switch]$NoBrowser,
    [switch]$NonInteractive
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$canonical = Join-Path $PSScriptRoot 'enterprise.ps1'
if (-not (Test-Path -LiteralPath $canonical)) {
    throw "Canonical orchestrator missing: $canonical"
}

$forward = @{ Action = $Action }
if ($DockerInfra) { $forward.DockerInfra = $true }
if ($SkipInstall) { $forward.SkipInstall = $true }
if ($NoBrowser) { $forward.NoBrowser = $true }
if ($NonInteractive) { $forward.NonInteractive = $true }

& $canonical @forward
exit $LASTEXITCODE
