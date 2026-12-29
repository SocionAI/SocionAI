<#
.SYNOPSIS
    Enterprise Mobile Build & Verification Orchestrator for SocionAI (Android & iOS).
.DESCRIPTION
    Interactive or CLI-driven builder for the 6 SocionAI mobile apps:
      - apps/customer-android-app, apps/customer-ios-app
      - apps/partner-android-app,  apps/partner-ios-app
      - apps/admin-android-app,    apps/admin-ios-app

    Features:
      - Interactive persona/platform/profile/mode selection
      - Automatic Expo EAS login & project discovery (select existing EAS project or create new)
      - Prints exact local .apk/.aab/.ipa path and EAS download URL after build
#>

[CmdletBinding()]
param(
    [ValidateSet('all', 'customer', 'partner', 'admin')]
    [string]$App,

    [ValidateSet('all', 'android', 'ios')]
    [string]$Platform,

    [ValidateSet('development', 'qa', 'production')]
    [string]$BuildProfile,

    [ValidateSet('check', 'export', 'eas')]
    [string]$Mode,

    [string]$EasProjectId,

    [switch]$NonInteractive,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ArtifactRoot = Join-Path $RepoRoot "artifacts\mobile"
$exitCode = 0
Push-Location $RepoRoot

function Select-MenuOption {
    param(
        [string]$PromptTitle,
        [string[]]$Options,
        [string]$DefaultValue
    )
    Write-Host "`n$PromptTitle" -ForegroundColor Cyan
    for ($i = 0; $i -lt $Options.Count; $i++) {
        Write-Host ("  [{0}] {1}" -f ($i + 1), $Options[$i])
    }
    $raw = Read-Host "Select 1-$($Options.Count) (default: $DefaultValue)"
    if ([string]::IsNullOrWhiteSpace($raw)) {
        return $DefaultValue
    }
    $idx = 0
    if ([int]::TryParse($raw.Trim(), [ref]$idx) -and $idx -ge 1 -and $idx -le $Options.Count) {
        return $Options[$idx - 1]
    }
    if ($Options -contains $raw.Trim()) {
        return $raw.Trim()
    }
    throw "Invalid selection '$raw' for $PromptTitle"
}

function Save-EasProjectIdToConfig {
    param(
        [string]$AppPath,
        [string]$ProjectId
    )
    $cfgPath = Join-Path $AppPath "app.config.ts"
    if (-not (Test-Path $cfgPath)) { return }
    $content = [System.IO.File]::ReadAllText($cfgPath)
    if ($content -match 'projectId\s*:') {
        $updated = [regex]::Replace($content, 'projectId\s*:\s*["''][^"'']*["'']', "projectId: `"$ProjectId`"")
    }
    elseif ($content -match 'extra\s*:\s*\{') {
        $updated = [regex]::Replace($content, '(extra\s*:\s*\{)', "`$1`n    eas: { projectId: `"$ProjectId`" },", 1)
    }
    else {
        $updated = $content.TrimEnd() + "`n// EAS Project ID: $ProjectId`n"
    }
    $utf8NoBom = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($cfgPath, $updated, $utf8NoBom)
    Write-Host "Updated app.config.ts with eas.projectId = $ProjectId" -ForegroundColor Green
}

function Invoke-EasInitAndSaveConfig {
    param(
        [string]$AppPath,
        [string[]]$InitArgs
    )
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $initOut = & npx --yes --loglevel=error eas-cli @InitArgs 2>&1
    $initExit = $LASTEXITCODE
    $ErrorActionPreference = $prevPref
    $outText = ($initOut | Out-String)
    Write-Host $outText

    if ($outText -match '"projectId"\s*:\s*"([0-9a-fA-F-]{36})"') {
        Save-EasProjectIdToConfig -AppPath $AppPath -ProjectId $Matches[1]
        return
    }
    if ($initExit -ne 0) {
        throw "eas init failed (exit $initExit)."
    }
}

function Ensure-EasProjectConfigured {
    param(
        [string]$AppPath,
        [string]$PackageName,
        [string]$ProvidedProjectId,
        [bool]$IsNonInteractive
    )
    Push-Location $AppPath
    try {
        $cfgPath = Join-Path $AppPath "app.config.ts"
        if ((Test-Path $cfgPath) -and ([System.IO.File]::ReadAllText($cfgPath) -match 'projectId\s*:\s*["'']([0-9a-fA-F-]{36})["'']')) {
            return
        }

        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & npx --yes --loglevel=error eas-cli project:info 2>&1 | Out-Null
        $infoExit = $LASTEXITCODE
        $ErrorActionPreference = $prevPref

        if ($infoExit -eq 0) {
            return
        }

        if ($ProvidedProjectId) {
            Write-Host "Linking $PackageName to EAS project $ProvidedProjectId..." -ForegroundColor Yellow
            Invoke-EasInitAndSaveConfig -AppPath $AppPath -InitArgs @('init', '--id', $ProvidedProjectId, '--non-interactive', '--force')
            return
        }

        if ($IsNonInteractive) {
            throw "EAS project not configured for $PackageName. Pass -EasProjectId <uuid> or run interactively."
        }

        Write-Host "`n[INFO] $PackageName is not linked to an Expo EAS project yet." -ForegroundColor Yellow
        $ErrorActionPreference = 'Continue'
        $projJsonRaw = & npx --yes --loglevel=error eas-cli project:list --json 2>$null
        $projListExit = $LASTEXITCODE
        $whoamiRaw = & npx --yes --loglevel=error eas-cli whoami 2>$null
        $ErrorActionPreference = $prevPref

        $projects = @()
        if ($projListExit -eq 0 -and $projJsonRaw) {
            try {
                $parsed = $projJsonRaw | ConvertFrom-Json
                if ($parsed -is [System.Array]) { $projects = $parsed }
                elseif ($parsed) { $projects = @($parsed) }
            }
            catch { $projects = @() }
        }

        Write-Host "`nEAS Project Options for ${PackageName}:" -ForegroundColor Cyan
        if ($projects.Count -gt 0) {
            for ($i = 0; $i -lt $projects.Count; $i++) {
                $pr = $projects[$i]
                $fullName = if ($pr.fullName) { $pr.fullName } else { "$($pr.name) ($($pr.id))" }
                Write-Host ("  [{0}] Link existing project: {1} (id: {2})" -f ($i + 1), $fullName, $pr.id)
            }
        }
        else {
            Write-Host "  (No existing EAS projects returned by 'eas project:list')" -ForegroundColor DarkGray
        }
        Write-Host "  [N] Create a NEW Expo EAS project"
        Write-Host "  [I] Enter an existing Project ID manually"

        $rangeHint = if ($projects.Count -gt 0) { "1-$($projects.Count), N, or I" } else { "N or I" }
        $choice = (Read-Host "Choose option [$rangeHint] (default: N)").Trim()
        if ([string]::IsNullOrWhiteSpace($choice)) { $choice = 'N' }

        $selIdx = 0
        if ([int]::TryParse($choice, [ref]$selIdx) -and $selIdx -ge 1 -and $selIdx -le $projects.Count) {
            $chosenId = $projects[$selIdx - 1].id
            Write-Host "Linking $PackageName to existing EAS project $chosenId..." -ForegroundColor Green
            Invoke-EasInitAndSaveConfig -AppPath $AppPath -InitArgs @('init', '--id', $chosenId, '--non-interactive', '--force')
            return
        }
        elseif ($choice -match '^(i|I)$') {
            $manualId = (Read-Host "Enter Expo EAS Project UUID").Trim()
            if ([string]::IsNullOrWhiteSpace($manualId)) { throw "Project ID cannot be empty." }
            Save-EasProjectIdToConfig -AppPath $AppPath -ProjectId $manualId
            return
        }
        else {
            $acctLines = @()
            if ($whoamiRaw) {
                $rawLines = $whoamiRaw -split "`r?`n"
                foreach ($line in $rawLines) {
                    if ($line -match '\(Role:') {
                        $slug = ($line -replace '\s*\(Role:.*$', '') -replace '^[^a-zA-Z0-9_-]+', ''
                        $slug = $slug.Trim()
                        if ($slug -and ($acctLines -notcontains $slug)) {
                            $acctLines += $slug
                        }
                    }
                }
                if ($acctLines.Count -eq 0) {
                    foreach ($line in $rawLines) {
                        $trimmed = $line.Trim()
                        if ($trimmed -and $trimmed -notmatch '^(npm |Logged in|Accounts:|•)' -and $trimmed -notmatch '@') {
                            if ($acctLines -notcontains $trimmed) { $acctLines += $trimmed }
                        }
                    }
                }
            }
            $acct = ""
            if ($acctLines.Count -gt 1) {
                $acct = Select-MenuOption -PromptTitle "Select Expo Account / Team Owner (NOT app name)" -Options $acctLines -DefaultValue $acctLines[0]
            }
            elseif ($acctLines.Count -eq 1) {
                $acct = $acctLines[0]
                Write-Host "Using Expo account: $acct" -ForegroundColor Cyan
            }

            if ([string]::IsNullOrWhiteSpace($acct)) {
                Invoke-EasInitAndSaveConfig -AppPath $AppPath -InitArgs @('init', '--force')
            }
            else {
                Invoke-EasInitAndSaveConfig -AppPath $AppPath -InitArgs @('init', '--account', $acct, '--non-interactive', '--force')
            }
        }
    }
    finally {
        Pop-Location
    }
}

try {
    Write-Host "=== SocionAI Enterprise Mobile Build Orchestrator ===" -ForegroundColor Cyan

    if (-not $NonInteractive) {
        if (-not $PSBoundParameters.ContainsKey('App')) {
            $App = Select-MenuOption -PromptTitle "1. Select Target App" -Options @('all', 'customer', 'partner', 'admin') -DefaultValue 'customer'
        }
        if (-not $PSBoundParameters.ContainsKey('Platform')) {
            $Platform = Select-MenuOption -PromptTitle "2. Select Target Platform (Android APK/AAB or iOS IPA)" -Options @('all', 'android', 'ios') -DefaultValue 'android'
        }
        if (-not $PSBoundParameters.ContainsKey('BuildProfile')) {
            $BuildProfile = Select-MenuOption -PromptTitle "3. Select Build Profile" -Options @('qa', 'development', 'production') -DefaultValue 'qa'
        }
        if (-not $PSBoundParameters.ContainsKey('Mode')) {
            $Mode = Select-MenuOption -PromptTitle "4. Select Execution Mode (eas=Cloud APK/IPA, export=JS Bundle, check=TypeCheck)" -Options @('eas', 'export', 'check') -DefaultValue 'eas'
        }
    }
    else {
        if (-not $App) { $App = 'all' }
        if (-not $Platform) { $Platform = 'all' }
        if (-not $BuildProfile) { $BuildProfile = 'qa' }
        if (-not $Mode) { $Mode = 'check' }
    }

    Write-Host "App=$App | Platform=$Platform | Profile=$BuildProfile | Mode=$Mode | DryRun=$DryRun"

function Resolve-PnpmInvoker {
    $pinnedRoot = Join-Path $RepoRoot '.local\tools'
    if (Test-Path -LiteralPath $pinnedRoot) {
        $pinned = Get-ChildItem -LiteralPath $pinnedRoot -Directory -Filter 'pnpm-*' -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending |
            ForEach-Object {
                Join-Path $_.FullName 'node_modules\.bin\pnpm.cmd'
                Join-Path $_.FullName 'native\pnpm.exe'
            } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
            Select-Object -First 1
        if ($pinned) { return @{ Exe = $pinned; Prefix = @() } }
    }
    $globalPnpm = Get-Command pnpm -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($globalPnpm) { return @{ Exe = $globalPnpm.Source; Prefix = @() } }
    $corepackCmd = Get-Command corepack -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($corepackCmd) { return @{ Exe = $corepackCmd.Source; Prefix = @('pnpm') } }
    return $null
}

function Invoke-Pnpm {
    param([Parameter(Mandatory)][string[]]$PnpmArgs)
    $allArgs = @($script:PnpmInvoker.Prefix) + $PnpmArgs
    & $script:PnpmInvoker.Exe @allArgs
}

    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        throw "Node.js is required on PATH."
    }
    $script:PnpmInvoker = Resolve-PnpmInvoker
    if (-not $script:PnpmInvoker) {
        throw "pnpm (or corepack) is required on PATH to invoke pnpm."
    }

    if ($Mode -eq 'eas' -and -not $DryRun) {
        if (-not $env:EXPO_TOKEN -and $NonInteractive) {
            throw "EXPO_TOKEN environment variable is required when running Mode=eas with -NonInteractive."
        }
        if (-not $env:EXPO_TOKEN) {
            $prevPref = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            $whoami = & npx --yes --loglevel=error eas-cli whoami 2>&1
            $whoExit = $LASTEXITCODE
            $ErrorActionPreference = $prevPref
            if ($whoExit -ne 0) {
                Write-Host "`n[INFO] Not logged into Expo EAS." -ForegroundColor Yellow
                if (-not $NonInteractive) {
                    $doLogin = Read-Host "Would you like to run 'npx --yes eas-cli login' now? (y/N)"
                    if ($doLogin -match '^(y|yes)$') {
                        & npx --yes --loglevel=error eas-cli login
                        if ($LASTEXITCODE -ne 0) {
                            throw "Expo EAS login failed."
                        }
                    }
                    else {
                        Write-Host "You can set `$env:EXPO_TOKEN, or re-run with Mode='export' / 'check'." -ForegroundColor Yellow
                        throw "Expo EAS authentication required for Mode=eas."
                    }
                }
                else {
                    throw "Expo EAS authentication required for Mode=eas."
                }
            }
        }
        if ($BuildProfile -eq 'production' -and -not $NonInteractive) {
            $confirm = Read-Host "Triggering PRODUCTION native EAS build(s). Type 'YES' to continue"
            if ($confirm -ne 'YES') {
                throw "Production mobile build aborted by operator."
            }
        }
    }

    $personas = if ($App -eq 'all') { @('customer', 'partner', 'admin') } else { @($App) }
    $platforms = if ($Platform -eq 'all') { @('android', 'ios') } else { @($Platform) }

    $targets = @()
    foreach ($p in $personas) {
        foreach ($os in $platforms) {
            $pkgName = "$p-$os-app"
            $appDir = Join-Path $RepoRoot "apps\$pkgName"
            if (-not (Test-Path $appDir)) {
                throw "Missing mobile app directory: $appDir"
            }
            $targets += [PSCustomObject]@{
                Package  = $pkgName
                Persona  = $p
                Platform = $os
                Path     = $appDir
            }
        }
    }

    Write-Host ("Resolved {0} target(s): {1}" -f $targets.Count, (($targets | ForEach-Object { $_.Package }) -join ', '))

    if (-not $DryRun) {
        Write-Host "[Pre-Flight] Type-checking @socion/mobile-core..." -ForegroundColor Yellow
        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $tcOut = Invoke-Pnpm @('--filter', '@socion/mobile-core', 'type-check') 2>&1
        $tcExit = $LASTEXITCODE
        $ErrorActionPreference = $prevPref
        if ($tcExit -ne 0 -and (($tcOut | Out-String) -match 'ERR_PNPM_VERIFY_DEPS_BEFORE_RUN|workspace structure has changed')) {
            Write-Host "[Pre-Flight] Workspace dependencies out of sync; running 'pnpm install --no-frozen-lockfile'..." -ForegroundColor Yellow
            Invoke-Pnpm @('install', '--no-frozen-lockfile')
            if ($LASTEXITCODE -ne 0) {
                throw "Workspace dependency sync (pnpm install) failed with exit code $LASTEXITCODE"
            }
            Invoke-Pnpm @('--filter', '@socion/mobile-core', 'type-check')
            $tcExit = $LASTEXITCODE
        }
        else {
            $tcOut | ForEach-Object { Write-Host $_ }
        }
        if ($tcExit -ne 0) {
            throw "@socion/mobile-core type-check failed with exit code $tcExit"
        }
    }

    $results = @()
    foreach ($t in $targets) {
        Write-Host "`n---> Processing $($t.Package) ($($t.Platform) / $BuildProfile)..." -ForegroundColor Green
        $ext = if ($t.Platform -eq 'android') {
            if ($BuildProfile -eq 'production') { 'aab' } else { 'apk' }
        } else {
            'ipa'
        }
        $localOutDir = Join-Path $ArtifactRoot "$($t.Package)\$BuildProfile"
        $expectedFile = Join-Path $localOutDir "$($t.Package)-$BuildProfile.$ext"

        if ($DryRun) {
            $cmdPreview = switch ($Mode) {
                'check'  { "pnpm --filter $($t.Package) type-check" }
                'export' { "pnpm --filter $($t.Package) build" }
                'eas'    { "npx --yes --loglevel=error eas-cli build --platform $($t.Platform) --profile $BuildProfile --json" }
            }
            Write-Host "[DryRun] $cmdPreview (cwd: $($t.Path))"
            $results += [PSCustomObject]@{
                App      = $t.Package
                Platform = $t.Platform
                Mode     = $Mode
                Status   = 'DRY_RUN'
                Location = if ($Mode -eq 'export') { Join-Path $t.Path "dist" } elseif ($Mode -eq 'eas') { $expectedFile } else { $t.Path }
            }
            continue
        }

        Invoke-Pnpm @('--filter', $t.Package, 'type-check')
        if ($LASTEXITCODE -ne 0) {
            throw "Type-check failed for $($t.Package) (exit $LASTEXITCODE)"
        }

        $artifactLocation = $t.Path
        if ($Mode -eq 'export') {
            Invoke-Pnpm @('--filter', $t.Package, 'build')
            if ($LASTEXITCODE -ne 0) {
                throw "Expo export failed for $($t.Package) (exit $LASTEXITCODE)"
            }
            $artifactLocation = Join-Path $t.Path "dist"
        }
        elseif ($Mode -eq 'eas') {
            Ensure-EasProjectConfigured -AppPath $t.Path -PackageName $t.Package -ProvidedProjectId $EasProjectId -IsNonInteractive ([bool]$NonInteractive)
            New-Item -ItemType Directory -Force -Path $localOutDir | Out-Null
            Push-Location $t.Path
            try {
                $env:EAS_SKIP_AUTO_FINGERPRINT = "1"
                $easArgs = @('--yes', '--loglevel=error', 'eas-cli', 'build', '--platform', $t.Platform, '--profile', $BuildProfile, '--json')
                if ($NonInteractive) {
                    $easArgs += '--non-interactive'
                }
                $easJsonRaw = & npx @easArgs
                if ($LASTEXITCODE -ne 0) {
                    throw "EAS build failed for $($t.Package) (exit $LASTEXITCODE)"
                }
                $artifactUrl = $null
                try {
                    $parsed = $easJsonRaw | ConvertFrom-Json
                    $entry = if ($parsed -is [System.Array]) { $parsed[0] } else { $parsed }
                    $artifactUrl = $entry.artifacts.buildUrl
                }
                catch {
                    $artifactUrl = $null
                }

                if ($artifactUrl) {
                    Write-Host "Downloading .$ext artifact to $expectedFile ..." -ForegroundColor Yellow
                    Invoke-WebRequest -Uri $artifactUrl -OutFile $expectedFile
                    $artifactLocation = "$expectedFile (EAS URL: $artifactUrl)"
                }
                else {
                    $artifactLocation = "Check Expo EAS dashboard (run 'npx --yes eas-cli build:list' in $($t.Path))"
                }
            }
            finally {
                Pop-Location
            }
        }

        $results += [PSCustomObject]@{
            App      = $t.Package
            Platform = $t.Platform
            Mode     = $Mode
            Status   = 'SUCCESS'
            Location = $artifactLocation
        }
    }

    Write-Host "`n=== Build & Artifact Location Summary ===" -ForegroundColor Cyan
    $results | Format-Table -AutoSize -Wrap
}
catch {
    $exitCode = 1
    Write-Host "`n[ERROR] $($_.Exception.Message)" -ForegroundColor Red
}
finally {
    Pop-Location
    if (-not $NonInteractive) {
        Read-Host "`nPress Enter to exit"
    }
    exit $exitCode
}
