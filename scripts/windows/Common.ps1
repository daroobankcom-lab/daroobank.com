# Shared by the Start, Status and Stop scripts. Works in Windows PowerShell 5.1 and PowerShell 7.
# Keep these files plain ASCII: Windows PowerShell reads a file without a BOM as ANSI.
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$EnvFile = Join-Path $Root '.env'
$Url = 'http://127.0.0.1:8000'

# How long to wait for a starting Docker Desktop. The CI checks set it to 0 so a refusal is
# still instant there; a person on Windows 11 gets a minute, which is what a cold start needs.
$StartupWaitSeconds = 60
if ($env:DAROOBANK_STARTUP_WAIT_SECONDS -match '^[0-9]+$') { $StartupWaitSeconds = [int]$env:DAROOBANK_STARTUP_WAIT_SECONDS }

function Stop-WithMessage([string]$Message) {
    Write-Host ''
    Write-Host "STOPPED: $Message" -ForegroundColor Red
    exit 1
}

# Run docker and return its output; the caller reads $LASTEXITCODE. Under 'Stop', Windows
# PowerShell 5.1 would turn the first progress line on stderr into a fatal error.
function Get-DockerOutput {
    $ErrorActionPreference = 'Continue'
    & docker @args 2>$null
}

function Assert-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Stop-WithMessage 'Docker was not found. Install Docker Desktop, start it, then open a new PowerShell window.'
    }
    # Docker Desktop can be open while its engine is still starting, which is the normal state
    # for a minute after someone signs in to Windows. Wait for it instead of sending the owner
    # away with a message that says to do what they already did.
    $deadline = (Get-Date).AddSeconds($StartupWaitSeconds)
    $announced = $false
    while ($true) {
        $os = Get-DockerOutput version --format '{{.Server.Os}}'
        if ($LASTEXITCODE -eq 0 -and $os) { break }
        if ((Get-Date) -ge $deadline) {
            if ($announced) {
                Stop-WithMessage "Docker Desktop is still not ready after $StartupWaitSeconds seconds. Open Docker Desktop, wait until it says the engine is running, then try again. If it is stuck, choose Restart from its tray menu."
            }
            Stop-WithMessage 'Docker Desktop is not running. Start it, wait until it reports that the engine is running, then try again.'
        }
        if (-not $announced) {
            Write-Host 'Waiting for Docker Desktop to finish starting. This can take a minute after you sign in.'
            $announced = $true
        }
        Start-Sleep -Seconds 2
    }
    if ("$os".Trim() -ne 'linux') {
        Stop-WithMessage 'Docker Desktop is set to Windows containers. Choose "Switch to Linux containers" in its tray menu.'
    }
    Get-DockerOutput compose version | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Stop-WithMessage '"docker compose" is not available. Update Docker Desktop.'
    }
    if ($announced) { Write-Host 'Docker Desktop is ready.' }
}

function Assert-EnvFile {
    if (-not (Test-Path -LiteralPath $EnvFile)) {
        Stop-WithMessage 'There is no .env file, so DarooBank has not been started from this folder yet. Run Start-DarooBank.ps1 first.'
    }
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

# Compose stops the start itself when one of these names is empty, but its message names a
# substitution and not the file. A .env that lost a line is easy to fix once the line is named.
function Assert-RequiredEnvNames([string]$Text) {
    $missing = @()
    foreach ($name in 'POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD', 'DAROOBANK_SECRET_KEY') {
        if ((Get-EnvValue $Text $name) -eq '') { $missing += $name }
    }
    if ($missing.Count -eq 0) { return }
    Stop-WithMessage (".env sets no value for: " + ($missing -join ', ') + ". Add one line for each name (compare with .env.example) and start again. Do not delete .env or the database volume: the volume only opens with the password that file holds.")
}

# HTTP status of a local page, or 0 when nothing answers. A system proxy is never used.
function Get-PageStatus([string]$Path) {
    $request = [Net.WebRequest]::Create("$Url$Path")
    $request.Proxy = $null
    $request.Timeout = 10000
    $request.AllowAutoRedirect = $false
    $response = $null
    try { $response = $request.GetResponse() }
    catch {
        $failure = $_.Exception
        while ($failure -and -not ($failure -is [Net.WebException])) { $failure = $failure.InnerException }
        if ($failure) { $response = $failure.Response }
    }
    if (-not $response) { return 0 }
    $status = [int]$response.StatusCode
    $response.Close()
    return $status
}
