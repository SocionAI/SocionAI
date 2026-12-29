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
$ArtifactRoot = Join-Path (Join-Path $RepoRoot "artifacts") "mobile"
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

function Get-SafePropertyValue {
    param(
        [AllowNull()]$Object,
        [Parameter(Mandatory)][string]$Name
    )
    if ($null -eq $Object) { return $null }
    $prop = $Object.PSObject.Properties[$Name]
    if ($null -eq $prop) { return $null }
    return $prop.Value
}

function Resolve-NpxInvoker {
    $npxCmd = Get-Command 'npx.cmd' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($npxCmd) { return $npxCmd.Source }
    $npxExe = Get-Command 'npx.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($npxExe) { return $npxExe.Source }
    $nodeCmd = Get-Command 'node' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($nodeCmd) {
        $siblingCmd = Join-Path (Split-Path -Parent $nodeCmd.Source) 'npx.cmd'
        if (Test-Path -LiteralPath $siblingCmd -PathType Leaf) { return $siblingCmd }
    }
    $npxFallback = Get-Command 'npx' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($npxFallback) { return $npxFallback.Source }
    return $null
}

function Invoke-Npx {
    param([Parameter(Mandatory)][string[]]$NpxArgs)
    if (-not $script:NpxInvoker) {
        $script:NpxInvoker = Resolve-NpxInvoker
    }
    if (-not $script:NpxInvoker) {
        throw "npx (npx.cmd) is required on PATH to invoke Expo EAS CLI."
    }
    & $script:NpxInvoker @NpxArgs
}

function Save-EasProjectIdToConfig {
    param(
        [string]$AppPath,
        [string]$ProjectId
    )
    $cfgPath = Join-Path $AppPath "app.config.ts"
    if (-not (Test-Path $cfgPath)) { return }
    $content = [System.IO.File]::ReadAllText($cfgPath)
    if ($content -match '(?s)projectId\s*:\s*[^,\r\n}]+(?:\|\|\s*["''][^"'']*["''])?') {
        $updated = [regex]::Replace(
            $content,
            '(?s)(projectId\s*:\s*(?:[^\r\n,}]*?\r?\n\s*)?(?:[^\r\n,}]*\|\|\s*)?)["''][^"'']*["'']',
            "`$1`"$ProjectId`"",
            1
        )
        if ($updated -eq $content) {
            $updated = [regex]::Replace($content, 'projectId\s*:\s*["''][^"'']*["'']', "projectId: `"$ProjectId`"", 1)
        }
    }
    elseif ($content -match 'extra\s*:\s*\{') {
        $updated = [regex]::Replace($content, '(extra\s*:\s*\{)', "`$1`n    eas: { projectId: `"$ProjectId`" },", 1)
    }
    else {
        $updated = $content.TrimEnd() + "`n// EAS Project ID: $ProjectId`n"
    }
    $utf8NoBom = [System.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($cfgPath, $updated, $utf8NoBom)
    Write-Host "Updated app.config.ts with eas.projectId = $ProjectId" -ForegroundColor Green
}

function ConvertFrom-EasJsonOutput {
    param($RawOutput)
    $text = ($RawOutput | Out-String).Trim()
    if (-not $text) { return $null }
    try {
        return ($text | ConvertFrom-Json)
    }
    catch {
        # Strip leading/trailing CLI banners or warnings around the JSON payload.
        $firstArr = $text.IndexOf('[')
        $lastArr = $text.LastIndexOf(']')
        $firstObj = $text.IndexOf('{')
        $lastObj = $text.LastIndexOf('}')
        $candidates = @()
        if ($firstArr -ge 0 -and $lastArr -gt $firstArr) {
            $candidates += $text.Substring($firstArr, ($lastArr - $firstArr + 1))
        }
        if ($firstObj -ge 0 -and $lastObj -gt $firstObj) {
            $candidates += $text.Substring($firstObj, ($lastObj - $firstObj + 1))
        }
        foreach ($cand in $candidates) {
            try { return ($cand | ConvertFrom-Json) } catch { }
        }
        return $null
    }
}

function Invoke-EasInitAndSaveConfig {
    param(
        [string]$AppPath,
        [string[]]$InitArgs
    )
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $initOut = Invoke-Npx (@('--yes', '--loglevel=error', 'eas-cli') + $InitArgs) 2>&1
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
        if ((Test-Path $cfgPath) -and ([System.IO.File]::ReadAllText($cfgPath) -match '(?s)projectId\s*:(?:(?!\}).)*?["'']([0-9a-fA-F-]{36})["'']')) {
            return
        }

        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        Invoke-Npx @('--yes', '--loglevel=error', 'eas-cli', 'project:info') 2>&1 | Out-Null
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
        $projJsonRaw = Invoke-Npx @('--yes', '--loglevel=error', 'eas-cli', 'project:list', '--json') 2>$null
        $projListExit = $LASTEXITCODE
        $whoamiRaw = Invoke-Npx @('--yes', '--loglevel=error', 'eas-cli', 'whoami') 2>$null
        $ErrorActionPreference = $prevPref

        $projects = @()
        if ($projListExit -eq 0 -and $projJsonRaw) {
            $parsed = ConvertFrom-EasJsonOutput -RawOutput $projJsonRaw
            if ($parsed -is [System.Array]) { $projects = $parsed }
            elseif ($parsed) { $projects = @($parsed) }
        }

        Write-Host "`nEAS Project Options for ${PackageName}:" -ForegroundColor Cyan
        if ($projects.Count -gt 0) {
            for ($i = 0; $i -lt $projects.Count; $i++) {
                $pr = $projects[$i]
                $prId = Get-SafePropertyValue -Object $pr -Name 'id'
                $prFull = Get-SafePropertyValue -Object $pr -Name 'fullName'
                $prName = Get-SafePropertyValue -Object $pr -Name 'name'
                $fullName = if ($prFull) { $prFull } elseif ($prName) { "$prName ($prId)" } else { "$prId" }
                Write-Host ("  [{0}] Link existing project: {1} (id: {2})" -f ($i + 1), $fullName, $prId)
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
            $chosenId = Get-SafePropertyValue -Object $projects[$selIdx - 1] -Name 'id'
            if (-not $chosenId) { throw "Selected EAS project did not include an id." }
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
                Join-Path $_.FullName 'node_modules\pnpm\pnpm.exe'
                Join-Path $_.FullName 'native\pnpm.exe'
                Join-Path $_.FullName 'node_modules\.bin\pnpm.cmd'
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
    $script:NpxInvoker = Resolve-NpxInvoker

    if ($Mode -eq 'eas' -and -not $DryRun) {
        if (-not $script:NpxInvoker) {
            throw "npx (npx.cmd) is required on PATH for Mode=eas."
        }
        if (-not $env:EXPO_TOKEN -and $NonInteractive) {
            throw "EXPO_TOKEN environment variable is required when running Mode=eas with -NonInteractive."
        }
        if (-not $env:EXPO_TOKEN) {
            $prevPref = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            $whoami = Invoke-Npx @('--yes', '--loglevel=error', 'eas-cli', 'whoami') 2>&1
            $whoExit = $LASTEXITCODE
            $ErrorActionPreference = $prevPref
            if ($whoExit -ne 0) {
                Write-Host "`n[INFO] Not logged into Expo EAS." -ForegroundColor Yellow
                if (-not $NonInteractive) {
                    $doLogin = Read-Host "Would you like to run 'npx.cmd --yes eas-cli login' now? (y/N)"
                    if ($doLogin -match '^(y|yes)$') {
                        Invoke-Npx @('--yes', '--loglevel=error', 'eas-cli', 'login')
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
            $appDir = Join-Path (Join-Path $RepoRoot "apps") $pkgName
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
            Write-Host "[Pre-Flight] Workspace dependencies out of sync; running 'pnpm install --frozen-lockfile'..." -ForegroundColor Yellow
            $ErrorActionPreference = 'Continue'
            Invoke-Pnpm @('install', '--frozen-lockfile')
            $installExit = $LASTEXITCODE
            $ErrorActionPreference = $prevPref
            if ($installExit -ne 0) {
                throw "Workspace dependency sync (pnpm install --frozen-lockfile) failed with exit code $installExit"
            }
            $ErrorActionPreference = 'Continue'
            $tcRetryOut = Invoke-Pnpm @('--filter', '@socion/mobile-core', 'type-check') 2>&1
            $tcExit = $LASTEXITCODE
            $ErrorActionPreference = $prevPref
            $tcRetryOut | ForEach-Object { Write-Host $_ }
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
        $localOutDir = Join-Path (Join-Path $ArtifactRoot $t.Package) $BuildProfile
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
                $easArgs = @('--yes', '--loglevel=error', 'eas-cli', 'build', '--platform', $t.Platform, '--profile', $BuildProfile, '--json', '--non-interactive')
                $prevPref = $ErrorActionPreference
                $ErrorActionPreference = 'Continue'
                $easJsonRaw = Invoke-Npx $easArgs 2>&1
                $easExit = $LASTEXITCODE
                $ErrorActionPreference = $prevPref
                if ($easExit -ne 0) {
                    Write-Host ($easJsonRaw | Out-String) -ForegroundColor DarkGray
                    throw "EAS build failed for $($t.Package) (exit $easExit)"
                }
                $artifactUrl = $null
                $parsed = ConvertFrom-EasJsonOutput -RawOutput $easJsonRaw
                if ($parsed) {
                    $entry = if ($parsed -is [System.Array]) { $parsed[0] } else { $parsed }
                    $artifactsObj = Get-SafePropertyValue -Object $entry -Name 'artifacts'
                    $artifactUrl = Get-SafePropertyValue -Object $artifactsObj -Name 'buildUrl'
                }

                if ($artifactUrl) {
                    Write-Host "Downloading .$ext artifact to $expectedFile ..." -ForegroundColor Yellow
                    Invoke-WebRequest -Uri $artifactUrl -OutFile $expectedFile
                    $artifactLocation = "$expectedFile (EAS URL: $artifactUrl)"
                }
                else {
                    $artifactLocation = "Check Expo EAS dashboard (run 'npx.cmd --yes eas-cli build:list' in $($t.Path))"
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
    if (-not $NonInteractive -and -not $env:CI -and -not [Console]::IsInputRedirected) {
        Read-Host "`nPress Enter to exit"
    }
    exit $exitCode
}
