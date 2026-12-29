# Shared operations helpers; dot-source without starting or stopping services.
Set-StrictMode -Version Latest

function Assert-LocalRuntimeEndpoints {
    param([hashtable]$Map)
    $policies=@{
        DATABASE_URL=@{Schemes=@('postgresql','postgresql+asyncpg','postgresql+psycopg','postgresql+psycopg2');Port=5432}
        DATABASE_URL_SYNC=@{Schemes=@('postgresql','postgresql+asyncpg','postgresql+psycopg','postgresql+psycopg2');Port=5432}
        MIGRATION_DATABASE_URL=@{Schemes=@('postgresql','postgresql+asyncpg','postgresql+psycopg','postgresql+psycopg2');Port=5432}
        REDIS_URL=@{Schemes=@('redis','rediss');Port=6379}
        CELERY_BROKER_URL=@{Schemes=@('redis','rediss');Port=6379}
        CELERY_RESULT_BACKEND=@{Schemes=@('redis','rediss');Port=6379}
        S3_ENDPOINT_URL=@{Schemes=@('http','https');Port=9000}
        S3_PUBLIC_ENDPOINT_URL=@{Schemes=@('http','https');Port=9000}
    }
    foreach ($key in @('SMTP_HOST','SMTP_PORT','EMAIL_PROVIDER','SMTP_USERNAME','SMTP_PASSWORD')) {
        $inherited=[Environment]::GetEnvironmentVariable($key,'Process')
        if (-not $Map.ContainsKey($key) -and -not [string]::IsNullOrWhiteSpace($inherited)) { throw "Inherited $key is not configured in the selected DEV file." }
    }
    if (($Map.ContainsKey('SMTP_HOST') -and $Map.SMTP_HOST -notin @('localhost','127.0.0.1','::1')) -or
        ($Map.ContainsKey('SMTP_PORT') -and $Map.SMTP_PORT -ne '1025') -or
        ($Map.ContainsKey('EMAIL_PROVIDER') -and $Map.EMAIL_PROVIDER -notin @('local_capture','sandbox_noop'))) {
        throw 'Invalid local SMTP_HOST, SMTP_PORT or EMAIL_PROVIDER; use loopback DEV capture or sandbox_noop.'
    }
    foreach ($key in $policies.Keys) {
        $inherited=[Environment]::GetEnvironmentVariable($key,'Process')
        if (-not $Map.ContainsKey($key)) {
            if (-not [string]::IsNullOrWhiteSpace($inherited)) { throw "Inherited $key is not configured in the selected DEV file." }
            continue
        }
        $raw=([string]$Map[$key]).Trim()
        if (-not $raw -and $key -in @('MIGRATION_DATABASE_URL','S3_PUBLIC_ENDPOINT_URL')) { continue }
        $uri=$null
        if (-not [Uri]::TryCreate($raw,[UriKind]::Absolute,[ref]$uri)) { throw "Invalid local endpoint for $key." }
        $policy=$policies[$key]
        $port=if ($uri.Port -eq -1) { $policy.Port } else { $uri.Port }
        if ($uri.Scheme -notin $policy.Schemes -or $uri.DnsSafeHost -notin @('localhost','127.0.0.1','::1','[::1]') -or
            $port -ne $policy.Port -or $uri.Query -or $uri.Fragment -or ($raw.IndexOf([char]92) -ge 0)) {
            throw "Invalid local endpoint for $key. Use its supported loopback scheme and native port without query or fragment."
        }
    }
}

function Import-LocalRuntimeEnvironment {
    if ($TargetEnv -notin @('local','dev')) { throw 'Local services may only load a DEV environment.' }
    $path = Resolve-EnvFilePath
    if (-not $path) { Initialize-EnvFile -Quiet; $path = Resolve-EnvFilePath }
    $map = Read-EnvMap $path
    if (-not $map.ContainsKey('ENVIRONMENT') -or $map['ENVIRONMENT'] -notin @('development','testing','sandbox')) {
        throw 'Local mutation requires an explicitly configured development, testing or sandbox environment.'
    }
    if (-not $map.ContainsKey('ENABLE_SANDBOX_MODE') -or $map['ENABLE_SANDBOX_MODE'] -notin @('true','1')) {
        throw 'Local operations require ENABLE_SANDBOX_MODE=true; no live provider actions are allowed.'
    }
    $ports = @{ API_PORT='8000'; POSTGRES_PORT='5432'; DB_PORT='5432'; REDIS_PORT='6379'; SMTP_PORT='1025'; MINIO_PORT='9000'; CUSTOMER_PORT='3000'; PARTNER_PORT='3001'; ADMIN_PORT='3002'; MAILPIT_PORT='8025' }
    foreach ($key in $ports.Keys) {
        if ($map.ContainsKey($key) -and $map[$key] -ne $ports[$key]) { throw "Unsupported local port override for $key." }
    }
    # Pydantic also reads cwd .env; require explicit routing values in this selected file.
    $required=@('DATABASE_URL','DATABASE_URL_SYNC','MIGRATION_DATABASE_URL','REDIS_URL','CELERY_BROKER_URL','CELERY_RESULT_BACKEND','S3_ENDPOINT_URL','S3_PUBLIC_ENDPOINT_URL','SMTP_HOST','SMTP_PORT','EMAIL_PROVIDER','SMTP_USERNAME','SMTP_PASSWORD')
    foreach ($key in $required) {
        if (-not $map.ContainsKey($key)) { throw "Configure $key explicitly in the selected DEV file; optional migration or public storage overrides may be blank." }
    }
    Assert-LocalRuntimeEndpoints -Map $map
    foreach ($key in $map.Keys) { [Environment]::SetEnvironmentVariable($key, [string]$map[$key], 'Process') }
    [Environment]::SetEnvironmentVariable('SOCIONAI_ENV_FILE',[IO.Path]::GetFullPath($path),'Process')
}

function Show-LatestAuditReport {
    $directory = Join-Path $Root 'reports\test-reports'
    $latest = $null
    if (Test-Path -LiteralPath $directory) {
        $latest = Get-ChildItem -LiteralPath $directory -Filter 'platform-audit-*' -Directory |
            Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } |
            ForEach-Object { Get-Item -LiteralPath (Join-Path $_.FullName 'index.html') -ErrorAction SilentlyContinue } |
            Where-Object { $_ -is [IO.FileInfo] -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } |
            Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    }
    if (-not $latest) { throw 'No audit report exists. Run -Action Audit first.' }
    Write-Host $latest.FullName
    if ($OpenBrowser -and -not $NoBrowser) { Start-Process -FilePath $latest.FullName -WindowStyle Hidden | Out-Null }
}

function Invoke-LocalStart {
    Test-Prerequisites
    Initialize-EnvFile
    if ($DockerAll) {
        if ($Service -ne 'all') { throw 'Full Docker startup requires -Service all.' }
        Start-FullDockerStack
        return
    }
    if ($Service -in @('db','redis','minio')) { Start-InfrastructureServices; return }
    if ($Service -in @('all','backend','worker','beat')) {
        Start-InfrastructureServices
    }
    if ($Service -notin @('web-admin','web-customer')) { Initialize-PythonEnvironment }
    if ($Service -in @('all','web-admin','web-customer')) { Initialize-FrontendDependencies }
    if ($Service -in @('all','backend','worker','beat')) {
        Invoke-Migrations
    }
    Write-Host "`n[7/7] Starting local applications..." -ForegroundColor Cyan
    Start-LocalApplications
}

function Get-OwnedTrackedProcess {
    param([string]$PidPath)
    $metadataPath = "$PidPath.json"
    if (-not (Test-Path -LiteralPath $metadataPath)) { return $null }
    try {
        $record = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
        if ($record.RepositoryRoot -ne $Root) { return $null }
        $raw = (Get-Content -LiteralPath $PidPath -Raw).Trim()
        if ($raw -notmatch '^\d+$' -or [int]$raw -ne [int]$record.ProcessId) { return $null }
        $process = Get-Process -Id ([int]$record.ProcessId) -ErrorAction Stop
        if ($process.StartTime.ToUniversalTime().Ticks.ToString() -ne $record.StartTimeUtcTicks) { return $null }
        if (-not $process.Path -or $process.Path -ne $record.ExecutablePath) { return $null }
        return $process
    } catch { return $null }
}

function Save-TrackedProcessIdentity {
    param(
        [string]$PidPath,
        [System.Diagnostics.Process]$Process,
        [string]$ExpectedExecutablePath='',
        [ValidateRange(0,10000)][int]$MetadataTimeoutMilliseconds=3000
    )
    # Start-Process may return before its cached Path is populated, especially
    # under Windows PowerShell. Read fresh OS metadata tied to the held handle.
    $null=$Process.Handle
    $watch=[Diagnostics.Stopwatch]::StartNew()
    $executablePath=''; $startTicks=''
    do {
        $candidate=$null
        try {
            $Process.Refresh()
            if ($Process.HasExited) { break }
            $originalTicks=$Process.StartTime.ToUniversalTime().Ticks.ToString()
            $candidate=Get-Process -Id $Process.Id -ErrorAction Stop
            $candidate.Refresh()
            if ($candidate.StartTime.ToUniversalTime().Ticks.ToString() -ne $originalTicks) { break }
            $observedPath=''
            try { $observedPath=$candidate.Path } catch { }
            if (-not $observedPath) { try { $observedPath=$candidate.MainModule.FileName } catch { } }
            if (-not $observedPath) {
                $metadata=Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $($Process.Id)" -Property ExecutablePath -OperationTimeoutSec 1 -ErrorAction Stop
                $observedPath=$metadata.ExecutablePath
            }
            $Process.Refresh()
            if ($observedPath -and -not $Process.HasExited) {
                $executablePath=[IO.Path]::GetFullPath($observedPath)
                $startTicks=$originalTicks
                break
            }
        } catch { }
        finally {
            if ($candidate -is [Diagnostics.Process] -and -not [object]::ReferenceEquals($candidate,$Process)) { $candidate.Dispose() }
        }
        if ($watch.ElapsedMilliseconds -ge $MetadataTimeoutMilliseconds) { break }
        Start-Sleep -Milliseconds 50
    } while ($true)
    if (-not $executablePath -or -not $startTicks) { throw 'Cannot verify the launched executable and creation time; no ownership record saved.' }
    if ($ExpectedExecutablePath -and -not $executablePath.Equals([IO.Path]::GetFullPath($ExpectedExecutablePath),[StringComparison]::OrdinalIgnoreCase)) {
        throw 'The launched executable differs from the expected executable; no ownership record saved.'
    }
    $record = @{
        RepositoryRoot = $Root
        ProcessId = $Process.Id
        ExecutablePath = $executablePath
        StartTimeUtcTicks = $startTicks
        OwnerInvocationId = $InvocationId
    }
    $record | ConvertTo-Json | Set-Content -LiteralPath "$PidPath.json" -Encoding UTF8
    Set-Content -LiteralPath $PidPath -Value $Process.Id
}

function Remove-TrackedProcessRecord {
    param([string]$PidPath)
    $base = [IO.Path]::GetFullPath($RunDir).TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    $target = [IO.Path]::GetFullPath($PidPath)
    if (-not $target.StartsWith($base, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Process record is outside this repository runtime directory.'
    }
    Remove-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath "$target.json" -Force -ErrorAction SilentlyContinue
}

function Get-PnpmVersionPin {
    $manifest = Get-Content -LiteralPath (Join-Path $Root 'package.json') -Raw | ConvertFrom-Json
    if ($manifest.packageManager -notmatch '^pnpm@(\d+\.\d+\.\d+)$') {
        throw 'package.json requires an exact stable pnpm packageManager pin.'
    }
    return $Matches[1]
}

function Get-SelectedPnpmPath {
    $version = Get-PnpmVersionPin
    $candidates = @(
        (Join-Path $Root ".local\tools\pnpm-$version\native\pnpm.exe"),
        (Join-Path $Root ".local\tools\pnpm-$version\node_modules\pnpm\pnpm.exe"),
        (Join-Path $Root ".local\tools\pnpm-$version\node_modules\.bin\pnpm.cmd")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    }
    $command = Get-Command pnpm -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    return 'pnpm'
}

function Test-SelectedPnpmVersion {
    $expected = Get-PnpmVersionPin
    $executable = Get-SelectedPnpmPath
    # Avoid project packageManager auto-switching disguising a global mismatch.
    Push-Location ([IO.Path]::GetTempPath())
    try {
        $observed = (& $executable --version | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or $observed -ne $expected) {
            throw "Select pnpm $expected from package.json before running this action; the selected executable has a different version."
        }
    } finally { Pop-Location }
    return $observed
}

function Get-OperationsWorkerNode {
    $hasher=[Security.Cryptography.SHA256]::Create()
    try { $hash=([BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($Root.ToLowerInvariant())))).Replace('-','').ToLowerInvariant() }
    finally { $hasher.Dispose() }
    return 'socionai-native-'+$hash.Substring(0,12)+'@localhost'
}

function Invoke-OperationsPythonProbe {
    param([ValidateSet('database','redis','storage','worker','scheduler')][string]$Kind,[int]$TimeoutSeconds=3,[string]$WorkerNode='',[int]$ExpectedProcessId=0)
    if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $probeExe = 'py'
            $probePrefix = @('-3')
        } elseif (Get-Command python -ErrorAction SilentlyContinue) {
            $probeExe = 'python'
            $probePrefix = @()
        } else {
            return $false
        }
    } else {
        $probeExe = $VenvPython
        $probePrefix = @()
    }
    $previousPythonPath=[Environment]::GetEnvironmentVariable('PYTHONPATH','Process')
    $code=@'
import asyncio
import os
import sys
import threading

# The probe owns this interpreter; bound even synchronous broker connection retries.
timer = threading.Timer(int(sys.argv[2]) + 5, lambda: os._exit(1))
timer.daemon = True
timer.start()

async def check():
    kind = sys.argv[1]
    if kind == 'database':
        from app.core.database import check_database_health, engine
        try:
            return (await check_database_health())[0]
        finally:
            await engine.dispose()
    if kind == 'redis':
        from urllib.parse import urlsplit
        from app.core.config import get_settings
        from app.core.redis import check_redis_health, close_redis_pool
        if not urlsplit(get_settings().REDIS_URL).password:
            return False
        try:
            return (await check_redis_health())[0]
        finally:
            await close_redis_pool()
    import xml.etree.ElementTree as element_tree
    import httpx
    from app.core.storage import build_s3_headers, settings
    async with httpx.AsyncClient(timeout=int(sys.argv[2]), trust_env=False) as client:
        response = await client.get(settings.S3_ENDPOINT_URL.rstrip('/') + '/', headers=build_s3_headers('GET', '/'))
    return response.status_code == 200 and element_tree.fromstring(response.text).tag.rsplit('}', 1)[-1] == 'ListAllMyBucketsResult'

try:
    if sys.argv[1] == 'scheduler':
        from app.core.scheduler import check_scheduler_health
        ready = check_scheduler_health(expected_pid=int(sys.argv[3]))[0]
    elif sys.argv[1] == 'worker':
        from app.core.celery_app import celery_app
        node = sys.argv[3]
        replies = celery_app.control.inspect(destination=[node], timeout=int(sys.argv[2])).ping() or {}
        ready = replies.get(node, {}).get('ok') == 'pong'
    else:
        ready = asyncio.run(asyncio.wait_for(check(), timeout=int(sys.argv[2])))
except Exception:
    ready = False
if ready:
    print('SOCIONAI_READY')
sys.exit(0 if ready else 1)
'@
    try {
        [Environment]::SetEnvironmentVariable('PYTHONPATH',$BackendDir,'Process')
        $identity=if ($Kind -eq 'scheduler') { [string]$ExpectedProcessId } else { $WorkerNode }
        $probeArgs = @($probePrefix) + @('-c',$code,$Kind,[string][Math]::Max(1,$TimeoutSeconds),$identity)
        $result=Invoke-External -Executable $probeExe -Arguments $probeArgs -Quiet -AllowFailure
        $readyLines=@($result.Output | Where-Object { ([string]$_).Trim() -eq 'SOCIONAI_READY' })
        return ($result.ExitCode -eq 0 -and $readyLines.Count -gt 0)
    } catch { return $false }
    finally { [Environment]::SetEnvironmentVariable('PYTHONPATH',$previousPythonPath,'Process') }
}

function Get-OperationsServiceCatalog {
    # These ports match the checked-in dev scripts. Unsupported overrides fail validation.
    $pnpmPath = Get-SelectedPnpmPath
    $workerNode=Get-OperationsWorkerNode
    @(
        @{ Id='backend'; Name='Backend API'; Port=8000; Url='http://localhost:8000'; Health='http://127.0.0.1:8000/api/v1/health/ready'; File=(Join-Path $VenvDir 'Scripts\uvicorn.exe'); Args=@('app.main:app','--host','127.0.0.1','--port','8000'); Directory=$BackendDir },
        @{ Id='web-customer'; Name='Customer Portal'; Port=3000; Url='http://localhost:3000'; Health='http://127.0.0.1:3000'; File=$pnpmPath; Args=@('--filter','customer-portal','dev'); Directory=$Root },
        @{ Id='partner-portal'; Name='Partner Portal'; Port=3001; Url='http://localhost:3001'; Health='http://127.0.0.1:3001'; File=$pnpmPath; Args=@('--filter','partner-portal','dev'); Directory=$Root },
        @{ Id='web-admin'; Name='Admin Portal'; Port=3002; Url='http://localhost:3002'; Health='http://127.0.0.1:3002'; File=$pnpmPath; Args=@('--filter','admin-portal','dev'); Directory=$Root },
        @{ Id='mail'; Name='DEV Email Inbox'; Port=8025; Url='http://localhost:8025'; Health='http://127.0.0.1:8025/livez'; AdditionalPorts=@(1025); File=$VenvPython; Args=@('-m','app.modules.notifications.dev_mail_server','--host','127.0.0.1','--smtp-port','1025','--web-port','8025'); Directory=$BackendDir },
        @{ Id='worker'; Name='Background Worker'; Port=0; Url=''; Health=''; Probe='worker'; WorkerNode=$workerNode; File=(Join-Path $VenvDir 'Scripts\celery.exe'); Args=@('-A','app.core.celery_app','worker','--pool=threads','--concurrency=2','--without-gossip','--without-mingle','--hostname',$workerNode,'-l','info','-Q','default,publishing,ai_gen,sync'); Directory=$BackendDir },
        @{ Id='beat'; Name='Scheduler'; Port=0; Url=''; Health=''; Probe='scheduler'; File=(Join-Path $VenvDir 'Scripts\celery.exe'); Args=@('-A','app.core.celery_app','beat','-l','info','--schedule',(Join-Path $RunDir 'celerybeat-schedule')); Directory=$BackendDir },
        @{ Id='db'; Name='PostgreSQL'; Port=5432; Url=''; Health=''; Probe='database'; File=''; Args=@(); Directory=$Root },
        @{ Id='redis'; Name='Redis'; Port=6379; Url=''; Health=''; Probe='redis'; File=''; Args=@(); Directory=$Root },
        @{ Id='minio'; Name='Object storage dashboard'; Port=9000; Url='http://localhost:9001'; Health='http://127.0.0.1:9000/minio/health/live'; Probe='storage'; File=''; Args=@(); Directory=$Root }
    )
}

function Get-SelectedOperationsServices {
    param([string]$SelectedService=$Service)
    Get-OperationsServiceCatalog | Where-Object { $SelectedService -eq 'all' -or $_.Id -eq $SelectedService }
}

function Get-OwnedChildProcessId {
    param([Parameter(Mandatory)][int]$ParentProcessId)
    $current = $ParentProcessId
    try {
        for ($depth = 0; $depth -lt 4; $depth++) {
            $children = @(Get-CimInstance -ClassName Win32_Process -Filter "ParentProcessId = $current" -Property ProcessId,Name -OperationTimeoutSec 2 -ErrorAction Stop)
            $pythonChild = $children | Where-Object { $_.Name -match '^python' } | Select-Object -First 1
            if (-not $pythonChild -or -not $pythonChild.ProcessId -or [int]$pythonChild.ProcessId -eq $current) { break }
            $current = [int]$pythonChild.ProcessId
        }
    } catch { }
    return $current
}

function Test-OperationsServiceReady {
    param([Parameter(Mandatory)][hashtable]$Entry, [int]$TimeoutSeconds=3)
    if ($Entry.ContainsKey('AdditionalPorts')) {
        $portDeadline=[DateTime]::UtcNow.AddSeconds([Math]::Max(1,$TimeoutSeconds))
        do {
            $auxiliaryReady=$true
            foreach ($port in $Entry.AdditionalPorts) { if (-not (Test-PortInUse $port).Occupied) { $auxiliaryReady=$false } }
            if ($auxiliaryReady) { break }
            if ([DateTime]::UtcNow -ge $portDeadline) { return $false }
            Start-Sleep -Milliseconds 200
        } while ($true)
        $TimeoutSeconds=[Math]::Max(1,[Math]::Ceiling(($portDeadline-[DateTime]::UtcNow).TotalSeconds))
    }
    if ($Entry.ContainsKey('Probe')) {
        $tracked=$null
        if ($Entry.Probe -in @('worker','scheduler')) {
            $pidFile=if ($Entry.Probe -eq 'worker') { 'worker.pid' } else { 'beat.pid' }
            $tracked=Get-OwnedTrackedProcess -PidPath (Join-Path $RunDir $pidFile)
            if (-not $tracked) { return $false }
        }
        $deadline=[DateTime]::UtcNow.AddSeconds([Math]::Max(1,$TimeoutSeconds))
        do {
            $remaining=[Math]::Max(1,[Math]::Min(10,[Math]::Ceiling(($deadline-[DateTime]::UtcNow).TotalSeconds)))
            if ($Entry.Probe -eq 'worker') { $ready=Invoke-OperationsPythonProbe -Kind worker -TimeoutSeconds $remaining -WorkerNode $Entry.WorkerNode }
            elseif ($Entry.Probe -eq 'scheduler') {
                $schedulerPid = Get-OwnedChildProcessId -ParentProcessId $tracked.Id
                $ready=Invoke-OperationsPythonProbe -Kind scheduler -TimeoutSeconds $remaining -ExpectedProcessId $schedulerPid
            }
            else { $ready=Invoke-OperationsPythonProbe -Kind $Entry.Probe -TimeoutSeconds $remaining }
            if ($ready) { return $true }
            if ([DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 200 }
        } while ([DateTime]::UtcNow -lt $deadline)
        return $false
    }
    if ($Entry.Health) { return (Wait-HttpHealthy -Url $Entry.Health -TimeoutSeconds $TimeoutSeconds) }
    # A process or listening port alone does not establish protocol readiness.
    return $false
}

function Open-ConfiguredApplications {
    param([string]$SelectedService='all')
    $opened = 0
    foreach ($entry in (Get-OperationsServiceCatalog)) {
        if (-not $entry.Url -or ($SelectedService -ne 'all' -and $entry.Id -ne $SelectedService)) { continue }
        if (-not (Test-OperationsServiceReady -Entry $entry -TimeoutSeconds 3)) {
            Write-Host "[UNAVAILABLE] $($entry.Name): $($entry.Url) is not ready."
            continue
        }
        $url = if ($SelectedService -eq 'backend') { "$($entry.Url)/docs" } else { $entry.Url }
        Write-Host "[OPEN] $url"
        Start-Process -FilePath $url -WindowStyle Hidden | Out-Null
        $opened++
    }
    if ($opened -eq 0) { throw 'No selected application passed its readiness check.' }
}

function Get-EnterpriseMenuItems {
    @(
        @('start','Start services'), @('stop','Stop owned services'),
        @('restart','Restart owned services'), @('status','Service status'),
        @('health','Service health'), @('openbrowser','Open ready applications'),
        @('logs','Application logs'), @('test','Run quality and test checks'),
        @('backend-test','Run backend unit/integration tests'),
        @('frontend-test','Run frontend lint, type-check & tests'),
        @('integration-test','Run platform ops & isolation tests'),
        @('e2e','Run DEV end-to-end tests'), @('report','Latest audit report'),
        @('release-report','Deployment & release readiness report'),
        @('migrate','Database migrations'), @('seed','Seed DEV data'),
        @('backup','Create local PostgreSQL backup'),
        @('env-validate','Validate environment & infrastructure'),
        @('validate','Validate configuration'), @('build','Build applications'),
        @('ui-test','Verify portal themes in a browser'),
        @('audit','Generate repository audit'), @('documentation','Open project documentation')
    )
}

function Resolve-EnterpriseMenuParameters {
    param(
        [Parameter(Mandatory)][string]$SelectedAction,
        [hashtable]$BaseParameters = @{}
    )
    $next = $BaseParameters.Clone()
    $next['Action'] = $SelectedAction

    if ($SelectedAction -in @('start','restart') -and -not $next.ContainsKey('DockerInfra') -and -not $next.ContainsKey('DockerAll')) {
        $allNativeInfraListening = (Test-PortInUse 5432).Occupied -and (Test-PortInUse 6379).Occupied -and (Test-PortInUse 9000).Occupied
        if (-not $allNativeInfraListening) {
            Write-Host ''
            Write-Host '  Select startup mode:' -ForegroundColor Cyan
            Write-Host '    1. Native apps + Docker backing infra (-DockerInfra) [Recommended]'
            Write-Host '    2. Full Docker Compose stack (-DockerAll)'
            Write-Host '    3. Native apps + existing native infra'
            Write-Host '    0. Cancel'
            $modeAnswer = (Read-Host 'Choose startup mode [1-3, 0 to cancel]').Trim()
            switch ($modeAnswer) {
                '1' { $next['DockerInfra'] = $true }
                '2' { $next['DockerAll'] = $true }
                '3' { }
                '0' { return $null }
                default {
                    Write-Host 'Invalid startup mode choice; cancelled.' -ForegroundColor Yellow
                    return $null
                }
            }
        }
    } elseif ($SelectedAction -eq 'stop' -and -not $next.ContainsKey('StopDocker') -and -not $next.ContainsKey('DockerAll')) {
        if (Test-DockerAvailable) {
            $runningContainers = Invoke-External -Executable 'docker' -Arguments ((Get-ComposeBaseArgs) + @('ps', '-q')) -Quiet -AllowFailure
            if ($runningContainers.ExitCode -eq 0 -and ($runningContainers.Output | Out-String).Trim()) {
                $stopAnswer = (Read-Host 'Also stop running Docker Compose containers for this project? [y/N]').Trim()
                if ($stopAnswer -match '^(?i:y|yes)$') {
                    $next['StopDocker'] = $true
                }
            }
        }
    } elseif ($SelectedAction -in @('migrate','seed') -and -not $next.ContainsKey('DockerInfra') -and -not (Test-PortInUse 5432).Occupied) {
        $infraAnswer = (Read-Host 'PostgreSQL is not listening on 5432. Start Docker backing infra (-DockerInfra) first? [Y/n]').Trim()
        if ($infraAnswer -eq '' -or $infraAnswer -match '^(?i:y|yes)$') {
            $next['DockerInfra'] = $true
        }
    }

    return $next
}

function Show-EnterpriseMenu {
    if ($NonInteractive -or $env:CI -or [Console]::IsInputRedirected) {
        throw 'Interactive input is unavailable. Specify an explicit -Action for CI.'
    }
    $items = Get-EnterpriseMenuItems
    while ($true) {
        Show-Banner 'Development and Operations Console'
        for ($index=0; $index -lt $items.Count; $index++) {
            Write-Host ("{0,2}. {1}" -f ($index+1), $items[$index][1])
        }
        Write-Host 'Unavailable: remote deploy/restore, native mobile binary build, and unconfigured management dashboards.'
        Write-Host ' 0. Exit'
        $answer = Read-Host 'Choose an operation'
        $choice = 0
        if (-not [int]::TryParse($answer, [ref]$choice) -or $choice -lt 0 -or $choice -gt $items.Count) {
            Write-Host 'Choose a listed number.'
            continue
        }
        if ($choice -eq 0) { return }
        $selectedAction = $items[$choice-1][0]
        $next = Resolve-EnterpriseMenuParameters -SelectedAction $selectedAction -BaseParameters $InvocationParameters
        if ($null -eq $next) { continue }
        try { & (Join-Path $Root 'enterprise.ps1') @next }
        catch { Write-Host "Operation failed: $($_.Exception.Message)" }
    }
}
