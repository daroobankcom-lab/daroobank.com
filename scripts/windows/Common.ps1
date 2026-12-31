# Shared by the Start, Status and Stop scripts. Works in Windows PowerShell 5.1 and PowerShell 7.
# Keep these files plain ASCII: Windows PowerShell reads a file without a BOM as ANSI.
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$EnvFile = Join-Path $Root '.env'
$Url = 'http://127.0.0.1:8000'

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
    $os = Get-DockerOutput version --format '{{.Server.Os}}'
    if ($LASTEXITCODE -ne 0 -or -not $os) {
        Stop-WithMessage 'Docker Desktop is not running. Start it, wait until it reports that the engine is running, then try again.'
    }
    if ("$os".Trim() -ne 'linux') {
        Stop-WithMessage 'Docker Desktop is set to Windows containers. Choose "Switch to Linux containers" in its tray menu.'
    }
    Get-DockerOutput compose version | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Stop-WithMessage '"docker compose" is not available. Update Docker Desktop.'
    }
}

function Assert-EnvFile {
    if (-not (Test-Path -LiteralPath $EnvFile)) {
        Stop-WithMessage 'There is no .env file, so DarooBank has not been started from this folder yet. Run Start-DarooBank.ps1 first.'
    }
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
