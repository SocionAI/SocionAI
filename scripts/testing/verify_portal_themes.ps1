[CmdletBinding()]
param(
    [string]$PythonExecutable='',
    [ValidateSet('themes','workflows')][string]$Mode='themes',
    [string]$ApiUrl='',
    [string]$MailpitUrl='',
    [string]$StorageUrl='',
    [string]$StorageBucket='',
    [ValidateRange(0,65535)][int]$AdminPort=0,
    [ValidateRange(0,65535)][int]$CustomerPort=0,
    [string]$ReportDirectory='',
    [ValidatePattern('^(?:[0-9a-fA-F]{32})?$')][string]$InvocationId=''
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
function Get-PortalEvidenceSha256([string]$Path) {
    $stream=[IO.File]::OpenRead($Path)
    $hasher=[Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($hasher.ComputeHash($stream))).Replace('-','').ToLowerInvariant() }
    finally { $hasher.Dispose(); $stream.Dispose() }
}
$Root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if (-not $PythonExecutable) { $PythonExecutable=Join-Path $Root '.local\venv-latest\Scripts\python.exe' }
if (-not $InvocationId) { $InvocationId=[Guid]::NewGuid().ToString('N') }
$RunDir=Join-Path $Root ".local\run\ui-$InvocationId"
if (Test-Path -LiteralPath $RunDir) { throw 'Portal verification requires a new invocation; existing process records will not be adopted.' }
$stamp=[DateTime]::UtcNow.ToString('yyyyMMdd_HHmmss')
$reportPrefix=if ($Mode -eq 'workflows') { 'portal-workflows' } else { 'portal-ui' }
if (-not $ReportDirectory) { $ReportDirectory=Join-Path $Root "reports\test-reports\$reportPrefix-$stamp-$InvocationId" }
$reportDirectory=[IO.Path]::GetFullPath($ReportDirectory)
$allowedReports=[IO.Path]::GetFullPath((Join-Path $Root "reports\test-reports")).TrimEnd('\','/')+[IO.Path]::DirectorySeparatorChar
if (-not $reportDirectory.StartsWith($allowedReports,[StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $reportDirectory)) { throw "A new report directory within this workspace test reports is required." }
$LogsDir=Join-Path $reportDirectory 'logs'
$Service='all'; $StopDocker=$false; $DockerAll=$false
$tokens=$null; $parseErrors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $Root 'enterprise.ps1'),[ref]$tokens,[ref]$parseErrors)
if ($parseErrors.Count) { throw 'Operational script has syntax errors.' }
$wanted=@('Ensure-Directory','Invoke-External','Start-TrackedBackgroundProcess','Stop-ProcessTree','Stop-AllLocalServices','Wait-HttpHealthy')
foreach ($definition in $ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst]},$false)) {
    if ($definition.Name -in $wanted) { Invoke-Expression $definition.Extent.Text }
}
. (Join-Path $Root 'scripts\operations\Enterprise.Operations.ps1')
function Get-FreeTestPort {
    $listener=New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback,0)
    $listener.Start()
    try { return $listener.LocalEndpoint.Port } finally { $listener.Stop() }
}
function Assert-PortalPortUnused {
    param([int]$Port)
    if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Portal ports must be unprivileged local ports.' }
    $listener=New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback,$Port)
    $listener.ExclusiveAddressUse=$true
    try { $listener.Start() }
    catch { throw 'A requested portal port is already in use; no existing service will be adopted or stopped.' }
    finally { $listener.Stop() }
}
function Get-LoopbackServiceOrigin {
    param([string]$Value)
    $serviceUri=$null
    if (-not [Uri]::TryCreate($Value,[UriKind]::Absolute,[ref]$serviceUri)) { throw 'An absolute local service URL is required.' }
    if ($serviceUri.Scheme -ne 'http' -or -not $serviceUri.IsLoopback -or
        $serviceUri.DnsSafeHost -notin @('localhost','127.0.0.1','::1','[::1]') -or
        $serviceUri.UserInfo -or $serviceUri.Query -or $serviceUri.Fragment -or $serviceUri.AbsolutePath -ne '/') {
        throw 'Test service URLs must be plain HTTP loopback origins without credentials, paths or query parameters.'
    }
    return $serviceUri.GetLeftPart([UriPartial]::Authority)
}
function Assert-OwnedPortalAlive {
    param([string]$PidPath,[int]$ExpectedProcessId)
    $owned=Get-OwnedTrackedProcess -PidPath $PidPath
    if (-not $owned -or $owned.Id -ne $ExpectedProcessId) { throw 'The newly launched portal process exited or its identity changed; an unknown service will not be adopted.' }
    $record=Get-Content -LiteralPath "$PidPath.json" -Raw | ConvertFrom-Json
    if ($record.OwnerInvocationId -ne $InvocationId) { throw 'The portal process does not belong to this verification invocation.' }
    $owned.Refresh()
    if ($owned.HasExited) { throw 'The newly launched portal exited before verification completed.' }
}
function Get-SourceContext {
    $result=Invoke-External -Executable $PythonExecutable -Arguments @((Join-Path $Root 'scripts\testing\platform_audit.py'),'--environment','DEV','--context') -Quiet
    return (($result.Output | Out-String) | ConvertFrom-Json)
}
Ensure-Directory $reportDirectory
$before=Get-SourceContext
$started=[DateTime]::UtcNow.ToString('o')
$watch=[Diagnostics.Stopwatch]::StartNew()
$status='BLOCKED'; $detail='UI prerequisites unavailable.'; $exitCode=1
$browserCommandStarted=$false
$bundleIds=@{}
$portalRecords=@()
$taskModule=if ($Mode -eq 'workflows') { 'cookie-authentication' } else { 'theme-and-runtime-banner' }
$taskCategory=if ($Mode -eq 'workflows') { 'end-to-end' } else { 'responsive-ui' }
$taskSuite=if ($Mode -eq 'workflows') { 'playwright-real-cookie-workflows' } else { 'playwright-ui-fixtures' }
$environmentKeys=@('ADMIN_URL','CUSTOMER_URL','MOBILE_URL','API_URL','MAILPIT_URL','E2E_MAILPIT_URL','E2E_STORAGE_URL','E2E_STORAGE_BUCKET','E2E_ISOLATED_PORTAL_WORKFLOWS','E2E_REPORT_DIR','CI','NODE_ENV','NEXT_TELEMETRY_DISABLED','NO_COLOR','FORCE_COLOR')
$savedEnvironment=@{}
foreach ($key in $environmentKeys) { $savedEnvironment[$key]=[Environment]::GetEnvironmentVariable($key,'Process') }
Push-Location $Root
try {
    $nodeVersion=(Get-Content -LiteralPath (Join-Path $Root '.node-version') -Raw).Trim()
    $node=Join-Path $Root ".local\tools\node-v$nodeVersion-win-x64\node.exe"
    if (-not (Test-Path -LiteralPath $node -PathType Leaf)) {
        $sysNode=Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($sysNode) { $node=$sysNode.Source }
    }
    if (-not (Test-Path -LiteralPath $node -PathType Leaf)) { throw 'Prepare Node.js (>= .node-version) first.' }
    $observedNode=(& $node --version 2>&1 | Out-String).Trim().TrimStart('v')
    if ($LASTEXITCODE -ne 0 -or $observedNode -notmatch '^\d+\.\d+\.\d+$' -or ([Version]$observedNode -lt [Version]$nodeVersion)) {
        throw "Node.js >= $nodeVersion is required (found $observedNode)."
    }
    $buildResult=Invoke-External -Executable $PythonExecutable -Arguments @((Join-Path $Root 'scripts\testing\build_provenance.py'),'--verify','--fingerprint',$before.workspace_fingerprint) -Quiet
    $verifiedBundles=($buildResult.Output | Out-String) | ConvertFrom-Json
    foreach ($bundle in $verifiedBundles.PSObject.Properties) { $bundleIds[$bundle.Name]=$bundle.Value.build_id }
    if ($Mode -eq 'workflows') {
        if (-not $ApiUrl -or -not $MailpitUrl -or $AdminPort -eq 0 -or $CustomerPort -eq 0) { throw 'Real workflows require explicit isolated API and email inbox origins and caller-reserved AdminPort and CustomerPort.' }
        $ApiUrl=Get-LoopbackServiceOrigin -Value $ApiUrl
        $StorageUrl=Get-LoopbackServiceOrigin -Value $StorageUrl
        if (([Uri]$StorageUrl).Port -lt 1024 -or $StorageBucket -cne ('audit-'+$InvocationId.Substring(0,12))) { throw 'Real workflows require the exact invocation-owned storage origin and bucket.' }
        if ($MailpitUrl) { $MailpitUrl=Get-LoopbackServiceOrigin -Value $MailpitUrl }
        if (-not (Wait-HttpHealthy -Url "$ApiUrl/api/v1/health/ready" -TimeoutSeconds 15)) { throw 'The isolated API is not ready for real portal workflows.' }
        $descriptor=Invoke-WebRequest -Uri "$ApiUrl/api/v1/platform/environment" -UseBasicParsing -TimeoutSec 10 -MaximumRedirection 0 | Select-Object -ExpandProperty Content | ConvertFrom-Json
        if ($descriptor.success -isnot [bool] -or -not $descriptor.success -or
            $descriptor.data.sandbox_mode -isnot [bool] -or $descriptor.data.sandbox_mode -ne $true -or
            $descriptor.data.environment_tier -isnot [string] -or $descriptor.data.environment_tier -notin @('DEV','SANDBOX','TEST')) {
            throw 'Real portal workflows require a verified development/testing sandbox API.'
        }
        if ($MailpitUrl -and -not (Wait-HttpHealthy -Url $MailpitUrl -TimeoutSeconds 10)) { throw 'The configured development email inbox is not ready.' }
    } else {
        if ($AdminPort -eq 0) { $AdminPort=Get-FreeTestPort }
        if ($CustomerPort -eq 0) { do { $CustomerPort=Get-FreeTestPort } while ($CustomerPort -eq $AdminPort) }
        $ApiUrl='http://localhost:8000'
        $MailpitUrl=''
        $StorageUrl=''; $StorageBucket=''
    }
    if ($AdminPort -eq $CustomerPort) { throw 'Admin and Customer portals must use different unused ports.' }
    Assert-PortalPortUnused -Port $AdminPort
    Assert-PortalPortUnused -Port $CustomerPort
    $portalHost=if ($Mode -eq 'workflows') { 'localhost' } else { '127.0.0.1' }
    $env:ADMIN_URL="http://$($portalHost):$AdminPort"
    $env:CUSTOMER_URL="http://$($portalHost):$CustomerPort"
    [Environment]::SetEnvironmentVariable('MOBILE_URL',$null,'Process')
    $env:API_URL=$ApiUrl
    $env:MAILPIT_URL=$MailpitUrl
    $env:E2E_MAILPIT_URL=$MailpitUrl
    $env:E2E_STORAGE_URL=$StorageUrl
    $env:E2E_STORAGE_BUCKET=$StorageBucket
    [Environment]::SetEnvironmentVariable('E2E_ISOLATED_PORTAL_WORKFLOWS',$(if ($Mode -eq 'workflows') { '1' } else { $null }),'Process')
    $env:E2E_REPORT_DIR=$reportDirectory
    $env:CI='true'; $env:NODE_ENV='production'; $env:NEXT_TELEMETRY_DISABLED='1'
    [Environment]::SetEnvironmentVariable('NO_COLOR',$null,'Process')
    [Environment]::SetEnvironmentVariable('FORCE_COLOR',$null,'Process')
    foreach ($entry in @(@{Name='admin-portal';Url=$env:ADMIN_URL},@{Name='customer-portal';Url=$env:CUSTOMER_URL})) {
        $port=([Uri]$entry.Url).Port.ToString()
        $appDirectory=Join-Path $Root "apps\$($entry.Name)"
        $next=Join-Path $appDirectory 'node_modules\next\dist\bin\next'
        $pidPath=Join-Path $RunDir "$($entry.Name).pid"
        if (Test-Path -LiteralPath $pidPath) { throw 'An unexpected portal process record already exists for this new invocation.' }
        $launched=Start-TrackedBackgroundProcess -Name $entry.Name -FilePath $node -ArgumentList @(('"'+$next+'"'),'start','--hostname','127.0.0.1','--port',$port) -WorkingDirectory $appDirectory -LogFileName "$($entry.Name).log" -PidFileName "$($entry.Name).pid"
        $portalRecords+=@{PidPath=$pidPath;ProcessId=$launched.Id}
        # Probe the exact IPv4 listener; browser localhost origins preserve Strict cookies.
        if (-not (Wait-HttpHealthy -Url "http://127.0.0.1:$port" -TimeoutSeconds 30)) { throw 'A temporary portal failed readiness; existing services were preserved.' }
        Assert-OwnedPortalAlive -PidPath $pidPath -ExpectedProcessId $launched.Id
    }
    if ($Mode -eq 'workflows') {
        $mobileDistDir = Join-Path $Root 'apps\mobile\dist-web'
        if (Test-Path -LiteralPath (Join-Path $mobileDistDir 'index.html')) {
            $MobilePort = Get-FreeTestPort
            while ($MobilePort -eq $AdminPort -or $MobilePort -eq $CustomerPort) { $MobilePort = Get-FreeTestPort }
            Assert-PortalPortUnused -Port $MobilePort
            $env:MOBILE_URL = "http://$($portalHost):$MobilePort"
            $mobilePidPath = Join-Path $RunDir 'mobile-web.pid'
            if (Test-Path -LiteralPath $mobilePidPath) { throw 'An unexpected mobile portal process record already exists for this new invocation.' }
            $mobileLaunched = Start-TrackedBackgroundProcess -Name 'mobile-web' -FilePath $PythonExecutable -ArgumentList @('-m','http.server',$MobilePort.ToString(),'--bind','127.0.0.1','--directory',$mobileDistDir) -WorkingDirectory $mobileDistDir -LogFileName 'mobile-web.log' -PidFileName 'mobile-web.pid'
            $portalRecords += @{PidPath=$mobilePidPath;ProcessId=$mobileLaunched.Id}
            if (-not (Wait-HttpHealthy -Url "http://127.0.0.1:$MobilePort" -TimeoutSeconds 15)) { throw 'The temporary mobile web server failed readiness; existing services were preserved.' }
            Assert-OwnedPortalAlive -PidPath $mobilePidPath -ExpectedProcessId $mobileLaunched.Id
        }
    }
    $status='FAILED'
    $browserCommandStarted=$true
    $cli=Join-Path $Root 'node_modules\@playwright\test\cli.js'
    $specs=if ($Mode -eq 'workflows') {
        $baseSpecs=@('tests/e2e/playwright/admin-portal.spec.ts','tests/e2e/playwright/customer-portal.spec.ts','tests/e2e/playwright/cookie-portal-workflows.spec.ts','tests/e2e/playwright/global-search-isolation.spec.ts','tests/e2e/playwright/automation-workflows.spec.ts','tests/e2e/playwright/analytics-bi.spec.ts','tests/e2e/playwright/crm.spec.ts','tests/e2e/playwright/creative-studio.spec.ts','tests/e2e/playwright/seo.spec.ts','tests/e2e/playwright/responsive-layout.spec.ts')
        if ($env:MOBILE_URL) { $baseSpecs += 'tests/e2e/playwright/mobile-app.spec.ts' }
        $baseSpecs
    } else { @('tests/e2e/playwright/theme-persistence.spec.ts') }
    $browserArguments=@(('"'+$cli+'"'),'test')+@($specs)+@('--project=chromium','--retries=0','--workers=1')
    $browser=Start-TrackedBackgroundProcess -Name 'portal-browser' -FilePath $node -ArgumentList $browserArguments -WorkingDirectory $Root -LogFileName 'browser.log' -PidFileName 'portal-browser.pid'
    $browser.WaitForExit()
    $exitCode=$browser.ExitCode
    $status=if ($exitCode -eq 0) { 'PASSED' } else { 'FAILED' }
    if ($exitCode -eq 0) {
        $browserEvidence=Get-Content -LiteralPath (Join-Path $reportDirectory 'playwright-results.json') -Raw | ConvertFrom-Json
        $requiredCases=if ($Mode -eq 'workflows') { if ($env:MOBILE_URL) { 44 } else { 43 } } else { 16 }
        if ($browserEvidence.stats.expected -ne $requiredCases -or
            $browserEvidence.stats.unexpected -ne 0 -or $browserEvidence.stats.skipped -ne 0 -or $browserEvidence.stats.flaky -ne 0) {
            throw 'Browser results did not execute the complete required scope without skipped tests.'
        }
    }
    foreach ($portalRecord in $portalRecords) { Assert-OwnedPortalAlive -PidPath $portalRecord.PidPath -ExpectedProcessId $portalRecord.ProcessId }
    $detail=if ($Mode -eq 'workflows') {
        'Actual production portal bundles and isolated sandbox API: Admin, Customer, Cookie, Automation, Analytics & BI, CRM, Creative Studio, and SEO & SMO, and global search isolation browser workflows (19 specs) plus multi-device portrait/landscape responsive layout verification (24 specs). External provider behavior uses sandbox adapters; no live provider or native app verification.'
    } else {
        'Actual portal bundles; mocked runtime metadata/readiness. No API, database, worker or provider workflow verification.'
    }
} catch {
    $status=if ($browserCommandStarted) { 'FAILED' } else { 'BLOCKED' }
    $exitCode=1
    $detail=$_.Exception.Message
    Write-Host "[$status] $detail"
} finally {
    try { Stop-AllLocalServices -OnlyInvocationId $InvocationId -SkipDockerStop }
    catch { $status='BLOCKED'; $exitCode=1; $detail='Temporary browser service cleanup failed; inspect the owned process records.' }
    finally {
        foreach ($key in $environmentKeys) { [Environment]::SetEnvironmentVariable($key,$savedEnvironment[$key],'Process') }
        Pop-Location
    }
    $after=Get-SourceContext
    if ($before.workspace_fingerprint -ne $after.workspace_fingerprint) {
        $status='BLOCKED'; $exitCode=1
        $detail='Source changed during browser verification; rebuild and rerun before using these results.'
    }
    $context=@{}
    foreach ($property in $before.PSObject.Properties) { $context[$property.Name]=$property.Value }
    $context.run_id=$InvocationId; $context.started_at=$started
    $context.completed_at=[DateTime]::UtcNow.ToString('o')
    $context.workspace_fingerprint_before=$before.workspace_fingerprint
    $context.workspace_fingerprint_after=$after.workspace_fingerprint
    $context.portal_build_ids=$bundleIds
    $artifacts=@()
    $jsonPath=Join-Path $reportDirectory 'playwright-results.json'
    if (Test-Path -LiteralPath $jsonPath) {
        $artifacts+=@{format='playwright';path='playwright-results.json';sha256=(Get-PortalEvidenceSha256 $jsonPath);application='web-portals';module=$taskModule;category=$taskCategory;suite=$taskSuite}
    }
    $commandName=if ($Mode -eq 'workflows') { 'Real cookie portal browser workflows' } else { 'Isolated portal UI browser command' }
    $manifest=@{provenance=$context;artifacts=$artifacts;results=@(@{record_type='command';application='web-portals';module=$taskModule;category=$taskCategory;suite=$taskSuite;name=$commandName;status=$status;duration_seconds=$watch.Elapsed.TotalSeconds;details=$detail;exit_code=$exitCode})}
    [IO.File]::WriteAllText((Join-Path $reportDirectory 'results.json'),($manifest | ConvertTo-Json -Depth 12),(New-Object Text.UTF8Encoding($false)))
    Write-Host "[UI REPORT] $reportDirectory"
}
if ($exitCode -ne 0) { exit 1 }
