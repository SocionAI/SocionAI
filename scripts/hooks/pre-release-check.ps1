<#
.SYNOPSIS
    Run the canonical LOCAL quality checkpoint using exact private project tools.
.DESCRIPTION
    Delegates all default checks to run_platform_checks.py and propagates
    failure. This does not grant governed QA/PROD promotion or deployment approval.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'pre-commit.ps1')

function Invoke-PreReleaseHook {
    $tools=Get-HookToolchain -IncludePackageManager
    $runner=Join-Path $tools.Root 'scripts\testing\run_platform_checks.py'
    if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) { throw 'The canonical LOCAL quality runner is missing.' }
    $savedPath=[Environment]::GetEnvironmentVariable('PATH','Process')
    try {
        [Environment]::SetEnvironmentVariable('PATH',($tools.NodeDirectory+';'+$tools.PnpmDirectory+';'+$savedPath),'Process')
        $result=Invoke-HookChild -Executable $tools.Python -Arguments @('-X','utf8',$runner,'--python-executable',$tools.Python,'--node-bin-dir',$tools.NodeDirectory) -WorkingDirectory $tools.Root
        if ($result.Output) { Write-Host $result.Output }
        if ($result.ExitCode -ne 0) {
            Write-Host '[Pre-Release] LOCAL checks failed. Review the current run evidence.'
            return $result.ExitCode
        }
        Write-Host '[Pre-Release] LOCAL checks passed. Governed QA/PROD approval and separate deployment verification remain required.'
        return 0
    } finally { [Environment]::SetEnvironmentVariable('PATH',$savedPath,'Process') }
}

if ($MyInvocation.InvocationName -ne '.') {
    try { exit (Invoke-PreReleaseHook) }
    catch {
        Write-Host '[Pre-Release] LOCAL verification could not run. Verify the pinned private tools and canonical runner; no installation was attempted.'
        exit 1
    }
}
