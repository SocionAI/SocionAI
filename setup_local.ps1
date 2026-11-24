<#
.SYNOPSIS
    Compatibility wrapper forwarding to local_setup.ps1
#>
[CmdletBinding()]
param (
    [string]$Action = 'Start',
    [switch]$DockerInfra,
    [switch]$SkipInstall
)

& "$PSScriptRoot\local_setup.ps1" -Action $Action -DockerInfra:$DockerInfra -SkipInstall:$SkipInstall
