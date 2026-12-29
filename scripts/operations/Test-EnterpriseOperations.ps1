[CmdletBinding()]
param([string]$ReportPath='')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repositoryRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$Root = $repositoryRoot
$RunDir = Join-Path $Root ('.local\operations-tests-' + [Guid]::NewGuid().ToString('N'))
$LogsDir = Join-Path $RunDir 'logs'
$VenvDir = Join-Path $Root '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$BackendDir = Join-Path $Root 'apps\backend'
$InvocationId = [Guid]::NewGuid().ToString()
$Service = 'all'
$TargetEnv = 'local'
$EnvFile = ''
$StopDocker = $false
$DockerAll = $false
$DockerInfra = $false
$Force = $true
$NonInteractive = $true
$InvocationParameters = @{}
$cases = New-Object 'System.Collections.Generic.List[object]'
New-Item -ItemType Directory -Path $RunDir -Force | Out-Null
. (Join-Path $PSScriptRoot 'Enterprise.Operations.ps1')

$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $repositoryRoot 'enterprise.ps1'), [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'Enterprise script has syntax errors.' }
$wanted = @('Resolve-EnvFilePath','Read-EnvMap','Get-ComposeBaseArgs','Get-EnvironmentCatalog','Get-SeededDevRoles','Get-DockerServiceContainerState','Show-Dashboard','Invoke-Deploy','Invoke-Rollback','Invoke-LocalDatabaseRestore','Initialize-PythonEnvironment',
    'Stop-ProcessTree','Stop-AllLocalServices','Invoke-External','Start-TrackedBackgroundProcess','Ensure-Directory',
    'Invoke-FullStackE2E','Start-InfrastructureServices','Start-FullDockerStack','Show-PlatformLogs','Test-DockerServiceProtocolReady')
foreach ($definition in $ast.FindAll({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
    if ($definition.Name -in $wanted) { Invoke-Expression $definition.Extent.Text }
}

function Assert-Condition([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}
function Assert-Throws([scriptblock]$Operation) {
    $thrown = $false
    try { & $Operation } catch { $thrown = $true }
    Assert-Condition $thrown 'Expected operation to fail closed.'
}
function Run-Case([string]$Name, [scriptblock]$Operation) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $failure = ''
    $savedEnvironment=@{}
    $isolatedKeys=@('SOCIONAI_ENV_FILE','ENVIRONMENT','ENABLE_SANDBOX_MODE','DATABASE_URL','DATABASE_URL_SYNC','MIGRATION_DATABASE_URL','REDIS_URL','CELERY_BROKER_URL','CELERY_RESULT_BACKEND','S3_ENDPOINT_URL','S3_PUBLIC_ENDPOINT_URL','SMTP_HOST','SMTP_PORT','SMTP_USERNAME','SMTP_PASSWORD','EMAIL_PROVIDER','PYTHONPATH','PYTHONDONTWRITEBYTECODE')
    foreach ($key in $isolatedKeys) { $savedEnvironment[$key]=[Environment]::GetEnvironmentVariable($key,'Process'); [Environment]::SetEnvironmentVariable($key,$null,'Process') }
    try { & $Operation; Write-Host "PASS $Name" }
    catch { $failure = $_.Exception.Message; Write-Host "FAIL $Name - $failure" }
    finally { foreach ($key in $savedEnvironment.Keys) { [Environment]::SetEnvironmentVariable($key,$savedEnvironment[$key],'Process') } }
    $cases.Add(@{ Name=$Name; Failure=$failure; Seconds=$watch.Elapsed.TotalSeconds })
}

$ownedChild = $null
$trackedChild = $null
$failedChild = $null
$exitCodeChild = $null
$recordPath = Join-Path $RunDir 'owned-test.pid'
try {
    Run-Case 'The canonical pnpm pin selects a private native executable first' {
        & {
            $Root=Join-Path $RunDir 'pnpm-selection'
            $privateDirectory=Join-Path $Root '.local\tools\pnpm-12.25.1\native'
            New-Item -ItemType Directory -Path $privateDirectory -Force | Out-Null
            Set-Content -LiteralPath (Join-Path $Root 'package.json') -Value '{"packageManager":"pnpm@12.25.1"}'
            $privatePath=Join-Path $privateDirectory 'pnpm.exe'
            Set-Content -LiteralPath $privatePath -Value ''
            function Get-Command { throw 'Global pnpm must not override the private executable.' }
            Assert-Condition ((Get-SelectedPnpmPath) -eq $privatePath) 'The private native executable was not selected.'
            Set-Content -LiteralPath (Join-Path $Root 'package.json') -Value '{"packageManager":"pnpm@12.25.1-rc.1"}'
            Assert-Throws { Get-PnpmVersionPin }
        }
    }
    Run-Case 'The canonical pnpm pin also resolves the npm-installed pnpm.exe layout' {
        & {
            $Root=Join-Path $RunDir 'pnpm-npm-layout'
            $npmBinDir=Join-Path $Root '.local\tools\pnpm-12.25.1\node_modules\pnpm'
            New-Item -ItemType Directory -Path $npmBinDir -Force | Out-Null
            Set-Content -LiteralPath (Join-Path $Root 'package.json') -Value '{"packageManager":"pnpm@12.25.1"}'
            $exePath=Join-Path $npmBinDir 'pnpm.exe'
            Set-Content -LiteralPath $exePath -Value ''
            function Get-Command { throw 'Global pnpm must not override the private executable.' }
            Assert-Condition ((Get-SelectedPnpmPath) -eq $exePath) 'The private node_modules\pnpm\pnpm.exe layout was not selected.'
        }
    }
    Run-Case 'A fallback pnpm version must exactly match the canonical pin' {
        & {
            $expected=Get-PnpmVersionPin
            $script:pnpmProbeDirectory=''
            function Get-SelectedPnpmPath { return 'Invoke-MockedPnpmVersion' }
            function Invoke-MockedPnpmVersion {
                $script:pnpmProbeDirectory=(Get-Location).Path
                $global:LASTEXITCODE=0
                return '11.25.0'
            }
            Assert-Throws { Test-SelectedPnpmVersion }
            Assert-Condition ($script:pnpmProbeDirectory -eq ([IO.Path]::GetTempPath()).TrimEnd('\','/')) 'The pnpm probe could auto-switch from repository metadata.'
            function Invoke-MockedPnpmVersion { $global:LASTEXITCODE=0; return $expected }
            Assert-Condition ((Test-SelectedPnpmVersion) -eq $expected) 'Matching fallback pnpm was rejected.'
        }
    }
    Run-Case 'Local health probes use IPv4 while browser origins remain localhost' {
        foreach ($entry in Get-OperationsServiceCatalog | Where-Object { $_.Health }) {
            Assert-Condition (([Uri]$entry.Health).DnsSafeHost -eq '127.0.0.1') 'A local protocol probe still uses localhost.'
            Assert-Condition (([Uri]$entry.Url).DnsSafeHost -eq 'localhost') 'A browser origin changed.'
        }
    }
    Run-Case 'A listening service without a protocol probe remains unverified' {
        Assert-Condition (-not (Test-OperationsServiceReady -Entry @{Health='';Port=5432})) 'A port alone established readiness.'
        & {
            $script:probedHealth=''
            function Wait-HttpHealthy { param($Url,$TimeoutSeconds) $script:probedHealth=$Url; return $true }
            Assert-Condition (Test-OperationsServiceReady -Entry @{Health='http://127.0.0.1:8000/api/v1/health/ready'}) 'The protocol health result was not used.'
            Assert-Condition ($script:probedHealth -eq 'http://127.0.0.1:8000/api/v1/health/ready') 'Wrong health endpoint was probed.'
        }
    }
    Run-Case 'Readiness waits for a delayed auxiliary SMTP listener' {
        & {
            $script:auxiliaryAttempts=0
            function Test-PortInUse { param($Port) $script:auxiliaryAttempts++; return @{Occupied=($script:auxiliaryAttempts -ge 2)} }
            function Wait-HttpHealthy { param($Url,$TimeoutSeconds) return ($TimeoutSeconds -ge 1) }
            Assert-Condition (Test-OperationsServiceReady -Entry @{Health='http://127.0.0.1:8025/';AdditionalPorts=@(1025)} -TimeoutSeconds 2) 'A listener starting within the readiness budget was rejected.'
            Assert-Condition ($script:auxiliaryAttempts -ge 2) 'Auxiliary readiness was never retried.'
        }
    }
    Run-Case 'Unavailable auxiliary listeners fail within a bounded wait' {
        & {
            function Test-PortInUse { param($Port) return @{Occupied=$false} }
            function Wait-HttpHealthy { throw 'HTTP readiness must wait for the SMTP listener.' }
            $watch=[Diagnostics.Stopwatch]::StartNew()
            Assert-Condition (-not (Test-OperationsServiceReady -Entry @{Health='http://127.0.0.1:8025/';AdditionalPorts=@(1025)} -TimeoutSeconds 1)) 'An absent SMTP listener became ready.'
            Assert-Condition ($watch.Elapsed.TotalSeconds -lt 3) 'Auxiliary readiness exceeded its bounded wait.'
        }
    }
    Run-Case 'An older fallback uv is rejected before dependency changes' {
        & {
            $Root=Join-Path $RunDir 'old-uv-selection'
            function Get-Command { param($Name,$ErrorAction) return @{Name='uv'} }
            function uv { $global:LASTEXITCODE=0; return 'uv 0.11.8' }
            function Invoke-External { throw 'Dependencies must not change before runtime validation.' }
            $failure=''
            try { Initialize-PythonEnvironment } catch { $failure=$_.Exception.Message }
            Assert-Condition ($failure -like '*project uv >= 0.13.10*') 'An older uv did not fail at the version guard.'
            function uv { $global:LASTEXITCODE=0; return 'uv 0.14.0' }
            $newerFailure=''
            try { Initialize-PythonEnvironment } catch { $newerFailure=$_.Exception.Message }
            Assert-Condition ($newerFailure -notlike '*project uv >= 0.13.10*') 'An upgraded uv >= 0.13.10 should be accepted.'
        }
    }
    Run-Case 'Report selection uses only complete top-level audit indexes' {
        & {
            $Root=Join-Path $RunDir 'report-selection'
            $directory=Join-Path $Root 'reports\test-reports'
            foreach ($name in @('platform-audit-older','platform-audit-newer','platform-audit-incomplete','browser-results\nested-cache')) {
                New-Item -ItemType Directory -Path (Join-Path $directory $name) -Force | Out-Null
            }
            $older=Join-Path $directory 'platform-audit-older\index.html'
            $expected=Join-Path $directory 'platform-audit-newer\index.html'
            $noise=Join-Path $directory 'browser-results\nested-cache\index.html'
            foreach ($path in @($older,$expected,$noise)) { Set-Content -LiteralPath $path -Value '<html></html>' }
            (Get-Item -LiteralPath $older).LastWriteTimeUtc=[DateTime]::UtcNow.AddMinutes(-2)
            (Get-Item -LiteralPath $expected).LastWriteTimeUtc=[DateTime]::UtcNow.AddMinutes(-1)
            $OpenBrowser=$false; $NoBrowser=$true; $script:selectedAudit=''
            function Write-Host { param($Object) $script:selectedAudit=[string]$Object }
            function Start-Process { throw 'Report lookup must not open a browser.' }
            Show-LatestAuditReport
            Assert-Condition ($script:selectedAudit -eq $expected) 'A nested, incomplete or older report displaced the audit index.'
        }
    }
    Run-Case 'Nested test reports alone cannot masquerade as an audit report' {
        & {
            $Root=Join-Path $RunDir 'missing-audit'
            $noise=Join-Path $Root 'reports\test-reports\browser-results\index.html'
            New-Item -ItemType Directory -Path (Split-Path $noise -Parent) -Force | Out-Null
            Set-Content -LiteralPath $noise -Value '<html></html>'
            $OpenBrowser=$false; $NoBrowser=$true
            Assert-Throws { Show-LatestAuditReport }
        }
    }
    Run-Case 'QA never falls back to a DEV file' {
        $script:Root = $RunDir
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value 'ENVIRONMENT=development'
        $script:TargetEnv = 'qa'
        Assert-Throws { Resolve-EnvFilePath }
    }
    Run-Case 'PROD never falls back to a DEV file' {
        $script:TargetEnv = 'prod'
        Assert-Throws { Resolve-EnvFilePath }
    }
    Run-Case 'Missing explicit environment file fails' {
        $script:TargetEnv = 'local'
        $script:EnvFile = Join-Path $RunDir 'missing.env'
        Assert-Throws { Resolve-EnvFilePath }
        $script:EnvFile = ''
    }
    Run-Case 'Local environment resolves explicitly' {
        Assert-Condition ((Resolve-EnvFilePath) -eq (Join-Path $RunDir '.env')) 'Wrong local file.'
    }
    Run-Case 'Local execution rejects a production environment' {
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value "ENVIRONMENT=production`nENABLE_SANDBOX_MODE=true"
        Assert-Throws { Import-LocalRuntimeEnvironment }
    }
    Run-Case 'Local execution rejects live-provider mode' {
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value "ENVIRONMENT=development`nENABLE_SANDBOX_MODE=false"
        Assert-Throws { Import-LocalRuntimeEnvironment }
    }
    Run-Case 'Port overrides fail before startup' {
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value "ENVIRONMENT=development`nENABLE_SANDBOX_MODE=true`nAPI_PORT=9999"
        Assert-Throws { Import-LocalRuntimeEnvironment }
    }
    Run-Case 'Local execution rejects remote database endpoints' {
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value "ENVIRONMENT=development`nENABLE_SANDBOX_MODE=true`nDATABASE_URL=postgresql://qa.example.com/qa"
        Assert-Throws { Import-LocalRuntimeEnvironment }
    }
    $urlFixtures=@{
        DATABASE_URL='postgresql+asyncpg://app:sentinel-credential@127.0.0.1:5432/local'
        DATABASE_URL_SYNC='postgresql://app:sentinel-credential@localhost:5432/local'
        MIGRATION_DATABASE_URL='postgresql+asyncpg://admin:sentinel-credential@127.0.0.1:5432/local'
        REDIS_URL='redis://:sentinel-credential@127.0.0.1:6379/0'
        CELERY_BROKER_URL='redis://:sentinel-credential@localhost:6379/1'
        CELERY_RESULT_BACKEND='redis://:sentinel-credential@127.0.0.1:6379/2'
        S3_ENDPOINT_URL='http://127.0.0.1:9000'
        S3_PUBLIC_ENDPOINT_URL='http://localhost:9000'
    }
    foreach ($setting in $urlFixtures.Keys) {
        Run-Case "Explicit remote $setting is rejected without credential output" {
            $remote=$urlFixtures[$setting].Replace('127.0.0.1','remote.example.invalid').Replace('localhost','remote.example.invalid')
            $map=@{ENVIRONMENT='development';ENABLE_SANDBOX_MODE='true'}; $map[$setting]=$remote
            $caught=$false
            try { Assert-LocalRuntimeEndpoints -Map $map } catch {
                $caught=$true
                Assert-Condition ($_.Exception.Message -notmatch 'sentinel-credential|remote.example.invalid') 'Endpoint error disclosed a configured value.'
            }
            Assert-Condition $caught 'Remote endpoint passed the local guard.'
        }
        foreach ($inheritedValue in @('remote','local')) {
            Run-Case "Inherited $inheritedValue $setting is rejected when omitted from selected file" {
                $value=$urlFixtures[$setting]
                if ($inheritedValue -eq 'remote') { $value=$value.Replace('127.0.0.1','remote.example.invalid').Replace('localhost','remote.example.invalid') }
                [Environment]::SetEnvironmentVariable($setting,$value,'Process')
                Set-Content -LiteralPath (Join-Path $Root '.env') -Value "ENVIRONMENT=development
ENABLE_SANDBOX_MODE=true"
                Assert-Throws { Import-LocalRuntimeEnvironment }
            }
        }
    }
    $invalidCase=0
    foreach ($invalid in @('not-a-uri','http://localhost:5432/local','postgresql://app:sentinel-credential@localhost:5433/local','postgresql://localhost:5432/local?host=remote.example.invalid','postgresql://localhost:5432/local#remote')) {
        $invalidCase++
        Run-Case "Malformed scheme port query or fragment cannot redirect migration (case $invalidCase)" {
            Assert-Throws { Assert-LocalRuntimeEndpoints -Map @{MIGRATION_DATABASE_URL=$invalid} }
        }
    }
    Run-Case 'Explicit local migration target overrides inherited ambiguity and imports safely' {
        [Environment]::SetEnvironmentVariable('MIGRATION_DATABASE_URL','postgresql://remote.example.invalid/unmarked','Process')
        [Environment]::SetEnvironmentVariable('SOCIONAI_ENV_FILE','unrelated.env','Process')
        $lines=@('ENVIRONMENT=development','ENABLE_SANDBOX_MODE=true')
        foreach ($key in $urlFixtures.Keys) { $lines+=$key+'='+$urlFixtures[$key] }
        $lines+=@('SMTP_HOST=localhost','SMTP_PORT=1025','EMAIL_PROVIDER=local_capture','SMTP_USERNAME=','SMTP_PASSWORD=')
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value ($lines -join [Environment]::NewLine)
        Import-LocalRuntimeEnvironment
        Assert-Condition ($env:MIGRATION_DATABASE_URL -eq $urlFixtures.MIGRATION_DATABASE_URL) 'The explicit migration target was not selected.'
        Assert-Condition ($env:DATABASE_URL -eq $urlFixtures.DATABASE_URL) 'The explicit application target was not selected.'
        Assert-Condition ($env:SOCIONAI_ENV_FILE -eq [IO.Path]::GetFullPath((Join-Path $Root '.env'))) 'The explicit selected file did not replace the inherited settings selector.'
    }
    Run-Case 'Alternate DEV file selection replaces any inherited configuration selector' {
        & {
            $EnvFile=Join-Path $RunDir 'selected-local.env'
            [Environment]::SetEnvironmentVariable('SOCIONAI_ENV_FILE','unrelated.env','Process')
            $lines=@('ENVIRONMENT=development','ENABLE_SANDBOX_MODE=true','SMTP_HOST=localhost','SMTP_PORT=1025','EMAIL_PROVIDER=local_capture','SMTP_USERNAME=','SMTP_PASSWORD=')
            foreach ($key in $urlFixtures.Keys) { $lines+=$key+'='+$urlFixtures[$key] }
            Set-Content -LiteralPath $EnvFile -Value ($lines -join [Environment]::NewLine)
            Import-LocalRuntimeEnvironment
            Assert-Condition ($env:SOCIONAI_ENV_FILE -eq [IO.Path]::GetFullPath($EnvFile)) 'An alternate DEV file was not bound as the settings source.'
        }
    }
    foreach ($missingSetting in @('DATABASE_URL','DATABASE_URL_SYNC','MIGRATION_DATABASE_URL','REDIS_URL','CELERY_BROKER_URL','CELERY_RESULT_BACKEND','S3_ENDPOINT_URL','S3_PUBLIC_ENDPOINT_URL','SMTP_HOST','SMTP_PORT','EMAIL_PROVIDER','SMTP_USERNAME','SMTP_PASSWORD')) {
        Run-Case "Selected file must explicitly configure $missingSetting despite cwd environment fallback" {
            $complete=@{ENVIRONMENT='development';ENABLE_SANDBOX_MODE='true';SMTP_HOST='localhost';SMTP_PORT='1025';EMAIL_PROVIDER='local_capture';SMTP_USERNAME='';SMTP_PASSWORD=''}
            foreach ($key in $urlFixtures.Keys) { $complete[$key]=$urlFixtures[$key] }
            $complete.Remove($missingSetting)
            $lines=@(); foreach ($key in $complete.Keys) { $lines+=$key+'='+$complete[$key] }
            Set-Content -LiteralPath (Join-Path $Root '.env') -Value ($lines -join [Environment]::NewLine)
            Assert-Throws { Import-LocalRuntimeEnvironment }
        }
    }
    Run-Case 'Explicit blank optional overrides cannot inherit an unrelated cwd configuration' {
        $complete=@{ENVIRONMENT='development';ENABLE_SANDBOX_MODE='true';SMTP_HOST='127.0.0.1';SMTP_PORT='1025';EMAIL_PROVIDER='local_capture';SMTP_USERNAME='';SMTP_PASSWORD=''}
        foreach ($key in $urlFixtures.Keys) { $complete[$key]=$urlFixtures[$key] }
        $complete.MIGRATION_DATABASE_URL=''; $complete.S3_PUBLIC_ENDPOINT_URL=''
        $lines=@(); foreach ($key in $complete.Keys) { $lines+=$key+'='+$complete[$key] }
        Set-Content -LiteralPath (Join-Path $Root '.env') -Value ($lines -join [Environment]::NewLine)
        Import-LocalRuntimeEnvironment
        Assert-Condition ([string]::IsNullOrEmpty($env:MIGRATION_DATABASE_URL)) 'Optional migration override was not cleared.'
        Assert-Condition ([string]::IsNullOrEmpty($env:S3_PUBLIC_ENDPOINT_URL)) 'Optional public storage override was not cleared.'
        Assert-Condition ($env:SOCIONAI_ENV_FILE -eq [IO.Path]::GetFullPath((Join-Path $Root '.env'))) 'Blank settings were not bound to the selected file.'
    }
    foreach ($setting in @('SMTP_HOST','SMTP_PORT','EMAIL_PROVIDER','SMTP_USERNAME','SMTP_PASSWORD')) {
        Run-Case "Inherited $setting requires explicit selected-file configuration" {
            [Environment]::SetEnvironmentVariable($setting,'sentinel-credential','Process')
            Assert-Throws { Assert-LocalRuntimeEndpoints -Map @{} }
        }
    }
    Run-Case 'Local mail capture rejects external host wrong port and live SMTP mode' {
        Assert-Throws { Assert-LocalRuntimeEndpoints -Map @{SMTP_HOST='external.example.invalid'} }
        Assert-Throws { Assert-LocalRuntimeEndpoints -Map @{SMTP_PORT='587'} }
        Assert-Throws { Assert-LocalRuntimeEndpoints -Map @{EMAIL_PROVIDER='smtp'} }
        Assert-LocalRuntimeEndpoints -Map @{SMTP_HOST='::1';SMTP_PORT='1025';EMAIL_PROVIDER='sandbox_noop'}
    }
    Run-Case 'Database Redis and S3 readiness dispatch existing protocol helpers' {
        & {
            $script:probeKinds=@()
            function Invoke-OperationsPythonProbe { param($Kind,$TimeoutSeconds,$WorkerNode) $script:probeKinds+=@($Kind); return $true }
            foreach ($kind in @('database','redis','storage')) { Assert-Condition (Test-OperationsServiceReady -Entry @{Health='';Probe=$kind}) 'A supported protocol result was ignored.' }
            Assert-Condition (($script:probeKinds -join ',') -eq 'database,redis,storage') 'Wrong protocol helper was selected.'
            function Invoke-OperationsPythonProbe { param($Kind,$TimeoutSeconds,$WorkerNode) return $false }
            Assert-Condition (-not (Test-OperationsServiceReady -Entry @{Health='';Probe='database';Port=5432})) 'A failed SQL probe became healthy.'
        }
    }
    Run-Case 'Worker readiness requires ownership and the exact repository node reply' {
        & {
            $script:workerProbeNode=''
            function Get-OwnedTrackedProcess { param($PidPath) return $null }
            function Invoke-OperationsPythonProbe { throw 'An unowned worker was probed.' }
            Assert-Condition (-not (Test-OperationsServiceReady -Entry @{Health='';Probe='worker';WorkerNode='owned@localhost'})) 'An unowned worker became ready.'
            function Get-OwnedTrackedProcess { param($PidPath) return [pscustomobject]@{Id=1} }
            function Invoke-OperationsPythonProbe { param($Kind,$TimeoutSeconds,$WorkerNode) $script:workerProbeNode=$WorkerNode; return $true }
            Assert-Condition (Test-OperationsServiceReady -Entry @{Health='';Probe='worker';WorkerNode='owned@localhost'}) 'The exact owned worker response was rejected.'
            Assert-Condition ($script:workerProbeNode -eq 'owned@localhost') 'Worker ping was broadcast instead of targeted.'
        }
    }
    Run-Case 'Scheduler readiness requires owned PID and its genuine lease probe' {
        & {
            $script:leaseProcessId=0
            function Get-OwnedTrackedProcess { param($PidPath) return [pscustomobject]@{Id=4321} }
            function Invoke-OperationsPythonProbe { param($Kind,$TimeoutSeconds,$ExpectedProcessId) $script:leaseProcessId=$ExpectedProcessId; return ($Kind -eq 'scheduler') }
            Assert-Condition (Test-OperationsServiceReady -Entry @{Health='';Probe='scheduler'}) 'The exact scheduler lease result was ignored.'
            Assert-Condition ($script:leaseProcessId -eq 4321) 'Scheduler lease did not bind the owned process ID.'
            function Get-OwnedTrackedProcess { param($PidPath) return $null }
            Assert-Condition (-not (Test-OperationsServiceReady -Entry @{Health='';Probe='scheduler'})) 'An unowned scheduler lease was trusted.'
        }
    }
    Run-Case 'A scheduler PID alone never counts as protocol readiness' {
        Assert-Condition (-not (Test-OperationsServiceReady -Entry @{Health='';Port=0;Id='beat'})) 'Scheduler process status became a heartbeat claim.'
    }
    Run-Case 'Occupied native infrastructure must pass a real protocol result' {
        & {
            $Service='db'; $DockerInfra=$false
            function Test-PortInUse { param($Port) return @{Occupied=$true} }
            function Test-OperationsServiceReady { param($Entry,$TimeoutSeconds) return $false }
            function Invoke-External { throw 'Failed existing infrastructure must not trigger Docker adoption.' }
            Assert-Throws { Start-InfrastructureServices }
        }
    }
    Run-Case 'Public E2E delegates only to isolated service and portal verification' {
        & {
            $Root=$repositoryRoot; $Service='all'
            $script:e2eCall=$null
            function Initialize-EnvFile { throw 'Configured environment was touched.' }
            function Invoke-Migrations { throw 'Configured database was touched.' }
            function Start-InfrastructureServices { throw 'Configured infrastructure was touched.' }
            function Invoke-External { param($Executable,$Arguments) $script:e2eCall=@{Executable=$Executable;Arguments=$Arguments}; return @{ExitCode=0;Output=@()} }
            Invoke-FullStackE2E
            Assert-Condition ($script:e2eCall.Executable -eq 'powershell.exe') 'E2E did not use the supported PowerShell verifier.'
            Assert-Condition ('-VerifyPortals' -in $script:e2eCall.Arguments) 'E2E omitted the real portal workflows.'
            Assert-Condition ((Join-Path $Root 'scripts\testing\verify_backend_services.ps1') -in $script:e2eCall.Arguments) 'E2E did not select the disposable verifier.'
        }
    }
    Run-Case 'Real Python probe wrapper accepts helper success and hides helper exceptions' {
        & {
            $VenvPython=Join-Path $repositoryRoot '.local\venv-latest\Scripts\python.exe'
            $BackendDir=Join-Path $RunDir 'protocol-fixture'
            $core=Join-Path $BackendDir 'app\core'
            New-Item -ItemType Directory -Path $core -Force | Out-Null
            Set-Content -LiteralPath (Join-Path $BackendDir 'app\__init__.py') -Value ''
            Set-Content -LiteralPath (Join-Path $core '__init__.py') -Value ''
            [Environment]::SetEnvironmentVariable('PYTHONDONTWRITEBYTECODE','1','Process')
            $success=@'
async def check_database_health():
    return True, 'isolated protocol fixture'
class Engine:
    async def dispose(self):
        pass
engine = Engine()
'@
            Set-Content -LiteralPath (Join-Path $core 'database.py') -Value $success
            Assert-Condition (Invoke-OperationsPythonProbe -Kind database -TimeoutSeconds 2) 'The actual Python wrapper did not recognize helper success.'
            $failure=$success.Replace("return True, 'isolated protocol fixture'","raise RuntimeError('sentinel-credential')")
            Set-Content -LiteralPath (Join-Path $core 'database.py') -Value $failure
            Assert-Condition (-not (Invoke-OperationsPythonProbe -Kind database -TimeoutSeconds 2)) 'A failed helper was reported healthy.'
        }
    }
    Run-Case 'Real S3 probe requires signed read-only XML response and ignores inherited proxies' {
        & {
            $VenvPython=Join-Path $repositoryRoot '.local\venv-latest\Scripts\python.exe'
            $BackendDir=Join-Path $RunDir 's3-protocol-fixture'
            $core=Join-Path $BackendDir 'app\core'
            New-Item -ItemType Directory -Path $core -Force | Out-Null
            Set-Content -LiteralPath (Join-Path $BackendDir 'app\__init__.py') -Value ''
            Set-Content -LiteralPath (Join-Path $core '__init__.py') -Value ''
            [Environment]::SetEnvironmentVariable('PYTHONDONTWRITEBYTECODE','1','Process')
            $storage=@'
class Settings:
    S3_ENDPOINT_URL = 'http://127.0.0.1:9000'
settings = Settings()
def build_s3_headers(method, path):
    assert (method, path) == ('GET', '/')
    return {'Authorization': 'test-signature'}
'@
            Set-Content -LiteralPath (Join-Path $core 'storage.py') -Value $storage
            $transport=@'
class AsyncClient:
    def __init__(self, timeout, trust_env):
        assert trust_env is False
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        pass
    async def get(self, url, headers):
        assert url == 'http://127.0.0.1:9000/'
        assert headers == {'Authorization': 'test-signature'}
        return type('Response', (), {'status_code': STATUS, 'text': CONTENT})()
'@
            $httpxPath=Join-Path $BackendDir 'httpx.py'
            foreach ($fixture in @(@{Status='200';Content="'<ListAllMyBucketsResult/>'";Ready=$true},@{Status='403';Content="'<Error/>'";Ready=$false},@{Status='200';Content="'<html/>'";Ready=$false})) {
                Set-Content -LiteralPath $httpxPath -Value ($transport.Replace('STATUS',$fixture.Status).Replace('CONTENT',$fixture.Content))
                Assert-Condition ((Invoke-OperationsPythonProbe -Kind storage -TimeoutSeconds 2) -eq $fixture.Ready) 'The S3 probe accepted an unauthenticated or non-S3 response.'
            }
        }
    }
    Run-Case 'Force cannot bypass deployment gate' { Assert-Throws { Invoke-Deploy } }
    Run-Case 'Force cannot bypass restore gate' { Assert-Throws { Invoke-Rollback } }
    Run-Case 'Menu cannot hang non-interactive execution' { Assert-Throws { Show-EnterpriseMenu } }
    $script:Root = $repositoryRoot
    $shellName = if ($PSVersionTable.PSEdition -eq 'Core') { 'pwsh.exe' } else { 'powershell.exe' }
    $ownedChild = Start-Process -FilePath (Join-Path $PSHOME $shellName) -ArgumentList @('-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 60') -WindowStyle Hidden -PassThru
    Run-Case 'Bare PID records never establish ownership' {
        Set-Content -LiteralPath $recordPath -Value $ownedChild.Id
        Assert-Condition (-not (Get-OwnedTrackedProcess $recordPath)) 'Legacy PID was trusted.'
        Assert-Throws { Stop-ProcessTree -ProcessId $ownedChild.Id -RecordPath $recordPath }
        Assert-Condition (-not $ownedChild.HasExited) 'Unverified process was stopped.'
    }
    Run-Case 'Executable and creation time establish ownership' {
        Save-TrackedProcessIdentity -PidPath $recordPath -Process $ownedChild
        Assert-Condition ((Get-OwnedTrackedProcess $recordPath).Id -eq $ownedChild.Id) 'Owned process not recognized.'
    }
    Run-Case 'Transient empty metadata is retried using fresh OS information' {
        & {
            $script:metadataAttempts=0
            function Get-Process {
                param([int]$Id,[string]$ErrorAction)
                $script:metadataAttempts++
                if ($script:metadataAttempts -eq 1) {
                    $candidate=[pscustomobject]@{StartTime=$ownedChild.StartTime;Path='';MainModule=[pscustomobject]@{FileName=''}}
                    $candidate | Add-Member -MemberType ScriptMethod -Name Refresh -Value { }
                    return $candidate
                }
                return Microsoft.PowerShell.Management\Get-Process -Id $Id -ErrorAction Stop
            }
            function Get-CimInstance { param($ClassName,$Filter,$Property,$OperationTimeoutSec,$ErrorAction) return $null }
            Save-TrackedProcessIdentity -PidPath $recordPath -Process $ownedChild -ExpectedExecutablePath (Join-Path $PSHOME $shellName)
            Assert-Condition ($script:metadataAttempts -ge 2) 'Transient unavailable metadata was not retried.'
        }
        Assert-Condition ((Get-OwnedTrackedProcess $recordPath).Id -eq $ownedChild.Id) 'Retried identity did not match the real process.'
    }
    Run-Case 'An unexpected executable never receives an ownership record' {
        $mismatchPath=Join-Path $RunDir 'mismatch.pid'
        Assert-Throws { Save-TrackedProcessIdentity -PidPath $mismatchPath -Process $ownedChild -ExpectedExecutablePath (Join-Path $Root 'AGENTS.md') }
        Assert-Condition (-not (Test-Path -LiteralPath "$mismatchPath.json")) 'A guessed executable identity was written.'
        Assert-Condition (-not $ownedChild.HasExited) 'Saving an existing identity stopped a process.'
    }
    Run-Case 'Failed identity recording stops the fresh launch through its own handle' {
        & {
            function Save-TrackedProcessIdentity {
                param($PidPath,$Process,$ExpectedExecutablePath)
                $script:failedChild=$Process
                Set-Content -LiteralPath "$PidPath.json" -Value '{"partial":true}'
                throw 'Simulated unavailable process metadata.'
            }
            Assert-Throws {
                Start-TrackedBackgroundProcess -Name 'failed-identity-test' -FilePath (Join-Path $PSHOME $shellName) -ArgumentList @('-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 60') -WorkingDirectory $Root -LogFileName 'failed-identity.log' -PidFileName 'failed-identity.pid'
            }
        }
        Assert-Condition ($script:failedChild.WaitForExit(5000)) 'Newly launched process was left running after identity recording failed.'
        Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $RunDir 'failed-identity.pid.json'))) 'Partial identity remains after a failed launch.'
    }
    Run-Case 'Tracked launcher records a fresh native process' {
        $script:trackedChild=Start-TrackedBackgroundProcess -Name 'recorded-launch-test' -FilePath (Join-Path $PSHOME $shellName) -ArgumentList @('-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 60') -WorkingDirectory $Root -LogFileName 'recorded-launch.log' -PidFileName 'recorded-launch.pid'
        Assert-Condition ((Get-OwnedTrackedProcess (Join-Path $RunDir 'recorded-launch.pid')).Id -eq $script:trackedChild.Id) 'Fresh native launch lacks verified ownership.'
    }
    Run-Case 'Returned tracked handle retains its actual exit code' {
        $script:exitCodeChild=Start-TrackedBackgroundProcess -Name 'exit-code-test' -FilePath (Join-Path $PSHOME $shellName) -ArgumentList @('-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 2; exit 7') -WorkingDirectory $Root -LogFileName 'exit-code.log' -PidFileName 'exit-code.pid'
        Assert-Condition ($script:exitCodeChild.WaitForExit(10000)) 'Tiny exit-code child did not finish.'
        Assert-Condition ($script:exitCodeChild.ExitCode -eq 7) 'The returned process lost its actual exit code.'
    }
    Run-Case 'Reused PID with different creation time is rejected' {
        $record = Get-Content -LiteralPath "$recordPath.json" -Raw | ConvertFrom-Json
        $record.StartTimeUtcTicks = '0'
        $record | ConvertTo-Json | Set-Content -LiteralPath "$recordPath.json"
        Assert-Condition (-not (Get-OwnedTrackedProcess $recordPath)) 'Stale identity was trusted.'
        Save-TrackedProcessIdentity -PidPath $recordPath -Process $ownedChild
    }
    Run-Case 'E2E preserves processes from a different invocation' {
        Stop-AllLocalServices -OnlyInvocationId 'another-invocation' -SkipDockerStop
        Assert-Condition (-not $ownedChild.HasExited) 'Pre-existing process was stopped.'
    }
    Run-Case 'Record cleanup cannot escape runtime directory' {
        Assert-Throws { Remove-TrackedProcessRecord -PidPath (Join-Path $repositoryRoot 'AGENTS.md') }
        Assert-Condition (Test-Path -LiteralPath (Join-Path $repositoryRoot 'AGENTS.md')) 'Workspace file was removed.'
    }
    Run-Case 'Selected stop preserves other services' {
        $script:Service = 'web-admin'
        Stop-AllLocalServices -SkipDockerStop
        Assert-Condition (-not $ownedChild.HasExited) 'Unselected process was stopped.'
        $script:Service = 'all'
    }
    Run-Case 'Owned temporary process can be stopped and record removed' {
        Stop-AllLocalServices -OnlyInvocationId $InvocationId -SkipDockerStop
        Assert-Condition ($ownedChild.WaitForExit(5000)) 'Owned process failed to stop.'
        Assert-Condition (-not (Test-Path -LiteralPath $recordPath)) 'Tracking record remains.'
    }
    Run-Case 'Full Docker startup clears host routing env and uses migrate service' {
        & {
            $script:dockerCalls = New-Object 'System.Collections.Generic.List[object]'
            $script:observedSmtp = @()
            function Test-DockerAvailable { return $true }
            function Get-ComposeBaseArgs { return @('compose', '-f', 'docker-compose.yml') }
            function Show-Dashboard { }
            function Invoke-External {
                param($Executable, $Arguments)
                $script:dockerCalls.Add(@($Executable) + @($Arguments))
                $script:observedSmtp += [Environment]::GetEnvironmentVariable('SMTP_HOST', 'Process')
                return @{ ExitCode = 0; Output = @() }
            }
            [Environment]::SetEnvironmentVariable('SMTP_HOST', 'localhost', 'Process')
            try {
                Start-FullDockerStack
                Assert-Condition ($script:dockerCalls.Count -eq 2) 'Expected up and migrate calls.'
                Assert-Condition ('up' -in $script:dockerCalls[0]) 'First Compose call did not start stack.'
                Assert-Condition (('run' -in $script:dockerCalls[1]) -and ('migrate' -in $script:dockerCalls[1])) 'Migrations did not run via migrate service.'
                Assert-Condition (-not ('exec' -in $script:dockerCalls[1])) 'Migrations must not execute inside backend container.'
                Assert-Condition (@($script:observedSmtp | Where-Object { $_ }).Count -eq 0) 'Host SMTP_HOST leaked into Docker Compose invocation.'
                Assert-Condition ([Environment]::GetEnvironmentVariable('SMTP_HOST', 'Process') -eq 'localhost') 'Host SMTP_HOST was not restored after Docker Compose call.'
            } finally {
                [Environment]::SetEnvironmentVariable('SMTP_HOST', $null, 'Process')
            }
        }
    }
    Run-Case 'Local logs inspector supports beat service log file' {
        & {
            $LogsDir = Join-Path $RunDir 'beat-logs'
            New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null
            Set-Content -LiteralPath (Join-Path $LogsDir 'beat.log') -Value 'beat-heartbeat-ok'
            $script:Service = 'beat'
            $script:DockerAll = $false
            $script:Tail = $false
            function Test-DockerAvailable { throw 'Docker fallback must not run when local beat.log exists.' }
            $captured = Show-PlatformLogs | Out-String
            Assert-Condition ($captured -match 'beat-heartbeat-ok') 'beat.log was not read by Show-PlatformLogs.'
            $script:Service = 'all'
        }
    }
    Run-Case 'Interactive menu items map only to valid enterprise actions' {
        $actionParam = $ast.ParamBlock.Parameters | Where-Object { $_.Name.VariablePath.UserPath -eq 'Action' } | Select-Object -First 1
        $validateAttr = $actionParam.Attributes | Where-Object { $_.TypeName.Name -eq 'ValidateSet' } | Select-Object -First 1
        $allowedActions = @($validateAttr.PositionalArguments | ForEach-Object { $_.Value })
        $menuItems = @(Get-EnterpriseMenuItems)
        Assert-Condition ($menuItems.Count -eq 23) 'Expected 23 interactive menu items.'
        foreach ($item in $menuItems) {
            Assert-Condition ($item[0] -in $allowedActions) "Menu item action '$($item[0])' is not in enterprise.ps1 ValidateSet."
        }
    }
    Run-Case 'Local restore blocks QA/PROD and rejects paths outside backups' {
        & {
            $BackupDir = Join-Path $RunDir 'backups'
            New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
            $TargetEnv = 'prod'
            $BackupFile = Join-Path $BackupDir 'snap.sql'
            Assert-Throws { Invoke-LocalDatabaseRestore }
            $TargetEnv = 'local'
            $BackupFile = Join-Path $RunDir 'outside.sql'
            Set-Content -LiteralPath $BackupFile -Value '-- sql'
            Assert-Throws { Invoke-LocalDatabaseRestore }
        }
    }
    Run-Case 'Interactive start and restart prompt for Docker or native mode when infra is down' {
        & {
            function Test-PortInUse { param($Port) return @{ Occupied = $false } }
            function Read-Host { param($Prompt) return '1' }
            $params = Resolve-EnterpriseMenuParameters -SelectedAction 'start' -BaseParameters @{}
            Assert-Condition ($params.Action -eq 'start' -and $params.DockerInfra -eq $true) 'Option 1 did not select -DockerInfra.'
            function Read-Host { param($Prompt) return '2' }
            $params2 = Resolve-EnterpriseMenuParameters -SelectedAction 'restart' -BaseParameters @{}
            Assert-Condition ($params2.Action -eq 'restart' -and $params2.DockerAll -eq $true) 'Option 2 did not select -DockerAll.'
            function Read-Host { param($Prompt) return '0' }
            $cancelled = Resolve-EnterpriseMenuParameters -SelectedAction 'start' -BaseParameters @{}
            Assert-Condition ($null -eq $cancelled) 'Cancel did not abort menu start.'
        }
    }
    Run-Case 'Interactive stop prompts for Docker shutdown when Compose containers are running' {
        & {
            function Test-DockerAvailable { return $true }
            function Get-ComposeBaseArgs { return @('compose','-f','docker-compose.yml') }
            function Invoke-External { param($Executable,$Arguments) return @{ ExitCode = 0; Output = @('container123') } }
            function Read-Host { param($Prompt) return 'y' }
            $params = Resolve-EnterpriseMenuParameters -SelectedAction 'stop' -BaseParameters @{}
            Assert-Condition ($params.StopDocker -eq $true) 'Interactive stop did not propagate -StopDocker.'
        }
    }
    Run-Case 'Interactive migrate and seed offer Docker infra when port 5432 is unavailable' {
        & {
            function Test-PortInUse { param($Port) return @{ Occupied = $false } }
            function Read-Host { param($Prompt) return '' }
            $params = Resolve-EnterpriseMenuParameters -SelectedAction 'migrate' -BaseParameters @{}
            Assert-Condition ($params.DockerInfra -eq $true) 'Default migrate prompt did not select -DockerInfra.'
            function Read-Host { param($Prompt) return 'n' }
            $paramsNo = Resolve-EnterpriseMenuParameters -SelectedAction 'seed' -BaseParameters @{}
            Assert-Condition (-not $paramsNo.ContainsKey('DockerInfra')) 'Declining Docker infra still set -DockerInfra.'
        }
    }
    Run-Case 'Invoke-LocalStart executes steps in sequential 1-through-7 order' {
        & {
            $script:order = New-Object 'System.Collections.Generic.List[string]'
            $script:DockerAll = $false
            $script:Service = 'all'
            function Test-Prerequisites { $script:order.Add('1-prerequisites') }
            function Initialize-EnvFile { $script:order.Add('2-env') }
            function Start-InfrastructureServices { $script:order.Add('3-infra') }
            function Initialize-PythonEnvironment { $script:order.Add('4-python') }
            function Initialize-FrontendDependencies { $script:order.Add('5-frontend') }
            function Invoke-Migrations { $script:order.Add('6-migrate') }
            function Start-LocalApplications { $script:order.Add('7-apps') }
            Invoke-LocalStart
            Assert-Condition (($script:order -join ',') -eq '1-prerequisites,2-env,3-infra,4-python,5-frontend,6-migrate,7-apps') ("Unexpected start order: " + ($script:order -join ','))
        }
    }
    Run-Case 'Compose base args enforce plain progress and disable ANSI console UI' {
        & {
            function Resolve-EnvFilePath { param([switch]$ProductionPreferred) return '' }
            $argsList = @(Get-ComposeBaseArgs)
            Assert-Condition (('--progress' -in $argsList) -and ('plain' -in $argsList)) 'Missing --progress plain in Get-ComposeBaseArgs.'
            Assert-Condition (('--ansi' -in $argsList) -and ('never' -in $argsList)) 'Missing --ansi never in Get-ComposeBaseArgs.'
        }
    }
    Run-Case 'Full Docker startup sets and restores BUILDKIT_PROGRESS and COMPOSE_ANSI' {
        & {
            $script:seenBuildKit = @()
            $script:seenAnsi = @()
            function Test-DockerAvailable { return $true }
            function Get-ComposeBaseArgs { return @('compose', '--progress', 'plain', '--ansi', 'never', '-f', 'docker-compose.yml') }
            function Show-Dashboard { }
            function Invoke-External {
                param($Executable, $Arguments)
                $script:seenBuildKit += [Environment]::GetEnvironmentVariable('BUILDKIT_PROGRESS', 'Process')
                $script:seenAnsi += [Environment]::GetEnvironmentVariable('COMPOSE_ANSI', 'Process')
                return @{ ExitCode = 0; Output = @() }
            }
            [Environment]::SetEnvironmentVariable('BUILDKIT_PROGRESS', $null, 'Process')
            [Environment]::SetEnvironmentVariable('COMPOSE_ANSI', $null, 'Process')
            Start-FullDockerStack
            Assert-Condition (@($script:seenBuildKit | Where-Object { $_ -eq 'plain' }).Count -eq 2) 'BUILDKIT_PROGRESS=plain was not active during Docker Compose calls.'
            Assert-Condition (@($script:seenAnsi | Where-Object { $_ -eq 'never' }).Count -eq 2) 'COMPOSE_ANSI=never was not active during Docker Compose calls.'
            Assert-Condition ([string]::IsNullOrEmpty([Environment]::GetEnvironmentVariable('BUILDKIT_PROGRESS', 'Process'))) 'BUILDKIT_PROGRESS was not restored.'
            Assert-Condition ([string]::IsNullOrEmpty([Environment]::GetEnvironmentVariable('COMPOSE_ANSI', 'Process'))) 'COMPOSE_ANSI was not restored.'
        }
    }
    Run-Case 'Docker worker and beat protocol helper probes running containers' {
        & {
            $script:execCalls = New-Object 'System.Collections.Generic.List[string]'
            function Get-DockerServiceContainerState { param([string]$ServiceName) return @{ State = 'running'; Health = 'healthy' } }
            function Get-ComposeBaseArgs { return @('compose', '--progress', 'plain', '--ansi', 'never', '-f', 'docker-compose.yml') }
            function Invoke-External {
                param($Executable, $Arguments)
                $joined = ($Arguments -join ' ')
                $script:execCalls.Add($joined)
                return @{ ExitCode = 0; Output = @('pong') }
            }
            Assert-Condition (Test-DockerServiceProtocolReady -ServiceName 'worker') 'Worker Docker probe failed.'
            Assert-Condition (Test-DockerServiceProtocolReady -ServiceName 'beat') 'Beat Docker probe failed.'
            Assert-Condition ($script:execCalls[0] -match 'exec -T worker') 'Worker probe did not exec inside worker container.'
            Assert-Condition ($script:execCalls[1] -match 'exec -T beat') 'Beat probe did not exec inside beat container.'
        }
    }
    Run-Case 'Dashboard displays DEV/QA/PROD URLs and seeded DEV roles without leaking env secrets' {
        & {
            $Root = $repositoryRoot
            $VenvPython = Join-Path $repositoryRoot '.local\venv-latest\Scripts\python.exe'
            $VenvDir = Split-Path (Split-Path $VenvPython -Parent) -Parent
            $BackendDir = Join-Path $repositoryRoot 'apps\backend'
            $TargetEnv = 'local'
            $EnvFile = Join-Path $RunDir 'dashboard-test.env'
            $sentinelSecret = 'sentinel-super-secret-value-never-print'
            Set-Content -LiteralPath $EnvFile -Value @(
                'ENVIRONMENT=development',
                'RELEASE_CHANNEL=dev',
                'ENABLE_SANDBOX_MODE=true',
                'DEBUG=true',
                'EMAIL_PROVIDER=local_capture',
                'POSTGRES_DB=marketing_platform',
                'APP_POSTGRES_USER=socionai_app',
                "APP_POSTGRES_PASSWORD=$sentinelSecret",
                "POSTGRES_PASSWORD=$sentinelSecret",
                "REDIS_PASSWORD=$sentinelSecret",
                "JWT_SECRET_KEY=$sentinelSecret",
                "AES_SECRET_KEY=$sentinelSecret"
            )
            [Environment]::SetEnvironmentVariable('SOCIONAI_ENV_FILE', $EnvFile, 'Process')
            function Get-DockerServiceContainerState { param([string]$ServiceName) return $null }
            $outputText = (& {
                $InformationPreference = 'Continue'
                Show-Dashboard 6>&1 | Out-String
            })
            Assert-Condition ($outputText -match 'LIVE LOCAL / DEV ENDPOINTS') 'Dashboard did not render live endpoints.'
            Assert-Condition ($outputText -match 'ENVIRONMENT MATRIX') 'Dashboard did not render environment matrix.'
            Assert-Condition ($outputText -match 'admin@socionai\.example\.com') 'Dashboard did not render seeded admin role.'
            Assert-Condition (-not $outputText.Contains($sentinelSecret)) 'Dashboard leaked an infrastructure secret.'
            $catalog = @(Get-EnvironmentCatalog)
            Assert-Condition ($catalog.Count -eq 3 -and ($catalog.Name -join ',') -eq 'DEV,QA,PROD') 'Environment catalog did not include DEV, QA, and PROD.'
            $roles = @(Get-SeededDevRoles)
            Assert-Condition ($roles.Count -eq 7) ("Expected 7 seeded DEV roles, got " + $roles.Count)
            Assert-Condition (@($roles | Where-Object { $_.email -eq 'admin@socionai.example.com' }).Count -eq 1) 'Platform admin role missing.'
            Assert-Condition (@($roles | Where-Object { $_.email -eq 'agency@socionai.example.com' }).Count -eq 1) 'Partner agency role missing.'
        }
    }
} finally {
    foreach ($testChild in @($ownedChild,$trackedChild,$failedChild,$exitCodeChild)) {
        if ($testChild -and -not $testChild.HasExited) {
            # These handles belong solely to tiny children launched by this test.
            $testChild.Kill()
            $testChild.WaitForExit()
        }
    }
    $resolved = [IO.Path]::GetFullPath($RunDir)
    $allowed = [IO.Path]::GetFullPath((Join-Path $repositoryRoot '.local')) + [IO.Path]::DirectorySeparatorChar
    if (-not $resolved.StartsWith($allowed, [StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid test cleanup path.' }
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
if ($ReportPath) {
    $absoluteReport = [IO.Path]::GetFullPath($ReportPath)
    New-Item -ItemType Directory -Path (Split-Path $absoluteReport -Parent) -Force | Out-Null
    $document = New-Object System.Xml.XmlDocument
    $suite = $document.CreateElement('testsuite')
    $suite.SetAttribute('name','enterprise-operations')
    $suite.SetAttribute('tests',$cases.Count.ToString())
    $failed = @($cases | Where-Object { $_.Failure }).Count
    $suite.SetAttribute('failures',$failed.ToString())
    $suite.SetAttribute('errors','0')
    $document.AppendChild($suite) | Out-Null
    foreach ($case in $cases) {
        $node = $document.CreateElement('testcase')
        $node.SetAttribute('name',$case.Name)
        $node.SetAttribute('time',$case.Seconds.ToString([Globalization.CultureInfo]::InvariantCulture))
        if ($case.Failure) { $failure=$document.CreateElement('failure'); $failure.InnerText=$case.Failure; $node.AppendChild($failure) | Out-Null }
        $suite.AppendChild($node) | Out-Null
    }
    $document.Save($absoluteReport)
}
$failures = @($cases | Where-Object { $_.Failure }).Count
Write-Host "$($cases.Count) cases; $failures failures."
if ($failures) { exit 1 }
