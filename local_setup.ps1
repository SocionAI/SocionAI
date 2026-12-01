[CmdletBinding()]
param([string]$Service='all', [switch]$SkipInstall, [switch]$NoBrowser, [switch]$DockerInfra, [string]$EnvFile='')
$ErrorActionPreference='Stop'
try {
    & (Join-Path $PSScriptRoot 'enterprise.ps1') -Action start @PSBoundParameters
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine('Local startup could not run. Check the service name and enterprise.ps1.')
    exit 1
}
