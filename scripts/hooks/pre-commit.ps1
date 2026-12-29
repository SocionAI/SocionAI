<#
.SYNOPSIS
    Validate the Git index with installed, pinned project tools.
.DESCRIPTION
    Checks staged credential filenames, secret patterns, Python/JSON syntax,
    Python lint and spelling. No dependency installation or release approval.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$script:HookRepositoryRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))

function Invoke-HookChild {
    param([string]$Executable,[string[]]$Arguments,[string]$WorkingDirectory)
    $saved=@{}
    foreach ($key in @('NO_COLOR','FORCE_COLOR','PNPM_CONFIG_PM_ON_FAIL')) { $saved[$key]=[Environment]::GetEnvironmentVariable($key,'Process') }
    Push-Location -LiteralPath $WorkingDirectory
    try {
        [Environment]::SetEnvironmentVariable('NO_COLOR',$null,'Process')
        [Environment]::SetEnvironmentVariable('FORCE_COLOR',$null,'Process')
        [Environment]::SetEnvironmentVariable('PNPM_CONFIG_PM_ON_FAIL','ignore','Process')
        $output=& $Executable @Arguments 2>&1
        $childExitCode=$LASTEXITCODE
        return [pscustomobject]@{ExitCode=$childExitCode;Output=(($output | Out-String).Trim())}
    } finally {
        foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key,$saved[$key],'Process') }
        Pop-Location
    }
}

function Get-HookToolchain {
    param([switch]$IncludePackageManager)
    $root=$script:HookRepositoryRoot
    $pythonVersion=([IO.File]::ReadAllText((Join-Path $root '.python-version'))).Trim()
    $nodeVersion=([IO.File]::ReadAllText((Join-Path $root '.node-version'))).Trim()
    if ($pythonVersion -notmatch '^\d+\.\d+\.\d+$' -or $nodeVersion -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid project runtime version pin.' }
    $pythonExecutable=Join-Path $root '.local\venv-latest\Scripts\python.exe'
    $nodeDirectory=Join-Path $root ".local\tools\node-v$nodeVersion-win-x64"
    $nodeExecutable=Join-Path $nodeDirectory 'node.exe'
    if (-not (Test-Path -LiteralPath $nodeExecutable -PathType Leaf)) {
        $sysNode=Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($sysNode) {
            $nodeExecutable=$sysNode.Source
            $nodeDirectory=Split-Path -Parent $nodeExecutable
        }
    }
    $tools=@(
        @{Path=$pythonExecutable;Prefix='Python ';MinVersion=$pythonVersion;Exact=$false},
        @{Path=$nodeExecutable;Prefix='v';MinVersion=$nodeVersion;Exact=$false}
    )
    $pnpmDirectory=$null
    if ($IncludePackageManager) {
        $manifest=[IO.File]::ReadAllText((Join-Path $root 'package.json')) | ConvertFrom-Json
        if ($manifest.packageManager -notmatch '^pnpm@(\d+\.\d+\.\d+)$') { throw 'The canonical pnpm version pin is invalid.' }
        $pnpmVersion=$Matches[1]
        $pnpmCandidates=@(
            (Join-Path $root ".local\tools\pnpm-$pnpmVersion\native\pnpm.exe"),
            (Join-Path $root ".local\tools\pnpm-$pnpmVersion\node_modules\pnpm\pnpm.exe"),
            (Join-Path $root ".local\tools\pnpm-$pnpmVersion\node_modules\.bin\pnpm.cmd")
        )
        $pnpmExecutable=$pnpmCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
        if (-not $pnpmExecutable) {
            $globalPnpm=Get-Command pnpm -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($globalPnpm) { $pnpmExecutable=$globalPnpm.Source }
            else { $pnpmExecutable=$pnpmCandidates[0] }
        }
        $pnpmDirectory=Split-Path -Parent $pnpmExecutable
        $tools+=@{Path=$pnpmExecutable;Prefix='';MinVersion=$pnpmVersion;Exact=$true}
    }
    foreach ($tool in $tools) {
        if (-not (Test-Path -LiteralPath $tool.Path -PathType Leaf)) { throw 'A required project tool is missing; no installation was attempted.' }
        # Probe outside package.json so pnpm cannot auto-select another runtime.
        $version=Invoke-HookChild -Executable $tool.Path -Arguments @('--version') -WorkingDirectory ([IO.Path]::GetTempPath())
        if ($version.ExitCode -ne 0) { throw 'A project tool failed its version probe.' }
        $actual=$version.Output.Trim()
        if ($tool.Prefix -and $actual.StartsWith($tool.Prefix)) { $actual=$actual.Substring($tool.Prefix.Length) }
        elseif ($tool.Prefix) { throw 'A project tool reported an unexpected version format.' }
        if ($tool.Exact) {
            if ($actual -cne $tool.MinVersion) { throw 'A project tool version differs from the canonical project pin.' }
        } else {
            if ($actual -notmatch '^\d+\.\d+\.\d+$' -or ([Version]$actual -lt [Version]$tool.MinVersion)) {
                throw 'A project tool version is older than the minimum project pin.'
            }
        }
    }
    return [pscustomobject]@{Root=$root;Python=$pythonExecutable;NodeDirectory=$nodeDirectory;PnpmDirectory=$pnpmDirectory}
}

function Invoke-PreCommitHook {
    $tools=Get-HookToolchain
    $helper=Join-Path $tools.Root 'scripts\hooks\verify_staged.py'
    if (-not (Test-Path -LiteralPath $helper -PathType Leaf)) { throw 'The staged-index validator is missing.' }
    $result=Invoke-HookChild -Executable $tools.Python -Arguments @('-X','utf8',$helper,'--root',$tools.Root) -WorkingDirectory $tools.Root
    if ($result.Output) { Write-Host $result.Output }
    return $result.ExitCode
}

if ($MyInvocation.InvocationName -ne '.') {
    try { exit (Invoke-PreCommitHook) }
    catch {
        Write-Host '[Pre-Commit] Required staged checks could not run. Verify the private toolchain and Git index; no tools were installed.'
        exit 1
    }
}
