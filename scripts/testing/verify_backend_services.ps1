<#
.SYNOPSIS
    Verify backend E2E against new, disposable, invocation-owned Docker services.
.DESCRIPTION
    Requires existing local images and Python dependencies. Never pulls, installs,
    reuses application containers, or attaches existing data volumes. Every
    cleanup verifies its invocation label before removing a resource.
#>
[CmdletBinding()]
param(
    [string]$BackendImage='socionai/backend:audit-local',
    [string]$DatabaseImage='pgvector/pgvector:pg16',
    [string]$RedisImage='redis:7.2-alpine',
    [string]$StorageImage='docker.io/pgsty/silo:latest',
    [string]$PythonExecutable='',
    [string]$ReportDirectory='',
    [ValidateRange(15,600)][int]$ReadinessTimeoutSeconds=120,
    [ValidateRange(60,7200)][int]$TestTimeoutSeconds=1800,
    [switch]$VerifyPortals
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$repoRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$runId=[Guid]::NewGuid().ToString('N')
$resourcePrefix='socionai-e2e-' + $runId
$ownerLabel='com.socionai.audit-owner'
$networkName="$resourcePrefix-network"
$gatewayNetworkName="$resourcePrefix-gateway-network"
$gatewayName="$resourcePrefix-gateway"
$secretDirectory=Join-Path $repoRoot ".local\run\$resourcePrefix"
if (-not $PythonExecutable) { $PythonExecutable=Join-Path $repoRoot '.local\venv-latest\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $PythonExecutable -PathType Leaf)) { throw 'The selected local Python environment is missing; no dependencies were installed.' }
$PythonExecutable=(Resolve-Path -LiteralPath $PythonExecutable).Path
if (-not $ReportDirectory) { $ReportDirectory=Join-Path $repoRoot ("reports\test-reports\backend-services-" + $runId) }
$ReportDirectory=[IO.Path]::GetFullPath($ReportDirectory)
if (Test-Path -LiteralPath $ReportDirectory) { throw 'ReportDirectory must be a new directory so evidence cannot mix with an earlier run.' }
New-Item -ItemType Directory -Path $ReportDirectory,$secretDirectory -Force | Out-Null
$containers=New-Object 'System.Collections.Generic.List[string]'
$secretValues=New-Object 'System.Collections.Generic.List[string]'
$networkAttempted=$false
$gatewayNetworkAttempted=$false
$testsStarted=$false
$portalAdminPort=0; $portalCustomerPort=0; $portalManifestPath=$null
$portalVerificationStarted=$false
$status='BLOCKED'
$testExitCode=$null
$configurationFingerprint=$null
$sampleHostFixture=[ordered]@{}
$sampleHostOptions=@()
$migrationVersion=$null
$verifiedBackendSourceDigest=$null
$failure=''
$cleanupFailures=New-Object 'System.Collections.Generic.List[string]'
$startedAt=[DateTimeOffset]::UtcNow.ToString('o')
$watch=[Diagnostics.Stopwatch]::StartNew()
$utf8=New-Object Text.UTF8Encoding($false)

function Protect-Output([string]$Value) {
    foreach ($secret in $secretValues) { if ($secret) { $Value=$Value.Replace($secret,'[REDACTED]') } }
    $Value=[regex]::Replace($Value,'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{16,}\b','[REDACTED JWT]')
    $Value=[regex]::Replace($Value,'(?i)([?&](?:code|state|access_token|refresh_token|client_secret)=)[^&\s]*','$1[REDACTED]')
    $Value=[regex]::Replace($Value,'(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+','$1[REDACTED]')
    $Value=[regex]::Replace($Value,'(://)[^\s/@]+:[^\s/@]+@','$1[REDACTED]@')
    return [regex]::Replace($Value,'(?i)((?:password|api[_-]?key|access[_-]?token|refresh[_-]?token|secret)["'']?\s*[:=]\s*)["'']?[^\s,;"'']+','$1[REDACTED]')
}

function Stop-PortalVerificationProcesses {
    # The child may have been killed before its finally block ran. Reuse the
    # normal root/executable/creation-time checks for this parent's exact records.
    $Root=$repoRoot
    $RunDir=Join-Path $Root ".local\run\ui-$runId"
    if (-not (Test-Path -LiteralPath $RunDir)) { return }
    $tokens=$null; $parseErrors=$null
    $operationsAst=[Management.Automation.Language.Parser]::ParseFile((Join-Path $Root 'enterprise.ps1'),[ref]$tokens,[ref]$parseErrors)
    if ($parseErrors.Count) { throw 'Operational script cannot be loaded for owned portal cleanup.' }
    $wanted=@('Invoke-External','Stop-ProcessTree','Stop-AllLocalServices')
    foreach ($definition in $operationsAst.FindAll({param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst]},$false)) {
        if ($definition.Name -in $wanted) { Invoke-Expression $definition.Extent.Text }
    }
    . (Join-Path $Root 'scripts\operations\Enterprise.Operations.ps1')
    foreach ($portalService in @('web-admin','web-customer','portal-browser')) {
        $Service=$portalService
        Stop-AllLocalServices -OnlyInvocationId $runId -SkipDockerStop
        if (Test-Path -LiteralPath (Join-Path $RunDir "$portalService.pid")) {
            throw 'Portal ownership or shutdown could not be verified; the process and its record were preserved.'
        }
    }
}

function ConvertTo-ProcessArgument([string]$Value) {
    $escaped=[regex]::Replace($Value,'(\\*)"','$1$1\"')
    $escaped=[regex]::Replace($escaped,'(\\+)$','$1$1')
    return '"' + $escaped + '"'
}

function Invoke-LoggedCommand {
    param([string]$Executable,[string[]]$Arguments,[string]$Label,[hashtable]$Environment=@{},[int]$TimeoutSeconds=120,[switch]$AllowFailure)
    Write-Host "[RUN] $Label"
    $command=Get-Command $Executable -ErrorAction Stop
    $info=New-Object Diagnostics.ProcessStartInfo
    $info.FileName=$command.Source
    $info.Arguments=($Arguments | ForEach-Object { ConvertTo-ProcessArgument $_ }) -join ' '
    $info.WorkingDirectory=$repoRoot
    $info.UseShellExecute=$false
    $info.CreateNoWindow=$true
    $info.RedirectStandardOutput=$true
    $info.RedirectStandardError=$true
    $info.StandardOutputEncoding=$utf8
    $info.StandardErrorEncoding=$utf8
    foreach ($key in $Environment.Keys) {
        if ($null -eq $Environment[$key]) { $info.EnvironmentVariables.Remove($key) }
        else { $info.EnvironmentVariables[$key]=[string]$Environment[$key] }
    }
    $info.EnvironmentVariables.Remove('FORCE_COLOR')
    $info.EnvironmentVariables.Remove('NO_COLOR')
    $info.EnvironmentVariables['PYTHONUTF8']='1'
    $process=New-Object Diagnostics.Process
    $process.StartInfo=$info
    [void]$process.Start()
    $stdout=$process.StandardOutput.ReadToEndAsync()
    $stderr=$process.StandardError.ReadToEndAsync()
    if (-not $process.WaitForExit($TimeoutSeconds*1000)) {
        # Only the directly launched command belongs to this process handle.
        try { $process.Kill(); $process.WaitForExit(5000) | Out-Null } catch { }
        try { $stdout.Wait(3000) | Out-Null } catch { }
        try { $stderr.Wait(3000) | Out-Null } catch { }
        $partialOutput=''
        if ($stdout.Status -eq 'RanToCompletion') { $partialOutput+=$stdout.Result }
        if ($stderr.Status -eq 'RanToCompletion') { $partialOutput+=$stderr.Result }
        if (-not $partialOutput) { $partialOutput='No command output was captured before the timeout.' }
        [IO.File]::AppendAllText((Join-Path $ReportDirectory 'execution.log'),("`n[$Label TIMEOUT]`n" + (Protect-Output $partialOutput)), $utf8)
        $process.Dispose()
        if ($AllowFailure) { return [pscustomobject]@{ ExitCode=124; Output=$partialOutput } }
        throw "$Label timed out; its invocation-owned resources will be cleaned up."
    }
    $output=$stdout.Result + $stderr.Result
    [IO.File]::AppendAllText((Join-Path $ReportDirectory 'execution.log'),("`n[$Label]`n" + (Protect-Output $output)), $utf8)
    $result=[pscustomobject]@{ ExitCode=$process.ExitCode; Output=$output }
    $process.Dispose()
    if (-not $AllowFailure -and $result.ExitCode -ne 0) { throw "$Label failed with exit code $($result.ExitCode). See the sanitized execution log." }
    return $result
}

function New-PrivateSecret {
    $bytes=New-Object byte[] 32
    $random=[Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    $value=[Convert]::ToBase64String($bytes)
    $secretValues.Add($value)
    return $value
}

function Write-EnvironmentFile([string]$Name,[hashtable]$Values) {
    $path=Join-Path $secretDirectory "$Name.env"
    $lines=@($Values.Keys | Sort-Object | ForEach-Object { "$_=$($Values[$_])" })
    [IO.File]::WriteAllLines($path,$lines,$utf8)
    return $path
}

function Start-OwnedContainer {
    param([string]$Name,[string]$Image,[string[]]$Options=@(),[string[]]$Command=@(),[string]$Network=$networkName)
    if ($Network -notin @($networkName,$gatewayNetworkName)) { throw 'Container network is outside this invocation.' }
    $containers.Add($Name)
    $arguments=@('run','--detach','--name',$Name,'--label',"$ownerLabel=$runId",'--network',$Network) + $Options + @($Image) + $Command
    Invoke-LoggedCommand docker $arguments "start-$Name" | Out-Null
}

function Get-PublishedPort([string]$Name,[int]$ContainerPort) {
    $result=Invoke-LoggedCommand docker @('port',$Name,"$ContainerPort/tcp") "port-$Name-$ContainerPort"
    if ($result.Output.Trim() -notmatch '^127\.0\.0\.1:(\d+)$') { throw 'Expected a single random loopback-only published port.' }
    return [int]$Matches[1]
}

function Get-FreePortalPort {
    $listener=New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback,0)
    $listener.Start()
    try { return $listener.LocalEndpoint.Port } finally { $listener.Stop() }
}

function Wait-Protocol([string]$Name,[string[]]$Command,[string]$ExpectedOutput='') {
    $deadline=[DateTimeOffset]::UtcNow.AddSeconds($ReadinessTimeoutSeconds)
    while ([DateTimeOffset]::UtcNow -lt $deadline) {
        $result=Invoke-LoggedCommand docker (@('exec',$Name)+$Command) "probe-$Name" -AllowFailure -TimeoutSeconds 30
        if ($result.ExitCode -eq 0 -and (-not $ExpectedOutput -or $result.Output -match [regex]::Escape($ExpectedOutput))) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "Protocol readiness timed out for $Name."
}

function Wait-Http([string]$Url,[string]$Label) {
    $probe='import sys,urllib.request; o=urllib.request.build_opener(urllib.request.ProxyHandler({})); r=o.open(sys.argv[1],timeout=3); assert r.status == 200'
    $deadline=[DateTimeOffset]::UtcNow.AddSeconds($ReadinessTimeoutSeconds)
    while ([DateTimeOffset]::UtcNow -lt $deadline) {
        $result=Invoke-LoggedCommand $PythonExecutable @('-c',$probe,$Url) $Label -AllowFailure -TimeoutSeconds 5
        if ($result.ExitCode -eq 0) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "HTTP readiness timed out for $Label."
}

function Get-SourceContext([string]$Name) {
    $result=Invoke-LoggedCommand $PythonExecutable @((Join-Path $PSScriptRoot 'platform_audit.py'),'--context','--environment','DEV') "source-$Name"
    $context=$result.Output | ConvertFrom-Json
    [IO.File]::WriteAllText((Join-Path $ReportDirectory "$Name.json"),($context | ConvertTo-Json -Depth 12),$utf8)
    return $context
}

function Get-SandboxSampleHosts {
    # Exact defaults submitted by the existing Pinterest, Google Ads and campaign
    # browser journeys. These entries resolve names only; they grant no egress.
    return [ordered]@{
        'example.com'='93.184.216.34'
        'images.unsplash.com'='93.184.216.34'
        'socionaigrowth.example.com'='93.184.216.34'
        'socionai.example.com'='93.184.216.34'
    }
}

$before=$null
$imageIds=@{}
try {
    $before=Get-SourceContext 'before'
    $sampleHostFixture=Get-SandboxSampleHosts
        $validateSampleHostsCode=@'
import ipaddress
import json
import sys

hosts = json.loads(sys.argv[1])
assert set(hosts) == {
    'example.com', 'images.unsplash.com',
    'socionaigrowth.example.com', 'socionai.example.com',
}, 'Only the documented browser sample hosts may receive fixture entries.'
for value in hosts.values():
    address = ipaddress.ip_address(value)
    assert isinstance(address, ipaddress.IPv4Address) and str(address) == value
    assert address.is_global and not any((
        address.is_private, address.is_loopback, address.is_link_local,
        address.is_multicast, address.is_reserved, address.is_unspecified,
    )), 'A sample host fixture must use a globally public IPv4 address.'
'@
        Invoke-LoggedCommand $PythonExecutable @('-c',$validateSampleHostsCode,(ConvertTo-Json -InputObject $sampleHostFixture -Compress)) 'verify-sample-host-fixture' | Out-Null
        foreach ($entry in $sampleHostFixture.GetEnumerator()) { $sampleHostOptions+=@('--add-host',"$($entry.Key):$($entry.Value)") }
    if ($VerifyPortals) {
        if (Test-Path -LiteralPath (Join-Path $repoRoot ".local\run\ui-$runId")) { throw 'Portal invocation records already exist; no process will be adopted.' }
        Invoke-LoggedCommand $PythonExecutable @((Join-Path $PSScriptRoot 'build_provenance.py'),'--verify','--fingerprint',$before.workspace_fingerprint) 'verify-portal-build-evidence' | Out-Null
        $portalAdminPort=Get-FreePortalPort
        do { $portalCustomerPort=Get-FreePortalPort } while ($portalCustomerPort -eq $portalAdminPort)
    }
    foreach ($image in @($BackendImage,$DatabaseImage,$RedisImage,$StorageImage) | Select-Object -Unique) {
        $result=Invoke-LoggedCommand docker @('image','inspect','--format','{{.Id}}',$image) 'verify-local-image'
        $imageIds[$image]=$result.Output.Trim()
        if ($imageIds[$image] -notmatch '^sha256:[0-9a-f]{64}$') { throw 'An existing local image identity could not be verified.' }
    }
    # Verify image code against the host before provisioning any service or network.
    # All application execution then uses this immutable image, without a repo bind.
    $sourceDigestCode=@'
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
paths = [root / 'alembic.ini', root / 'pyproject.toml']
for directory in ('app', 'alembic'):
    paths.extend(path for path in (root / directory).glob('**/*.py') if '__pycache__' not in path.parts)
digest = hashlib.sha256()
for path in sorted(paths, key=lambda item: item.relative_to(root).as_posix()):
    relative = path.relative_to(root).as_posix()
    digest.update(relative.encode('utf-8'))
    digest.update(b'\0')
    digest.update(hashlib.sha256(path.read_bytes()).digest())
print(digest.hexdigest())
'@
    $hostDigest=Invoke-LoggedCommand $PythonExecutable @('-c',$sourceDigestCode,(Join-Path $repoRoot 'apps\backend')) 'verify-host-backend-source'
    $probeName="$resourcePrefix-image-probe"
    $containers.Add($probeName)
    $imageDigest=Invoke-LoggedCommand docker @('run','--rm','--no-healthcheck','--name',$probeName,'--label',"$ownerLabel=$runId",'--network','none',$imageIds[$BackendImage],'python','-c',$sourceDigestCode,'/app/apps/backend') 'verify-image-backend-source'
    $verifiedBackendSourceDigest=$hostDigest.Output.Trim()
    if ($verifiedBackendSourceDigest -notmatch '^[0-9a-f]{64}$' -or $imageDigest.Output.Trim() -ne $verifiedBackendSourceDigest) {
        throw 'Backend image source does not match this workspace. Rebuild the local backend image before isolated verification.'
    }
    $networkAttempted=$true
    Invoke-LoggedCommand docker @('network','create','--internal','--label',"$ownerLabel=$runId",$networkName) 'create-isolated-network' | Out-Null
    $gatewayNetworkAttempted=$true
    Invoke-LoggedCommand docker @('network','create','--driver','bridge','--label',"$ownerLabel=$runId",$gatewayNetworkName) 'create-gateway-network' | Out-Null
    $dbName="$resourcePrefix-db"; $redisName="$resourcePrefix-redis"; $storageName="$resourcePrefix-storage"; $mailName="$resourcePrefix-mail"
    $workerName="$resourcePrefix-worker"; $apiName="$resourcePrefix-api"
    $dbPassword=(New-PrivateSecret).Replace('+','a').Replace('/','b').TrimEnd('=')
    $secretValues.Add($dbPassword)
    $redisPassword=(New-PrivateSecret).Replace('+','a').Replace('/','b').TrimEnd('=')
    $secretValues.Add($redisPassword)
    $applicationPassword=(New-PrivateSecret).Replace('+','a').Replace('/','b').TrimEnd('=')
    $secretValues.Add($applicationPassword)
    $storagePassword=New-PrivateSecret
    $database='audit_' + $runId.Substring(0,12)
    $bucket='audit-' + $runId.Substring(0,12)
    $dbFile=Write-EnvironmentFile 'database' @{ POSTGRES_USER='audit'; POSTGRES_PASSWORD=$dbPassword; POSTGRES_DB=$database }
    $redisFile=Write-EnvironmentFile 'redis' @{ REDISCLI_AUTH=$redisPassword }
    $storageFile=Write-EnvironmentFile 'storage' @{ MINIO_ROOT_USER='audit'; MINIO_ROOT_PASSWORD=$storagePassword }
    Start-OwnedContainer $dbName $imageIds[$DatabaseImage] @('--env-file',$dbFile,'--tmpfs','/var/lib/postgresql/data:rw,size=512m')
    Start-OwnedContainer $redisName $imageIds[$RedisImage] @('--env-file',$redisFile) @('sh','-c','exec redis-server --save "" --appendonly no --requirepass "$REDISCLI_AUTH"')
    Start-OwnedContainer $storageName $imageIds[$StorageImage] @('--env-file',$storageFile,'--tmpfs','/data:rw,size=256m,mode=1777') @('server','/data','--console-address',':9001')
    Wait-Protocol $dbName @('pg_isready','-U','audit','-d',$database) 'accepting connections'
    Wait-Protocol $redisName @('redis-cli','--no-auth-warning','ping') 'PONG'
    # Only this fixed-destination TCP gateway has a normal bridge interface.
    # Pass only the fixed gateway code and resource names to avoid host bind-mount
    # failures on Docker Desktop. No credentials are included in this command.
    $targets=@{ '5432'=@($dbName,5432); '6379'=@($redisName,6379); '9000'=@($storageName,9000); '1025'=@($mailName,1025); '8025'=@($mailName,8025); '8000'=@($apiName,8000) }
    $gatewayCode=@'
import json
import select
import signal
import socket
import threading
import time

TARGETS = {int(port): tuple(target) for port, target in json.loads(r'''__TARGETS_JSON__''').items()}
STOPPING = threading.Event()

def transfer(client, target):
    try:
        upstream = socket.create_connection(target, timeout=5)
        with client, upstream:
            client.settimeout(30)
            upstream.settimeout(30)
            peers = {client: upstream, upstream: client}
            readers = set(peers)
            last_activity = time.monotonic()
            while readers and not STOPPING.is_set():
                if time.monotonic() - last_activity > 120:
                    break
                ready, _, _ = select.select(list(readers), [], [], 5)
                for source in ready:
                    data = source.recv(65536)
                    if data:
                        peers[source].sendall(data)
                        last_activity = time.monotonic()
                    else:
                        readers.remove(source)
                        try:
                            peers[source].shutdown(socket.SHUT_WR)
                        except OSError:
                            pass
    except OSError:
        client.close()

def serve(listener, target):
    while not STOPPING.is_set():
        try:
            client, _ = listener.accept()
        except socket.timeout:
            continue
        except OSError:
            return
        threading.Thread(target=transfer, args=(client, target), daemon=True).start()

listeners = []
try:
    for port, target in TARGETS.items():
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listeners.append(listener)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(('0.0.0.0', port))
        listener.listen(64)
        listener.settimeout(1)
        threading.Thread(target=serve, args=(listener, target), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: STOPPING.set())
    signal.signal(signal.SIGINT, lambda *_: STOPPING.set())
    print('Fixed-destination test gateway ready', flush=True)
    STOPPING.wait()
finally:
    STOPPING.set()
    for listener in listeners:
        listener.close()
'@
    $gatewayCode=$gatewayCode.Replace('__TARGETS_JSON__',($targets | ConvertTo-Json -Depth 4 -Compress))
    $gatewayEncoded=[Convert]::ToBase64String($utf8.GetBytes($gatewayCode))
    $gatewayCommand="exec(__import__('base64').b64decode('$gatewayEncoded'))"
    $gatewayOptions=@('--no-healthcheck','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--sysctl','net.ipv4.ip_forward=0')
    foreach ($port in @(5432,6379,9000,1025,8025,8000)) { $gatewayOptions+=@('--publish',"127.0.0.1::${port}") }
    Start-OwnedContainer $gatewayName $imageIds[$BackendImage] $gatewayOptions @('python','-B','-u','-c',$gatewayCommand) -Network $gatewayNetworkName
    Invoke-LoggedCommand docker @('network','connect',$networkName,$gatewayName) 'attach-gateway-to-isolated-network' | Out-Null
    $dbPort=Get-PublishedPort $gatewayName 5432
    $redisPort=Get-PublishedPort $gatewayName 6379
    $storagePort=Get-PublishedPort $gatewayName 9000
    $mailPort=Get-PublishedPort $gatewayName 8025
    $smtpPort=Get-PublishedPort $gatewayName 1025
    $apiPort=Get-PublishedPort $gatewayName 8000
    $bootstrapToken=New-PrivateSecret
    $secretValues.Add($bootstrapToken)
    $runtime=@{
        ENVIRONMENT='development'; DEBUG='false'; ENABLE_SANDBOX_MODE='true'; RELEASE_CHANNEL='dev'
        RATE_LIMIT_ENABLED='false'; BOOTSTRAP_ADMIN_TOKEN=$bootstrapToken
        POSTGRES_USER='audit_app'; POSTGRES_PASSWORD=$applicationPassword; POSTGRES_DB=$database; POSTGRES_HOST=$dbName
        DATABASE_URL="postgresql+asyncpg://audit_app:${applicationPassword}@${dbName}:5432/$database"
        DATABASE_URL_SYNC="postgresql://audit_app:${applicationPassword}@${dbName}:5432/$database"
        MIGRATION_DATABASE_URL="postgresql+asyncpg://audit:${dbPassword}@${dbName}:5432/$database"
        REDIS_HOST=$redisName; REDIS_PASSWORD=$redisPassword; REDIS_URL="redis://:${redisPassword}@${redisName}:6379/0"
        CELERY_BROKER_URL="redis://:${redisPassword}@${redisName}:6379/1"; CELERY_RESULT_BACKEND="redis://:${redisPassword}@${redisName}:6379/2"
        JWT_SECRET_KEY=(New-PrivateSecret); AES_SECRET_KEY=(New-PrivateSecret)
        S3_ENDPOINT_URL="http://${storageName}:9000"; S3_PUBLIC_ENDPOINT_URL="http://127.0.0.1:$storagePort"
        S3_ACCESS_KEY='audit'; S3_SECRET_KEY=$storagePassword; S3_BUCKET_NAME=$bucket; S3_REGION='us-east-1'
        EMAIL_PROVIDER='local_capture'; SMTP_HOST=$mailName; SMTP_PORT='1025'; EMAIL_USE_TLS='false'; MAILPIT_WEB_URL="http://${mailName}:8025"
        PYTHONPATH='/app/apps/backend'; PYTHONDONTWRITEBYTECODE='1'; APP_COMMIT_SHA=$before.git_commit; APP_RELEASE_ID=$runId
        GEMINI_API_KEY=''; OPENAI_API_KEY=''; ANTHROPIC_API_KEY=''; STABILITY_API_KEY=''; REPLICATE_API_TOKEN=''; STRIPE_SECRET_KEY=''; STRIPE_WEBHOOK_SECRET=''
    }
    if ($VerifyPortals) {
        $runtime['CORS_ORIGINS']=ConvertTo-Json -InputObject @("http://localhost:$portalAdminPort","http://localhost:$portalCustomerPort","http://127.0.0.1:$portalAdminPort","http://127.0.0.1:$portalCustomerPort") -Compress
        $runtime['NEXT_PUBLIC_ADMIN_URL']="http://localhost:$portalAdminPort"
        $runtime['NEXT_PUBLIC_CUSTOMER_URL']="http://localhost:$portalCustomerPort"
        $runtime['OAUTH_ALLOWED_REDIRECT_URIS']=ConvertTo-Json -InputObject @(
            'http://localhost:3000/integrations/callback',
            'http://localhost:3001/integrations/callback',
            'http://localhost:8000/api/v1/integrations/oauth/callback',
            'http://127.0.0.1:3000/integrations/callback',
            'http://127.0.0.1:3001/integrations/callback',
            'http://127.0.0.1:8000/api/v1/integrations/oauth/callback',
            "http://localhost:$portalCustomerPort/integrations/callback"
        ) -Compress
    }
    if ($runtime.ENVIRONMENT -ne 'development' -or $runtime.RELEASE_CHANNEL -ne 'dev' -or
        $runtime.ENABLE_SANDBOX_MODE -ne 'true' -or $runtime.RATE_LIMIT_ENABLED -ne 'false') {
        throw 'The isolated backend verifier requires DEV sandbox configuration and test-only throttling settings.'
    }
    foreach ($key in @('GEMINI_API_KEY','OPENAI_API_KEY','ANTHROPIC_API_KEY','STABILITY_API_KEY','REPLICATE_API_TOKEN','STRIPE_SECRET_KEY','STRIPE_WEBHOOK_SECRET')) {
        if ($runtime[$key]) { throw "Live provider credentials are not permitted in the isolated verifier: $key" }
    }
    $runtimeFile=Write-EnvironmentFile 'application' $runtime
    $workspaceOptions=@('--env-file',$runtimeFile,'--workdir','/app/apps/backend')
    foreach ($stage in @(@('migrate',@('alembic','-c','alembic.ini','upgrade','head')),@('seed',@('python','/app/scripts/seed_default_accounts.py')))) {
        $name="$resourcePrefix-$($stage[0])"
        $containers.Add($name)
        $stageOptions=$workspaceOptions
        if ($stage[0] -eq 'seed') {
            $seedFile=Join-Path $repoRoot 'scripts\seed_default_accounts.py'
            $stageOptions+=@('--mount',"type=bind,source=$seedFile,target=/app/scripts/seed_default_accounts.py,readonly")
        }
        Invoke-LoggedCommand docker (@('run','--rm','--name',$name,'--label',"$ownerLabel=$runId",'--network',$networkName)+$stageOptions+@($imageIds[$BackendImage])+$stage[1]) $stage[0] -TimeoutSeconds 300 | Out-Null
    }
    # Migration privileges never reach the application or test clients.
    $roleInitializer=Join-Path $repoRoot 'infrastructure/docker/postgres/init-app-role.sh'
    Invoke-LoggedCommand docker @('cp',$roleInitializer,"${dbName}:/tmp/application-role.sh") 'stage-application-role-initializer' | Out-Null
    Invoke-LoggedCommand docker @('exec','--env','APP_POSTGRES_USER=audit_app','--env',"APP_POSTGRES_PASSWORD=$applicationPassword",$dbName,'sh','/tmp/application-role.sh') 'create-restricted-application-role' | Out-Null
    $role=Invoke-LoggedCommand docker @('exec',$dbName,'psql','-U','audit','-d',$database,'-At','-c',"SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname='audit_app'") 'verify-application-role'
    if ($role.Output.Trim() -ne 'f|f') { throw 'The application database role must not bypass row-level security.' }
    $runtime.POSTGRES_USER='audit_app'; $runtime.POSTGRES_PASSWORD=$applicationPassword
    $runtime.DATABASE_URL="postgresql+asyncpg://audit_app:${applicationPassword}@${dbName}:5432/$database"
    $runtime.DATABASE_URL_SYNC="postgresql://audit_app:${applicationPassword}@${dbName}:5432/$database"
    $runtime.Remove('MIGRATION_DATABASE_URL')
    $runtimeFile=Write-EnvironmentFile 'application' $runtime
    $configurationInputs=[ordered]@{
        application_environment_sha256=(Get-FileHash -LiteralPath $runtimeFile -Algorithm SHA256).Hash.ToLowerInvariant()
        sample_host_dns=$sampleHostFixture
        sample_host_scope=@('api','worker')
    }
    $configurationJson=ConvertTo-Json -InputObject $configurationInputs -Depth 5 -Compress
    $configurationHasher=[Security.Cryptography.SHA256]::Create()
    try { $configurationFingerprint=([BitConverter]::ToString($configurationHasher.ComputeHash($utf8.GetBytes($configurationJson)))).Replace('-','').ToLowerInvariant() }
    finally { $configurationHasher.Dispose() }
    [IO.File]::WriteAllText((Join-Path $ReportDirectory 'network-fixture.json'),$configurationJson,$utf8)
    $revision=Invoke-LoggedCommand docker @('exec',$dbName,'psql','-U','audit','-d',$database,'-At','-c','SELECT version_num FROM alembic_version ORDER BY version_num') 'record-migration-version'
    $migrationVersion=$revision.Output.Trim()
    $workspaceOptions=@('--env-file',$runtimeFile,'--workdir','/app/apps/backend')
    $mailOptions=$workspaceOptions+@('--no-healthcheck')
    Start-OwnedContainer $mailName $imageIds[$BackendImage] $mailOptions @('python','-m','app.modules.notifications.dev_mail_server','--host','0.0.0.0','--smtp-port','1025','--web-port','8025')
    Wait-Http "http://127.0.0.1:$storagePort/minio/health/live" 'storage-http-ready'
    Wait-Http "http://127.0.0.1:$mailPort/livez" 'mail-http-ready'
    Wait-Protocol $mailName @('python','-c','import socket; s=socket.create_connection(("127.0.0.1",1025),timeout=3); assert s.recv(3)==b"220"; s.close()')
    $applicationOptions=$workspaceOptions+$sampleHostOptions
    Start-OwnedContainer $apiName $imageIds[$BackendImage] $applicationOptions @('uvicorn','app.main:app','--host','0.0.0.0','--port','8000')
    Wait-Http "http://127.0.0.1:$apiPort/api/v1/health/ready" 'api-database-redis-ready'
    Wait-Http "http://127.0.0.1:$apiPort/api/v1/health/storage" 'api-storage-ready'
    $workerNode="audit-worker@$resourcePrefix"
    Start-OwnedContainer $workerName $imageIds[$BackendImage] ($applicationOptions+@('--no-healthcheck')) @('celery','-A','app.core.celery_app','worker','--pool=solo','--concurrency=1','--hostname',$workerNode,'-l','info','-Q','default,publishing,ai_gen,sync')
    Wait-Protocol $workerName @('celery','-A','app.core.celery_app','inspect','ping','--destination',$workerNode,'--timeout','5') 'pong'
    $hostEnvironment=$runtime.Clone()
    $hostEnvironment.POSTGRES_HOST='127.0.0.1'
    $hostEnvironment.DATABASE_URL="postgresql+asyncpg://audit_app:${applicationPassword}@127.0.0.1:$dbPort/$database"
    $hostEnvironment.DATABASE_URL_SYNC="postgresql://audit_app:${applicationPassword}@127.0.0.1:$dbPort/$database"
    $hostEnvironment.REDIS_HOST='127.0.0.1'
    $hostEnvironment.REDIS_URL="redis://:${redisPassword}@127.0.0.1:$redisPort/0"
    $hostEnvironment.CELERY_BROKER_URL="redis://:${redisPassword}@127.0.0.1:$redisPort/1"
    $hostEnvironment.CELERY_RESULT_BACKEND="redis://:${redisPassword}@127.0.0.1:$redisPort/2"
    $hostEnvironment.S3_ENDPOINT_URL="http://127.0.0.1:$storagePort"
    $hostEnvironment.SMTP_HOST='127.0.0.1'; $hostEnvironment.SMTP_PORT=$smtpPort
    $hostEnvironment.MAILPIT_WEB_URL="http://127.0.0.1:$mailPort"
    $hostEnvironment['E2E_API_BASE_URL']="http://127.0.0.1:$apiPort"
    $hostEnvironment['E2E_MAILPIT_URL']="http://127.0.0.1:$mailPort"
    $hostEnvironment['E2E_EVIDENCE_DIR']=Join-Path $ReportDirectory 'evidence'
    $hostEnvironment['E2E_ISOLATED_INVOCATION']=$runId
    $hostEnvironment.PYTHONPATH=Join-Path $repoRoot 'apps\backend'
    $hostEnvironment['HTTP_PROXY']=''; $hostEnvironment['HTTPS_PROXY']=''; $hostEnvironment['ALL_PROXY']=''
    $hostEnvironment['NO_PROXY']='localhost,127.0.0.1,::1'
    $hostEnvironment['CI']='1'
    $hostEnvironment['MIGRATION_DATABASE_URL']=$null
    $hostEnvironment['SOCIONAI_ENV_FILE']=$null
    $testsStarted=$true
    $junitPath=Join-Path $ReportDirectory 'backend-e2e-junit.xml'
    $testResult=Invoke-LoggedCommand $PythonExecutable @('-m','pytest','apps/backend/tests/e2e','-q',"--junitxml=$junitPath",'-p','no:cacheprovider',"--basetemp=$(Join-Path $ReportDirectory 'pytest-temp')") 'backend-e2e' -Environment $hostEnvironment -TimeoutSeconds $TestTimeoutSeconds -AllowFailure
    $testExitCode=$testResult.ExitCode
    $status=if ($testExitCode -eq 0) { 'PASSED' } else { 'FAILED' }
    $failure="Exit code: $testExitCode. Application role: NOSUPERUSER NOBYPASSRLS. See sanitized execution.log and JUnit evidence."
    if ($VerifyPortals) {
        # Recovery tests control their own clocks. Start the real periodic
        # scheduler only afterward, for actual delayed browser workflows.
        $beatName="$resourcePrefix-beat"
        Start-OwnedContainer $beatName $imageIds[$BackendImage] ($applicationOptions+@('--no-healthcheck')) @('celery','-A','app.core.celery_app','beat','-l','info','-s','/tmp/celerybeat-schedule','--pidfile=/tmp/celerybeat.pid')
        $beatProbe='from pathlib import Path; from app.core.scheduler import check_scheduler_health; p=Path("/tmp/celerybeat.pid"); value=p.read_text().strip() if p.exists() else ""; raise SystemExit(0 if value.isdigit() and check_scheduler_health(int(value))[0] else 1)'
        Wait-Protocol $beatName @('python','-c',$beatProbe)
        $portalManifestPath=Join-Path $ReportDirectory 'portal-workflows\results.json'
        $portalVerificationStarted=$true
        $portalRun=Invoke-LoggedCommand powershell.exe @(
            '-NoProfile','-NonInteractive','-File',(Join-Path $PSScriptRoot 'verify_portal_themes.ps1'),
            '-Mode','workflows','-PythonExecutable',$PythonExecutable,
            '-ApiUrl',$hostEnvironment['E2E_API_BASE_URL'],
            '-MailpitUrl',$hostEnvironment.MAILPIT_WEB_URL,
            '-StorageUrl',$hostEnvironment.S3_ENDPOINT_URL,'-StorageBucket',$hostEnvironment.S3_BUCKET_NAME,
            '-AdminPort',$portalAdminPort.ToString(),'-CustomerPort',$portalCustomerPort.ToString(),
            '-ReportDirectory',(Join-Path $ReportDirectory 'portal-workflows'),
            '-InvocationId',$runId
        ) 'portal-cookie-workflows' -TimeoutSeconds $TestTimeoutSeconds -AllowFailure
        if ($portalRun.ExitCode -ne 0) {
            $status='FAILED'
            if ($testExitCode -eq 0) { $testExitCode=$portalRun.ExitCode }
        }
        $failure+=" Portal verification exit code: $($portalRun.ExitCode). See the separate portal-workflows/results.json."
    }
} catch {
    $failure=Protect-Output $_.Exception.Message
    if ($testsStarted) { $status='FAILED' }
} finally {
    if ($portalVerificationStarted) {
        try { Stop-PortalVerificationProcesses }
        catch { $cleanupFailures.Add((Protect-Output $_.Exception.Message)) }
    }
    $cleanupNames=$containers.ToArray()
    [array]::Reverse($cleanupNames)
    $cleanupNames=@($cleanupNames | Where-Object { $_ -ne $gatewayName })
    if ($containers.Contains($gatewayName)) { $cleanupNames=@($gatewayName)+$cleanupNames }
    foreach ($name in $cleanupNames) {
        try {
            $inspection=Invoke-LoggedCommand docker @('inspect','--format',"{{ index .Config.Labels `"$ownerLabel`" }}",$name) 'inspect-cleanup-owner' -AllowFailure
            if ($inspection.ExitCode -ne 0) { continue }
            if ($inspection.Output.Trim() -ne $runId) { throw 'Owner label mismatch; resource preserved.' }
            Invoke-LoggedCommand docker @('logs',$name) "logs-$name" -AllowFailure | Out-Null
            Invoke-LoggedCommand docker @('rm','--force','--volumes',$name) "remove-$name" | Out-Null
        } catch { $cleanupFailures.Add((Protect-Output $_.Exception.Message)) }
    }
    $cleanupNetworks=@()
    if ($gatewayNetworkAttempted) { $cleanupNetworks+=$gatewayNetworkName }
    if ($networkAttempted) { $cleanupNetworks+=$networkName }
    foreach ($ownedNetwork in $cleanupNetworks) {
        try {
            $inspection=Invoke-LoggedCommand docker @('network','inspect','--format',"{{ index .Labels `"$ownerLabel`" }}",$ownedNetwork) 'inspect-network-owner' -AllowFailure
            if ($inspection.ExitCode -eq 0) {
                if ($inspection.Output.Trim() -ne $runId) { throw 'Owner label mismatch; network preserved.' }
                Invoke-LoggedCommand docker @('network','rm',$ownedNetwork) 'remove-owned-network' | Out-Null
            }
        } catch { $cleanupFailures.Add((Protect-Output $_.Exception.Message)) }
    }
    $allowed=[IO.Path]::GetFullPath((Join-Path $repoRoot '.local\run')).TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    $resolved=[IO.Path]::GetFullPath($secretDirectory)
    if (-not $resolved.StartsWith($allowed,[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid credential cleanup path.' }
    Remove-Item -LiteralPath $resolved -Recurse -Force -ErrorAction SilentlyContinue
}
if ($cleanupFailures.Count) { $failure+=' Cleanup: ' + ($cleanupFailures -join ' '); $status='FAILED' }
# Parse and sanitize structured artifacts before calculating their content hashes.
$sanitize=@'
import json, os, sys, xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]) / 'scripts' / 'testing'))
from platform_audit import redact_details
root = Path(sys.argv[2])
secrets = json.loads(os.environ['SOCIONAI_E2E_REDACTIONS'])
def clean(value):
    for secret in secrets:
        if secret:
            value = value.replace(secret, '[REDACTED]')
    return redact_details(value)
junit = root / 'backend-e2e-junit.xml'
if junit.exists():
    try:
        tree = ET.parse(junit)
        for node in tree.iter():
            if node.text: node.text = clean(node.text)
            if node.tail: node.tail = clean(node.tail)
            for key, value in tuple(node.attrib.items()): node.set(key, clean(value))
        tree.write(junit, encoding='utf-8', xml_declaration=True)
    except ET.ParseError:
        junit.with_suffix('.partial.txt').write_text(clean(junit.read_text(encoding='utf-8', errors='replace')), encoding='utf-8')
        junit.unlink()
evidence = root / 'evidence' / 'backend_evidence.json'
if evidence.exists():
    def walk(value):
        if isinstance(value, str): return clean(value)
        if isinstance(value, list): return [walk(item) for item in value]
        if isinstance(value, dict): return {key: walk(item) for key, item in value.items()}
        return value
    try:
        evidence.write_text(json.dumps(walk(json.loads(evidence.read_text(encoding='utf-8'))), indent=2), encoding='utf-8')
    except json.JSONDecodeError:
        evidence.with_suffix('.partial.txt').write_text(clean(evidence.read_text(encoding='utf-8', errors='replace')), encoding='utf-8')
        evidence.unlink()
'@
try {
    Invoke-LoggedCommand $PythonExecutable @('-c',$sanitize,$repoRoot,$ReportDirectory) 'sanitize-evidence' -Environment @{ SOCIONAI_E2E_REDACTIONS=(ConvertTo-Json -InputObject $secretValues.ToArray() -Compress) } | Out-Null
} catch {
    $failure+=' Evidence sanitization failed; verification is blocked.'
    $status='BLOCKED'
    # Do not retain raw structured test output after a failed scrub.
    foreach ($path in @((Join-Path $ReportDirectory 'backend-e2e-junit.xml'),(Join-Path $ReportDirectory 'evidence\backend_evidence.json'))) {
        Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
    }
}
if ($status -eq 'PASSED' -and -not (Test-Path -LiteralPath (Join-Path $ReportDirectory 'backend-e2e-junit.xml'))) {
    $status='FAILED'; $failure+=' No valid JUnit case evidence was produced.'
}
$after=Get-SourceContext 'after'
$context=$before
if (-not $context) { $context=$after }
$context | Add-Member -NotePropertyName workspace_fingerprint_before -NotePropertyValue $context.workspace_fingerprint -Force
$context | Add-Member -NotePropertyName workspace_fingerprint_after -NotePropertyValue $after.workspace_fingerprint -Force
$context.run_id=$runId
$context.started_at=$startedAt
$context.configuration_fingerprint=$configurationFingerprint
$context | Add-Member -NotePropertyName sample_host_dns_fixture -NotePropertyValue $sampleHostFixture -Force
$context.migration_version=$migrationVersion
$context | Add-Member -NotePropertyName completed_at -NotePropertyValue ([DateTimeOffset]::UtcNow.ToString('o')) -Force
$recordedStatus=$status
if ($context.workspace_fingerprint_before -ne $context.workspace_fingerprint_after) {
    $status='BLOCKED'
    $failure+=' Source changed during execution; these results do not verify the current workspace.'
}
$artifacts=@()
$junitPath=Join-Path $ReportDirectory 'backend-e2e-junit.xml'
if (Test-Path -LiteralPath $junitPath) {
    $artifacts+=@{ format='junit'; path='backend-e2e-junit.xml'; sha256=(Get-FileHash -LiteralPath $junitPath -Algorithm SHA256).Hash.ToLowerInvariant(); application='backend'; module='all-backend'; category='end-to-end'; suite='isolated-backend-services' }
}
$logPath=Join-Path $ReportDirectory 'execution.log'
$result=@{
    schema_version=1; provenance=$context
    results=@(@{ record_type='command'; application='backend'; module='all-backend'; category='end-to-end'; suite='isolated-backend-services'; name=$(if ($VerifyPortals) { 'Isolated backend and portal workflows' } else { 'Isolated backend real-service E2E' }); status=$recordedStatus; duration_seconds=$watch.Elapsed.TotalSeconds; exit_code=$testExitCode; details=$failure; log_path='execution.log'; log_sha256=(Get-FileHash -LiteralPath $logPath -Algorithm SHA256).Hash.ToLowerInvariant() })
    artifacts=$artifacts; image_ids=$imageIds; additional_manifests=@(if ($portalManifestPath) { $portalManifestPath }); backend_source_sha256=$verifiedBackendSourceDigest
}
[IO.File]::WriteAllText((Join-Path $ReportDirectory 'results.json'),($result | ConvertTo-Json -Depth 14),$utf8)
Write-Output "Backend service verification: $status. Report: $ReportDirectory"
if ($status -ne 'PASSED') { exit 1 }
