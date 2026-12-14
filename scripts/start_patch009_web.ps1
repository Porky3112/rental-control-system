$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$containerName = 'rental-control-system-test-db'
$expectedDatabase = 'alquileres_test'
$expectedVolume = 'rental-control-system_test_postgres_data'
$python = 'C:\rental-control-system\.venv\Scripts\python.exe'
$webPort = 18009

if (-not (Test-Path -LiteralPath $python)) { throw 'Project virtual environment was not found.' }
$running = & docker inspect --format '{{.State.Running}}' $containerName 2>$null
if ($LASTEXITCODE -ne 0 -or $running.Trim() -ne 'true') { throw 'Isolated PostgreSQL is unavailable.' }
$ports = (& docker inspect --format '{{json .NetworkSettings.Ports}}' $containerName | ConvertFrom-Json)
$bindings = @($ports.'5432/tcp')
if ($bindings.Count -ne 1 -or $bindings[0].HostIp -ne '127.0.0.1' -or $bindings[0].HostPort -ne '55432') {
    throw 'Test PostgreSQL must publish only 127.0.0.1:55432.'
}
$mounts = @((& docker inspect --format '{{json .Mounts}}' $containerName | ConvertFrom-Json))
if (-not ($mounts | Where-Object { $_.Name -eq $expectedVolume -and $_.Destination -eq '/var/lib/postgresql/data' })) {
    throw 'Expected isolated test data volume was not found.'
}
$envJson = & docker inspect --format '{{json .Config.Env}}' $containerName
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect isolated PostgreSQL configuration.' }
$dbEnvironment = @{}
foreach ($entry in ($envJson | ConvertFrom-Json)) {
    $separator = $entry.IndexOf('=')
    if ($separator -gt 0) { $dbEnvironment[$entry.Substring(0, $separator)] = $entry.Substring($separator + 1) }
}
$hasPassword = -not [string]::IsNullOrWhiteSpace($dbEnvironment['POSTGRES_PASSWORD'])
$usesLocalTrust = $dbEnvironment['POSTGRES_HOST_AUTH_METHOD'] -eq 'trust'
if ($dbEnvironment['POSTGRES_DB'] -ne $expectedDatabase -or
    $dbEnvironment['POSTGRES_USER'] -ne $expectedDatabase -or
    (-not $hasPassword -and -not $usesLocalTrust)) {
    throw 'Isolated PostgreSQL identity check failed.'
}
& docker exec $containerName pg_isready -h 127.0.0.1 -p 5432 *> $null
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL is not accepting connections.' }

$tcp = [System.Net.Sockets.TcpClient]::new()
try {
    $connect = $tcp.BeginConnect('127.0.0.1', 55432, $null, $null)
    if (-not $connect.AsyncWaitHandle.WaitOne(3000) -or -not $tcp.Connected) {
        throw '127.0.0.1:55432 is not reachable from the host.'
    }
    $tcp.EndConnect($connect)
} finally { $tcp.Dispose() }

$encodedUser = [Uri]::EscapeDataString($dbEnvironment['POSTGRES_USER'])
if ($hasPassword) {
    $encodedPassword = [Uri]::EscapeDataString($dbEnvironment['POSTGRES_PASSWORD'])
    $authority = "${encodedUser}:${encodedPassword}"
} else { $authority = $encodedUser }
$env:DATABASE_URL = "postgresql+asyncpg://${authority}@127.0.0.1:55432/${expectedDatabase}"
$env:PATCH009_TEST_MODE = '1'
$env:BOOTSTRAP_ADMIN_EMAIL = 'patch009-web-admin@example.com'
$env:BOOTSTRAP_ADMIN_PASSWORD = 'Patch009-Test-Password-71!'

$process = Start-Process -FilePath $python `
    -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$webPort") `
    -WorkingDirectory 'C:\rental-control-system' `
    -WindowStyle Hidden -PassThru

$healthy = $false
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    if ($process.HasExited) { throw 'The local web process exited during startup.' }
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:$webPort/health" -TimeoutSec 2
        if ($response.status -eq 'ok' -and $response.database -eq 'ok') { $healthy = $true; break }
    } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $healthy) {
    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
    throw 'The local web application did not become healthy against the isolated database.'
}
$dbEnvironment.Clear()
"Web process started. PID=$($process.Id); URL=http://127.0.0.1:$webPort; database=127.0.0.1:55432/$expectedDatabase"
