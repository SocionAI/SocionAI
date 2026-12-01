[CmdletBinding()]
param([string]$Service='all', [switch]$Tail)
$ErrorActionPreference='Stop'
try {
    & (Join-Path $PSScriptRoot 'enterprise.ps1') -Action logs @PSBoundParameters
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine('Local logs could not run. Check the service name and enterprise.ps1.')
    exit 1
}
