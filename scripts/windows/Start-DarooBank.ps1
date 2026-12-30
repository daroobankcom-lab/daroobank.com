<#
.SYNOPSIS
Builds and starts DarooBank on this computer only, then waits until it answers.
.DESCRIPTION
Safe to run again at any time: it keeps the .env file, its passwords and the database.
.PARAMETER Demo
Use a separate database with fabricated products. An existing database is not touched.
.PARAMETER SkipBuild
Start the image built last time, for example without an internet connection.
#>
param([switch]$Demo, [switch]$SkipBuild)
. (Join-Path $PSScriptRoot 'Common.ps1')

function New-Secret([int]$Bytes) {
    $buffer = New-Object byte[] $Bytes
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    $generator.GetBytes($buffer)
    $generator.Dispose()
    -join ($buffer | ForEach-Object { $_.ToString('x2') })
}

# Reads a value the way Compose's dotenv parser does: an optional `export ` prefix, surrounding
# single or double quotes around the whole value, and trailing whitespace are all accepted.
function Get-EnvValue([string]$Text, [string]$Name) {
    $match = [regex]::Match($Text, "(?m)^[ \t]*(?:export[ \t]+)?$Name=(.*?)\r?$")
    if (-not $match.Success) { return '' }
    $value = $match.Groups[1].Value.Trim()
    if ($value.Length -ge 2) {
        $first = $value.Substring(0, 1)
        $last = $value.Substring($value.Length - 1, 1)
        if (($first -eq '"' -and $last -eq '"') -or ($first -eq "'" -and $last -eq "'")) {
            $value = $value.Substring(1, $value.Length - 2)
        }
    }
    $value
}

function Set-EnvValue([string]$Text, [string]$Name, [string]$Value) {
    $line = [regex]"(?m)^[ \t]*(?:export[ \t]+)?$Name=[^\r\n]*"
    if ($line.IsMatch($Text)) { return $line.Replace($Text, "$Name=$Value", 1) }
    return $Text.TrimEnd() + "`n$Name=$Value`n"
}

function Save-EnvFile([string]$Text) {
    # No byte order mark; Set-Content in Windows PowerShell would add one.
    [IO.File]::WriteAllText($EnvFile, $Text, (New-Object Text.UTF8Encoding $false))
}

# Connecting is more reliable than binding: Windows can allow a second bind to a used port.
function Test-PortFree([int]$Port) {
    $client = New-Object Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); return $false } catch { return $true } finally { $client.Close() }
}

function Get-ProjectName {
    # Compose needs the required variables even to print the project name.
    $names = 'POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD', 'DAROOBANK_SECRET_KEY'
    $before = @{}
    foreach ($name in $names) {
        $before[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, 'unused')
    }
    try { $config = (Get-DockerOutput compose config --format json) -join "`n" }
    finally {
        foreach ($name in $names) {
            # An empty value would still win over .env, so an unset variable must be removed again.
            if ($null -eq $before[$name]) { Remove-Item "Env:$name" }
            else { [Environment]::SetEnvironmentVariable($name, $before[$name]) }
        }
    }
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'compose.yaml could not be read. Run "docker compose config --quiet" to see why.' }
    ($config | ConvertFrom-Json).name
}

function Initialize-EnvFile {
    if (Test-Path -LiteralPath $EnvFile) {
        # A .env saved by a Windows editor can begin with a byte order mark; without this, the
        # first name would be read as a name with an invisible character in front of it.
        $text = [IO.File]::ReadAllText($EnvFile).TrimStart([char]0xFEFF)
        if ($text -match '(?m)^[A-Z_]+=replace-with-') {
            Stop-WithMessage '.env still contains "replace-with-" placeholders. If DarooBank never ran with it, delete .env and start again.'
        }
        Write-Host 'Using the existing .env file.'
        return $text
    }
    $project = Get-ProjectName
    $volume = "${project}_postgres_data"
    Get-DockerOutput volume inspect $volume | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Stop-WithMessage ".env is missing, but the database volume `"$volume`" exists and only opens with the password from that file. Put the old .env back. docs/LOCAL_REVIEW.md explains what to do if it is lost."
    }
    $text = [IO.File]::ReadAllText((Join-Path $Root '.env.example')).Replace("`r`n", "`n")
    $text = Set-EnvValue $text 'DAROOBANK_SECRET_KEY' (New-Secret 48)
    $text = Set-EnvValue $text 'POSTGRES_USER' 'daroobank_local'
    $text = Set-EnvValue $text 'POSTGRES_PASSWORD' (New-Secret 24)
    # Another PostgreSQL on this computer often holds port 5432.
    $port = 5432
    while ($port -lt 5452 -and -not (Test-PortFree $port)) { $port++ }
    $text = Set-EnvValue $text 'POSTGRES_PORT' "$port"
    # Compose names the volume after the folder; this keeps the data when the folder is renamed.
    $text = Set-EnvValue $text 'COMPOSE_PROJECT_NAME' $project
    Save-EnvFile $text
    Write-Host 'Created .env with new random secrets. They stay on this computer and are not shown.'
    return $text
}

function Select-DemoDatabase([string]$Text) {
    $current = Get-EnvValue $Text 'POSTGRES_DB'
    if ($current -eq 'daroobank_demo' -and (Get-EnvValue $Text 'DAROOBANK_DEMO_DATA') -eq '1') { return $Text }
    $Text = Set-EnvValue $Text 'POSTGRES_DB' 'daroobank_demo'
    $Text = Set-EnvValue $Text 'DAROOBANK_DEMO_DATA' '1'
    Save-EnvFile $Text
    Write-Host "Switched .env to the demo database. To go back, set POSTGRES_DB=$current there; the demo flag is cleared for you."
    return $Text
}

# A .env that names a normal database must not keep asking for demo data: the seed is refused
# after the site is already up, which reads like a broken start. Only that one line changes.
function Clear-DemoFlag([string]$Text) {
    if ((Get-EnvValue $Text 'POSTGRES_DB') -clike '*_demo') { return $Text }
    if ((Get-EnvValue $Text 'DAROOBANK_DEMO_DATA') -ne '1') { return $Text }
    $Text = Set-EnvValue $Text 'DAROOBANK_DEMO_DATA' '0'
    Save-EnvFile $Text
    Write-Host 'Turned demo data off: this .env names a database that is not a demo one.'
    return $Text
}

# The demo rule is the application's own: a database name ends in lower-case "_demo". PowerShell's
# -like and -eq ignore case, so a name like "SHOP_DEMO" would look like a demo name to the script
# and like a normal one to Django, and the start would end with a refused seed.
function Assert-DemoNameSupported([string]$Name) {
    if ($Name -ne '' -and $Name -like '*_demo' -and $Name -cnotlike '*_demo') {
        Stop-WithMessage "POSTGRES_DB is `"$Name`", which is not the demo spelling: the demo rule is lower case and the name must end in `"_demo`". Write it in lower case, or choose another name."
    }
}

# Reading the encoding is safe at any time. Refusing here means the owner reads one clear sentence
# instead of a Persian-page error later, and it happens before anything writes to the database.
# The database this .env names may not exist yet: a new volume creates only POSTGRES_DB, and the demo
# database is created below this check. Absence is therefore reported as itself, and the image's own
# gate checks the encoding again when the application starts.
function Assert-DatabaseEncoding([string]$Database, [switch]$WillCreate) {
    if ($Database -notmatch '^[A-Za-z0-9_]+$') {
        Stop-WithMessage "POSTGRES_DB is `"$Database`", which DarooBank cannot use as a database name. Letters, digits and underscores only."
    }
    $query = 'psql -U $POSTGRES_USER -d postgres -Atc ''SELECT datname FROM pg_database'''
    $databases = @(Get-DockerOutput compose exec -T db sh -c $query | Where-Object { "$_".Trim() -ne '' })
    if ($LASTEXITCODE -ne 0) {
        Stop-WithLogs 'The database answered, but it could not be asked which databases it holds.'
    }
    if ($databases -notcontains $Database) {
        if ($WillCreate) {
            Write-Host "The database $Database does not exist yet; it is created below."
            return
        }
        Stop-WithMessage ("POSTGRES_DB names `"" + $Database + "`", which this volume does not hold. It holds: " + ($databases -join ', ') + ". The first start of a new volume creates POSTGRES_DB; an existing volume keeps the databases it was created with. Set POSTGRES_DB to one of those names, or start with -Demo for the demo database.")
    }
    $query = 'psql -U $POSTGRES_USER -d ' + $Database + ' -Atc ''SHOW server_encoding'''
    $lines = @(Get-DockerOutput compose exec -T db sh -c $query | Where-Object { "$_".Trim() -ne '' })
    if ($LASTEXITCODE -ne 0 -or $lines.Count -eq 0) {
        Stop-WithLogs ("The database `"" + $Database + "`" could not be asked for its text encoding; the message above says why.")
    }
    $encoding = "$($lines[$lines.Count - 1])".Trim()
    if ($encoding -eq 'UTF8') {
        Write-Host "The database stores text as UTF-8 ($Database)."
        return
    }
    Stop-WithLogs ("The database `"" + $Database + "`" was created with the text encoding " + $encoding + ", and DarooBank needs UTF-8 for Persian text: names and search terms cannot be stored in it. Nothing was deleted. If this database is empty and you do not need it, its volume can be recreated deliberately, which deletes it; docs/LOCAL_REVIEW.md names that one command and the copy-first steps for a database you need.")
}

# Compose reads a duplicated name as its last line while a person reads the first, so a hand-edited
# .env can mean two things at once. Rather than pick a side, the names are listed and the start stops.
function Assert-EnvFileIsUnambiguous([string]$Text) {
    $names = 'POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD', 'POSTGRES_PORT', 'DAROOBANK_DEMO_DATA', 'DAROOBANK_SECRET_KEY'
    $repeated = @()
    foreach ($name in $names) {
        if ([regex]::Matches($Text, "(?m)^[ \t]*(?:export[ \t]+)?$name=").Count -gt 1) { $repeated += $name }
    }
    if ($repeated.Count -gt 0) {
        Stop-WithMessage ("The .env file sets " + ($repeated -join ', ') + " more than once. Keep one line for each name, then start again.")
    }
}

function Stop-WithLogs([string]$Message) {
    & docker compose ps --all
    & docker compose logs --no-color --tail 40
    Stop-WithMessage $Message
}

Push-Location $Root
try {
    Assert-Docker
    $settings = Initialize-EnvFile
    Assert-EnvFileIsUnambiguous $settings
    Assert-DemoNameSupported (Get-EnvValue $settings 'POSTGRES_DB')
    if ($Demo) { $settings = Select-DemoDatabase $settings } else { $settings = Clear-DemoFlag $settings }

    & docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'The Compose settings are not valid; the message above says why.' }

    if (-not (Get-DockerOutput compose ps --status running --quiet web) -and -not (Test-PortFree 8000)) {
        Stop-WithMessage 'Port 8000 is used by another program. Close that program, then try again.'
    }

    if (-not $SkipBuild) {
        Write-Host 'Building the application. The first time takes several minutes.'
        & docker compose build
        if ($LASTEXITCODE -ne 0) {
            Stop-WithMessage 'The build failed. Without an internet connection, add -SkipBuild to start the version built last time.'
        }
    }

    & docker compose up -d --no-build --wait --wait-timeout 180 db
    if ($LASTEXITCODE -ne 0) { Stop-WithLogs 'PostgreSQL did not start. If the message above says that its port is not available, change POSTGRES_PORT in .env.' }
    Assert-DatabaseEncoding (Get-EnvValue $settings 'POSTGRES_DB') -WillCreate:$Demo
    if ($Demo) {
        # A volume made earlier holds only the database that was named then.
        # No double quotes here: Windows PowerShell 5.1 drops them from arguments.
        $query = 'psql -U $POSTGRES_USER -d postgres -Atc ''SELECT datname FROM pg_database'''
        $databases = @(Get-DockerOutput compose exec -T db sh -c $query)
        if ($databases -notcontains 'daroobank_demo') {
            & docker compose exec -T db sh -c 'createdb -U $POSTGRES_USER daroobank_demo'
            if ($LASTEXITCODE -ne 0) { Stop-WithLogs 'The demo database could not be created.' }
        }
    }
    & docker compose up -d --no-build web
    if ($LASTEXITCODE -ne 0) { Stop-WithLogs 'The application container did not start.' }

    Write-Host 'Waiting for the application and its database.'
    $deadline = (Get-Date).AddSeconds(180)
    # This page reads the database, so 200 also means that the migrations have run.
    while ((Get-PageStatus '/prices/') -ne 200) {
        if ((Get-Date) -gt $deadline) { Stop-WithLogs 'The application did not become ready within three minutes.' }
        Start-Sleep -Seconds 2
    }

    if ((Get-EnvValue $settings 'DAROOBANK_DEMO_DATA') -eq '1') {
        & docker compose exec -T web python manage.py seed_demo_data
        if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'The site runs, but the demo data was refused; the message above says why.' }
    }

    & docker compose ps
    Write-Host ''
    Write-Host "DarooBank is ready: $Url" -ForegroundColor Green
    Write-Host 'Only this computer can open it. Status and logs: Status-DarooBank.ps1. Stop, keeping all data: Stop-DarooBank.ps1.'
}
finally { Pop-Location }
