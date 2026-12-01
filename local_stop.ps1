[CmdletBinding()]
param([string]$Service='all', [switch]$StopDocker)
$ErrorActionPreference='Stop'
try {
    & (Join-Path $PSScriptRoot 'enterprise.ps1') -Action stop @PSBoundParameters
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine('Local shutdown could not run. Check the service name and enterprise.ps1.')
    exit 1
}
