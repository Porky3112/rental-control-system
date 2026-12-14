$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$containerName = 'rental-control-system-test-db'
$expectedDatabase = 'alquileres_test'
$expectedPort = '55432'
$expectedVolume = 'rental-control-system_test_postgres_data'
$python = 'C:\rental-control-system\.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    throw 'Project virtual environment was not found.'
}

$running = & docker inspect --format '{{.State.Running}}' $containerName 2>$null
if ($LASTEXITCODE -ne 0 -or $running.Trim() -ne 'true') {
    throw 'Isolated PostgreSQL container is unavailable or not running.'
}

$portsJson = & docker inspect --format '{{json .NetworkSettings.Ports}}' $containerName
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the test container port mapping.' }
$ports = $portsJson | ConvertFrom-Json
$bindings = @($ports.'5432/tcp')
if ($bindings.Count -ne 1 -or $bindings[0].HostIp -ne '127.0.0.1' -or $bindings[0].HostPort -ne $expectedPort) {
    throw 'Test PostgreSQL must publish only 127.0.0.1:55432.'
}

$mountsJson = & docker inspect --format '{{json .Mounts}}' $containerName
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the test container volume.' }
$mounts = @($mountsJson | ConvertFrom-Json)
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
    throw 'The isolated container database identity does not match the approved test target.'
}

& docker exec $containerName pg_isready -h 127.0.0.1 -p 5432 *> $null
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL inside the isolated container is not accepting connections.' }

$tcp = [System.Net.Sockets.TcpClient]::new()
try {
    $connect = $tcp.BeginConnect('127.0.0.1', [int]$expectedPort, $null, $null)
    if (-not $connect.AsyncWaitHandle.WaitOne(3000) -or -not $tcp.Connected) {
        throw '127.0.0.1:55432 is not reachable from the host.'
    }
    $tcp.EndConnect($connect)
} finally {
    $tcp.Dispose()
}

$savedDatabaseUrl = $env:DATABASE_URL
$savedTestMode = $env:PATCH009_TEST_MODE
try {
    $encodedUser = [Uri]::EscapeDataString($dbEnvironment['POSTGRES_USER'])
    if ($hasPassword) {
        $encodedPassword = [Uri]::EscapeDataString($dbEnvironment['POSTGRES_PASSWORD'])
        $authority = "${encodedUser}:${encodedPassword}"
    } else {
        $authority = $encodedUser
    }
    $env:DATABASE_URL = "postgresql+asyncpg://${authority}@127.0.0.1:${expectedPort}/${expectedDatabase}"
    $env:PATCH009_TEST_MODE = '1'

    & $python -m alembic current
    if ($LASTEXITCODE -ne 0) { throw 'Could not read the Alembic revision from the isolated test database.' }

    & $python -m pytest -q tests
    if ($LASTEXITCODE -ne 0) { throw "pytest failed with exit code $LASTEXITCODE." }
} finally {
    $env:DATABASE_URL = $savedDatabaseUrl
    $env:PATCH009_TEST_MODE = $savedTestMode
    $dbEnvironment.Clear()
    $encodedPassword = $null
    $authority = $null
}
