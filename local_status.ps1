[CmdletBinding()]
param([string]$Service='all')
$ErrorActionPreference='Stop'
try {
    & (Join-Path $PSScriptRoot 'enterprise.ps1') -Action status @PSBoundParameters
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine('Local status could not run. Check the service name and enterprise.ps1.')
    exit 1
}
