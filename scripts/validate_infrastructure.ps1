<#
.SYNOPSIS
    Check repository PowerShell syntax, template presence and Compose configuration.
.DESCRIPTION
    Configuration checks use explicit example files for DEV, QA and PROD. They do
    not start services, install tools or verify application behavior or deployment.
#>
[CmdletBinding()]
param([string]$ReportPath='')

Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$repositoryRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$runId=[Guid]::NewGuid().ToString('N')
$started=[DateTime]::UtcNow.ToString('o')
$checks=New-Object 'System.Collections.Generic.List[object]'
$inputs=@{}

function Add-ValidationCheck {
    param([string]$Name,[ValidateSet('PASSED','FAILED','BLOCKED')][string]$Status,[string]$Detail)
    $checks.Add(@{name=$Name;status=$Status;detail=$Detail})
    Write-Host "[$Status] $Name - $Detail"
}

function Get-ValidationFile {
    param([string]$RelativePath)
    $path=Join-Path $repositoryRoot $RelativePath
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $hash=Get-ValidationHash $path
    if (-not $inputs.ContainsKey($RelativePath)) { $inputs[$RelativePath]=$hash }
    elseif ($inputs[$RelativePath] -ne $hash) { Add-ValidationCheck "input-stability:$RelativePath" 'BLOCKED' 'A checked input changed during validation.' }
    return $path
}

function Get-ValidationHash {
    param([string]$Path)
    $algorithm=[Security.Cryptography.SHA256]::Create()
    $stream=[IO.File]::OpenRead($Path)
    try { return ([BitConverter]::ToString($algorithm.ComputeHash($stream))).Replace('-','').ToLowerInvariant() }
    finally { $stream.Dispose(); $algorithm.Dispose() }
}

function Test-ComposeTemplate {
    param([string]$EnvironmentName,[object]$DockerCommand)
    $overlay="infrastructure/docker/docker-compose.$($EnvironmentName.ToLowerInvariant()).yml"
    $template=if ($EnvironmentName -eq 'PROD') { '.env.production.example' } else { ".env.$($EnvironmentName.ToLowerInvariant()).example" }
    $basePath=Get-ValidationFile 'docker-compose.yml'
    $overlayPath=Get-ValidationFile $overlay
    $templatePath=Get-ValidationFile $template
    if (-not $basePath -or -not $overlayPath -or -not $templatePath) {
        Add-ValidationCheck "compose:$EnvironmentName" 'BLOCKED' 'A required base, overlay or example environment file is missing.'
        return
    }
    if (-not $DockerCommand) {
        Add-ValidationCheck "compose:$EnvironmentName" 'BLOCKED' 'Docker CLI is unavailable; configuration was not tested.'
        return
    }
    # Shell variables override --env-file. Remove interpolation inputs only in
    # this process while validating examples, then restore inherited values.
    $variableNames=@('COMPOSE_FILE','COMPOSE_PROJECT_NAME','COMPOSE_PROFILES','COMPOSE_ENV_FILES','COMPOSE_DISABLE_ENV_FILE','COMPOSE_PATH_SEPARATOR')
    foreach ($path in @($basePath,$overlayPath,$templatePath)) {
        $content=[IO.File]::ReadAllText($path)
        foreach ($match in [regex]::Matches($content,'\$\{([A-Za-z_][A-Za-z0-9_]*)')) { $variableNames+=$match.Groups[1].Value }
        foreach ($match in [regex]::Matches($content,'(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=')) { $variableNames+=$match.Groups[1].Value }
    }
    $previous=@{}
    try {
        foreach ($name in ($variableNames | Select-Object -Unique)) {
            $previous[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
            [Environment]::SetEnvironmentVariable($name,$null,'Process')
        }
        $arguments=@('compose','--project-directory',$repositoryRoot,'--env-file',$templatePath,'-f',$basePath,'-f',$overlayPath,'config','--quiet')
        $global:LASTEXITCODE=0
        $previousPreference=$ErrorActionPreference
        $ErrorActionPreference='Continue'
        try { $null=& $DockerCommand @arguments 2>&1; $code=$LASTEXITCODE }
        finally { $ErrorActionPreference=$previousPreference }
        if ($code -eq 0) {
            Add-ValidationCheck "compose:$EnvironmentName" 'PASSED' 'Base plus selected overlay parsed using its explicit example environment.'
        } else {
            Add-ValidationCheck "compose:$EnvironmentName" 'FAILED' "Compose configuration returned exit code $code; output withheld to protect configuration values."
        }
    } catch {
        Add-ValidationCheck "compose:$EnvironmentName" 'BLOCKED' 'Compose configuration could not execute; output withheld to protect configuration values.'
    } finally {
        foreach ($name in $previous.Keys) { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
    }
}

$commit=$null
$scripts=@()
Push-Location $repositoryRoot
try {
    Write-Host '[Infrastructure] Static syntax, file presence and template configuration checks only.'
    try {
        $inventoryText=(& git -C $repositoryRoot ls-files --cached --others --exclude-standard -z -- '*.ps1' 2>$null | Out-String)
        if ($LASTEXITCODE -ne 0) { throw 'Git inventory failed.' }
        $scripts=@($inventoryText.TrimEnd([char]13,[char]10).Split([char[]]@([char]0),[StringSplitOptions]::RemoveEmptyEntries) | Sort-Object -Unique)
        if (-not $scripts.Count) { throw 'No PowerShell scripts found.' }
        foreach ($script in $scripts) {
            $path=Get-ValidationFile $script
            if (-not $path) { Add-ValidationCheck "syntax:$script" 'FAILED' 'Inventory entry is missing.'; continue }
            $tokens=$null; $parseErrors=$null
            $null=[Management.Automation.Language.Parser]::ParseFile($path,[ref]$tokens,[ref]$parseErrors)
            $status=if ($parseErrors.Count) { 'FAILED' } else { 'PASSED' }
            Add-ValidationCheck "syntax:$script" $status "AST parsing only; $($parseErrors.Count) syntax errors."
        }
    } catch { Add-ValidationCheck 'syntax:inventory' 'BLOCKED' 'Git script inventory could not be read; syntax coverage is unverified.' }

    $master=Get-ValidationFile '.env.example'
    $requiredVariables=@('DATABASE_URL','REDIS_URL','JWT_SECRET_KEY','AES_SECRET_KEY','CORS_ORIGINS','ENABLE_SANDBOX_MODE','EMAIL_PROVIDER','SMTP_HOST','SMTP_PORT','OTP_EXPIRY_MINUTES','S3_ENDPOINT_URL')
    foreach ($name in $requiredVariables) {
        $present=$master -and ([IO.File]::ReadAllText($master) -match ('(?m)^\s*'+[regex]::Escape($name)+'\s*='))
        $status=if ($present) { 'PASSED' } else { 'FAILED' }
        Add-ValidationCheck "template-key:$name" $status 'Checks active key presence only; values are not printed.'
    }

    $requiredFiles=@(
        'infrastructure/docker/Dockerfile.backend','infrastructure/docker/Dockerfile.web-admin',
        'infrastructure/docker/Dockerfile.web-customer','infrastructure/docker/Dockerfile.partner-portal',
        'apps/customer-android-app/package.json','apps/customer-android-app/eas.json',
        '.github/workflows/pr-validation.yml','.github/workflows/deploy-dev.yml',
        '.github/workflows/promote-qa.yml','.github/workflows/deploy-prod.yml','playwright.config.ts',
        'scripts/testing/ensure_e2e_admin.py','scripts/testing/generate_e2e_report.py'
    )
    foreach ($name in $requiredFiles) {
        $status=if (Get-ValidationFile $name) { 'PASSED' } else { 'FAILED' }
        Add-ValidationCheck "presence:$name" $status 'File presence only; behavior is not verified.'
    }
    $dockerCommand=Get-Command docker -ErrorAction SilentlyContinue
    foreach ($environmentName in @('DEV','QA','PROD')) { Test-ComposeTemplate $environmentName $dockerCommand }
    if ($scripts.Count) {
        $latestInventory=(& git -C $repositoryRoot ls-files --cached --others --exclude-standard -z -- '*.ps1' 2>$null | Out-String)
        $latestScripts=@($latestInventory.TrimEnd([char]13,[char]10).Split([char[]]@([char]0),[StringSplitOptions]::RemoveEmptyEntries) | Sort-Object -Unique)
        if ($LASTEXITCODE -ne 0 -or ($latestScripts -join [char]0) -ne ($scripts -join [char]0)) {
            Add-ValidationCheck 'syntax:inventory-stability' 'BLOCKED' 'Script inventory changed or became unavailable during validation.'
        }
    }
    try {
        $candidate=(& git -C $repositoryRoot rev-parse --verify HEAD 2>$null | Out-String).Trim()
        if ($LASTEXITCODE -eq 0) { $commit=$candidate }
    } catch { $commit=$null }
} catch { Add-ValidationCheck 'validator' 'FAILED' 'Static validation could not finish; internal command output withheld.' }
finally { Pop-Location }

$changed=@($inputs.Keys | Where-Object {
    $path=Join-Path $repositoryRoot $_
    -not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-ValidationHash $path) -ne $inputs[$_]
})
if ($changed.Count) { Add-ValidationCheck 'input-stability' 'BLOCKED' 'A checked input changed during validation.' }
if (-not $ReportPath) { $ReportPath="reports/test-reports/infrastructure-$runId.json" }
$absoluteReport=if ([IO.Path]::IsPathRooted($ReportPath)) { [IO.Path]::GetFullPath($ReportPath) } else { [IO.Path]::GetFullPath((Join-Path $repositoryRoot $ReportPath)) }
New-Item -ItemType Directory -Path (Split-Path $absoluteReport -Parent) -Force | Out-Null
@{
    schema_version=1
    scope='Static syntax, file/key presence and DEV/QA/PROD example Compose configuration only; no application, service or release verification.'
    provenance=@{repository_root=$repositoryRoot;git_commit=$commit;run_id=$runId;started_at=$started;completed_at=[DateTime]::UtcNow.ToString('o')}
    input_sha256=$inputs
    checks=@($checks.ToArray())
} | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath $absoluteReport -Encoding UTF8
Write-Host "Evidence: $absoluteReport"
if (@($checks | Where-Object {$_.status -ne 'PASSED'}).Count) { exit 1 }
Write-Host '[Infrastructure] Requested static checks passed; application behavior remains outside this check.'
exit 0
