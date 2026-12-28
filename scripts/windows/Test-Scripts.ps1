<#
.SYNOPSIS
Runs the three scripts on Windows without Linux containers, for CI.
.DESCRIPTION
A function named "docker" stands in for Docker. It hands every call to a real program that
records the arguments, because Windows PowerShell 5.1 changes some of them on the way. The
real stack is tested by check_stack.sh; this covers .env, refusals, arguments and exit codes.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$envPath = Join-Path $root '.env'
if (Test-Path -LiteralPath $envPath) { throw 'There is already a .env here; this check is for a throwaway checkout.' }
$global:os = 'linux'; $global:volume = $false; $global:web = $null

$global:record = [IO.Path]::GetTempFileName()
$global:recorder = [IO.Path]::GetTempFileName()
Set-Content -Encoding Ascii $global:recorder @'
import json, sys
with open(sys.argv[1], 'a') as record:
    record.write(json.dumps(sys.argv[2:]) + '\n')
if sys.argv[2:3] == ['version'] or 'inspect' in sys.argv or 'json' in sys.argv or '--quiet' in sys.argv and 'ps' in sys.argv:
    print('progress on stderr', file=sys.stderr)
'@
function Clear-Calls { Set-Content $global:record $null }
function Get-Calls { @(Get-Content $global:record | Where-Object { $_ } | ForEach-Object { (ConvertFrom-Json $_) -join ' ' }) }

function Assert([bool]$Condition, [string]$What) {
    if (-not $Condition) { Write-Host "::error::Windows script check failed: $What"; exit 1 }
    Write-Host "ok: $What"
}

function Run([string]$Name, [hashtable]$Options = @{}) {
    $global:LASTEXITCODE = 0
    $script:output = (& (Join-Path $PSScriptRoot "$Name-DarooBank.ps1") @Options *>&1 | Out-String)
    return $global:LASTEXITCODE
}

# The real program first: progress on stderr must not become a fatal error in 5.1.
if (Get-Command docker -CommandType Application -ErrorAction SilentlyContinue) {
    & {
        . (Join-Path $PSScriptRoot 'Common.ps1')
        Get-DockerOutput volume inspect daroobank-does-not-exist | Out-Null
        Assert ($LASTEXITCODE -ne 0) 'a failing docker call is an exit code, not an exception'
    }
}

function global:docker {
    & python $global:recorder $global:record @args
    $line = "$args"
    $global:LASTEXITCODE = 0
    if ($line -like 'version*') { return $global:os }
    if ($line -like '*config --format json*') { return '{"name": "daroobankcom"}' }
    if ($line -like 'volume inspect*') { if (-not $global:volume) { $global:LASTEXITCODE = 1 }; return }
    if ($line -like '*ps --status running*') { if ($global:web) { return 'abc' }; return }
    if ($line -like '*pg_database*') { return 'postgres', 'daroobank_dev' }
    if ($line -like 'compose up*web') {
        if (-not $global:web) {
            $folder = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid())
            New-Item -ItemType Directory (Join-Path $folder 'prices') | Out-Null
            Set-Content (Join-Path $folder 'prices/index.html') 'ok'
            $global:web = Start-Process python -ArgumentList '-m', 'http.server', '8000', '--bind', '127.0.0.1', '--directory', "`"$folder`"" -PassThru -WindowStyle Hidden
        }
        return
    }
    if ($line -eq 'compose stop' -and $global:web) { Stop-Process -Id $global:web.Id -Force; $global:web.WaitForExit(); $global:web = $null }
}

try {
    Assert (-not [IO.File]::ReadAllText((Join-Path $root 'compose.yaml')).Contains("`r")) 'the checkout keeps Linux line endings'
    Assert ((Run 'Stop') -eq 1) 'stop before the first start is refused'
    $global:os = 'windows'
    Assert ((Run 'Start') -eq 1 -and $output -match 'Linux containers' -and -not (Test-Path $envPath)) 'Windows containers are refused'
    $global:os = $null
    Assert ((Run 'Start') -eq 1 -and $output -match 'not running') 'a stopped Docker Desktop is reported'
    $global:os = 'linux'
    $global:volume = $true
    Assert ((Run 'Start') -eq 1 -and $output -match 'daroobankcom_postgres_data' -and -not (Test-Path $envPath)) 'a volume without .env is refused'
    $global:volume = $false

    Clear-Calls
    Assert ((Run 'Start') -eq 0) "first start succeeds"
    Assert ($output -match 'http://127\.0\.0\.1:8000') 'the address is shown'
    $bytes = [IO.File]::ReadAllBytes($envPath)
    $text = [IO.File]::ReadAllText($envPath)
    Assert ($bytes[0] -eq [byte][char]'#' -and -not $text.Contains("`r")) '.env has no byte order mark and no carriage returns'
    $key = [regex]::Match($text, '(?m)^DAROOBANK_SECRET_KEY=([0-9a-f]{96})$').Groups[1].Value
    $password = [regex]::Match($text, '(?m)^POSTGRES_PASSWORD=([0-9a-f]{48})$').Groups[1].Value
    Assert ($text -match '(?m)^COMPOSE_PROJECT_NAME=daroobankcom$') 'the project name is kept in .env'
    Assert ($key -and $password -and $text -notmatch '=replace-with-') 'random secrets replace every placeholder'
    Assert (-not $output.Contains($key) -and -not $output.Contains($password)) 'no secret is shown'
    & git -C $root check-ignore -q .env
    Assert ($LASTEXITCODE -eq 0) 'git ignores .env'
    $order = @(Get-Calls | Where-Object { $_ -match '^compose (config --quiet|build|up)' })
    Assert (($order -join '|') -match '^compose config --quiet\|compose build\|compose up .* db\|compose up .* web$') 'validate, build, database, application'
    Assert (-not $env:POSTGRES_PASSWORD -and -not (Test-Path Env:POSTGRES_DB)) 'no temporary variable is left behind'

    Assert ((Run 'Start' @{SkipBuild = $true}) -eq 0 -and [IO.File]::ReadAllText($envPath) -ceq $text) 'a second start keeps .env'
    Clear-Calls
    Assert ((Run 'Start' @{Demo = $true}) -eq 0) 'demo start succeeds'
    $demoText = [IO.File]::ReadAllText($envPath)
    Assert ($demoText -ceq $text.Replace('POSTGRES_DB=daroobank_dev', 'POSTGRES_DB=daroobank_demo').Replace('DAROOBANK_DEMO_DATA=0', 'DAROOBANK_DEMO_DATA=1')) 'the demo switch changes two lines only'
    Assert (@(Get-Calls | Where-Object { $_ -match 'createdb' }).Count -eq 1 -and @(Get-Calls | Where-Object { $_ -match 'seed_demo_data' }).Count -eq 1) 'the demo database is created and filled'
    $raw = @(Get-Content $global:record)
    Assert ($raw -contains '["compose", "exec", "-T", "db", "sh", "-c", "psql -U $POSTGRES_USER -d postgres -Atc ''SELECT datname FROM pg_database''"]') 'the database query reaches docker as one argument'
    Assert ($raw -contains '["compose", "exec", "-T", "db", "sh", "-c", "createdb -U $POSTGRES_USER daroobank_demo"]') 'the createdb command reaches docker as one argument'

    # Going back to the normal database leaves the flag behind. Nothing may be seeded then, and
    # the start has to finish, or an owner reads it as a broken start.
    $mixed = $demoText.Replace('POSTGRES_DB=daroobank_demo', 'POSTGRES_DB=daroobank_dev')
    [IO.File]::WriteAllText($envPath, $mixed, (New-Object Text.UTF8Encoding $false))
    Clear-Calls
    Assert ((Run 'Start' @{SkipBuild = $true}) -eq 0) 'a normal database with a stale demo flag still starts'
    Assert ([IO.File]::ReadAllText($envPath) -match '(?m)^DAROOBANK_DEMO_DATA=0$') 'the stale demo flag is cleared'
    Assert ($output -match 'Turned demo data off') 'the reason is printed'
    Assert (-not @(Get-Calls | Where-Object { $_ -match 'seed_demo_data' })) 'nothing is seeded into a normal database'

    # One line changes, and a second start has nothing left to clear.
    $cleared = [IO.File]::ReadAllText($envPath)
    Assert (@($mixed -split "`n" | Where-Object { $_ -and $cleared -notmatch [regex]::Escape($_) }).Count -eq 1) 'exactly one line of .env changed'
    Clear-Calls
    Assert ((Run 'Start' @{SkipBuild = $true}) -eq 0 -and -not ($output -match 'Turned demo data off')) 'a second start has nothing to clear'
    Assert ([IO.File]::ReadAllText($envPath) -ceq $cleared) 'the second start leaves .env alone'

    # A demo database keeps its own .env: only a database that is not a demo one loses the flag.
    $demoAgain = $cleared.Replace('POSTGRES_DB=daroobank_dev', 'POSTGRES_DB=daroobank_demo')
    [IO.File]::WriteAllText($envPath, $demoAgain, (New-Object Text.UTF8Encoding $false))
    Clear-Calls
    Assert ((Run 'Start' @{SkipBuild = $true}) -eq 0) 'a demo database with a cleared flag still starts'
    Assert ([IO.File]::ReadAllText($envPath) -ceq $demoAgain) 'a demo database keeps its .env as it is'
    [IO.File]::WriteAllText($envPath, $cleared, (New-Object Text.UTF8Encoding $false))

    Assert ((Run 'Status') -eq 0) 'status reports a working site'
    Clear-Calls
    Assert ((Run 'Stop') -eq 0 -and -not @(Get-Calls | Where-Object { $_ -match ' down|-v\b|volume' })) 'stop never removes data'
    Assert ((Run 'Status') -eq 1 -and $output -match 'nothing answers') 'status reports a stopped site'

    $other = New-Object Net.Sockets.TcpListener ([Net.IPAddress]::Loopback), 8000
    $other.Start()
    try { Assert ((Run 'Start') -eq 1 -and $output -match 'Port 8000') 'a used port is reported' } finally { $other.Stop() }

    # A Windows folder can hold a space and Persian letters. Copy the scripts somewhere like that
    # and run the documented start there, so the quoting is exercised on Windows too.
    $elsewhere = Join-Path ([IO.Path]::GetTempPath()) ('Owner ' + [char]0x062F + [char]0x0627 + [char]0x0631 + [char]0x0648 + ' review')
    $folded = Join-Path $elsewhere 'daroobank.com'
    New-Item -ItemType Directory -Force $folded | Out-Null
    Copy-Item (Join-Path $root 'compose.yaml'), (Join-Path $root '.env.example') $folded
    Copy-Item (Join-Path $root 'scripts') $folded -Recurse
    try {
        $foldedEnv = Join-Path $folded '.env'
        Assert (-not (Test-Path -LiteralPath $foldedEnv)) 'the copied checkout starts without .env'
        $global:LASTEXITCODE = 0
        $foldedStart = (& (Join-Path $folded 'scripts\windows\Start-DarooBank.ps1') *>&1 | Out-String)
        Assert ($LASTEXITCODE -eq 0) 'the start works from a path with a space and Persian letters'
        Assert ($foldedStart -match 'DarooBank is ready') 'the address is shown for that folder'
        Assert ((Test-Path -LiteralPath $foldedEnv) -and [IO.File]::ReadAllText($foldedEnv) -match '(?m)^POSTGRES_DB=daroobank_dev$') 'its own .env is created beside it'
        $global:LASTEXITCODE = 0
        $foldedStop = (& (Join-Path $folded 'scripts\windows\Stop-DarooBank.ps1') *>&1 | Out-String)
        Assert ($LASTEXITCODE -eq 0 -and $foldedStop -match 'All data is kept') 'it stops there too'
    }
    finally { Remove-Item -LiteralPath $elsewhere -Recurse -Force -ErrorAction SilentlyContinue }

    # The first thing an owner without Docker sees. Take the stand-in away and empty PATH, so the
    # real refusal runs; this is the last case, because the stand-in is not restored afterwards.
    Remove-Item -Path Function:\docker -ErrorAction SilentlyContinue
    $savedPath = $env:PATH
    try {
        $env:PATH = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid())
        New-Item -ItemType Directory -Force $env:PATH | Out-Null
        Assert (-not (Get-Command docker -ErrorAction SilentlyContinue)) 'Docker cannot be found any more'
        Assert ((Run 'Start') -eq 1 -and $output -match 'Docker was not found') 'a missing Docker is refused by start'
        Assert ((Run 'Status') -eq 1 -and $output -match 'Docker was not found') 'a missing Docker is refused by status'
        Assert ((Run 'Stop') -eq 1 -and $output -match 'Docker was not found') 'a missing Docker is refused by stop'
    }
    finally { $env:PATH = $savedPath }
    Write-Host 'All Windows script checks passed.'
}
finally {
    if ($global:web) { Stop-Process -Id $global:web.Id -Force }
    Remove-Item $global:record, $global:recorder
    Remove-Item -LiteralPath $envPath -ErrorAction SilentlyContinue
}
exit 0
