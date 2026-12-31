<#
.SYNOPSIS
Runs the documented commands on Windows against real Linux containers, for CI.
.DESCRIPTION
Docker Desktop runs a Linux engine in WSL 2. Here the engine of an Ubuntu distribution takes
its place, so this uses the real docker.exe, Compose, Windows PowerShell 5.1 and Microsoft
Edge, but not Docker Desktop itself. It changes the machine: only for a throwaway runner.
#>
if ($env:CI -ne 'true') { throw 'This installs a Linux distribution and is meant for a throwaway CI machine.' }
$ErrorActionPreference = 'Continue'
$env:WSL_UTF8 = '1'
# A Windows user name, and so the path, can have a space and Persian letters.
$root = Join-Path ([IO.Path]::GetTempPath()) "Owner $([char]0x062F)$([char]0x0627)$([char]0x0631)$([char]0x0648)\daroobank.com"
& robocopy (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) $root /E /XD .git /NFL /NDL /NJH /NJS | Out-Null
$log = Join-Path ([IO.Path]::GetTempPath()) 'real-stack.log'
Set-Location $root
Set-Content $log ''

function Assert([bool]$Condition, [string]$What) {
    if (-not $Condition) {
        $detail = (Get-Content $log -Tail 30) -join "`n"
        Write-Host $detail
        Write-Host ("::error::Real stack on Windows failed: $What%0A" + $detail.Replace('%', '%25').Replace("`r", '').Replace("`n", '%0A'))
        exit 1
    }
    Write-Host "$((Get-Date).ToUniversalTime().ToString('HH:mm:ss')) ok: $What"
}

# cmd joins both output streams without the changes that Windows PowerShell makes to stderr.
function Run([string]$Command) {
    & cmd /c "$Command >> `"$log`" 2>&1"
    return $LASTEXITCODE
}
function Script([string]$Arguments) { Run "powershell -ExecutionPolicy Bypass -File .\scripts\windows\$Arguments" }
function Get-ProductCount {
    $code = 'from catalog.models import ProductPresentation as P; print(P.objects.count())'
    (& docker compose exec -T web python manage.py shell -v 0 -c $code | Select-Object -Last 1)
}

Assert ((Run 'wsl --install Ubuntu --no-launch') -eq 0) 'WSL 2 installs a Linux distribution'
Assert ((Run 'wsl -d Ubuntu -u root -- bash -c "apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq docker.io && (systemctl stop docker.socket docker.service || true)"') -eq 0) 'the distribution installs a Docker engine'
# WSL takes its own network from 172.16.0.0/12, where Docker's default networks also are.
# The distribution's own address, not localhost: the localhost relay of WSL closes a connection
# as soon as docker.exe has finished sending, and then the output of 'docker exec' is lost.
$address = (& wsl -d Ubuntu -- hostname -I).Trim().Split(' ')[0]
$engine = "-d Ubuntu -u root -- dockerd --tls=false -H tcp://${address}:2375 --bip 10.11.0.1/24 --default-address-pool base=10.12.0.0/16,size=24"
Start-Process wsl -ArgumentList $engine -WindowStyle Hidden -RedirectStandardError "$log.engine" -RedirectStandardOutput "$log.engine2"
$env:DOCKER_HOST = "tcp://${address}:2375"
for ($i = 0; $i -lt 60 -and (Run 'docker version --format {{.Server.Os}}/{{.Server.Version}}') -ne 0; $i++) { Start-Sleep -Seconds 1 }
if ($i -eq 60) { Add-Content $log (Get-Content "$log.engine" -Tail 15) }
Assert ($i -lt 60) 'docker.exe reaches the Linux engine'

$timer = [Diagnostics.Stopwatch]::StartNew()
Assert ((Script 'Start-DarooBank.ps1 -Demo') -eq 0) 'the documented start command works'
$seconds = [int]$timer.Elapsed.TotalSeconds
Assert ((& docker compose port web 8000) -eq '127.0.0.1:8000') 'the site listens on this computer only'
Assert ((Get-ProductCount) -eq '36') 'the demo products are there'
Assert ((Run 'npm ci --prefix tests/browser --ignore-scripts') -eq 0) 'browser packages install'
Assert ((Run 'node tests/browser/local_review.cjs') -eq 0) 'every page works over HTTP and in Microsoft Edge'
Assert ((Script 'Status-DarooBank.ps1') -eq 0) 'status reports a working site'
Assert ((Script 'Stop-DarooBank.ps1') -eq 0) 'the site stops'
Assert ((Script 'Status-DarooBank.ps1') -eq 1) 'status reports a stopped site'
$hash = (Get-FileHash .env).Hash
Assert ((Script 'Start-DarooBank.ps1') -eq 0) 'the site starts again'
Assert ((Get-FileHash .env).Hash -eq $hash -and (Get-ProductCount) -eq '36') 'the secrets and the data are the same'
Run 'docker compose down' | Out-Null
Assert ((Script 'Start-DarooBank.ps1 -SkipBuild') -eq 0 -and (Get-ProductCount) -eq '36') 'new containers open the existing volume'
$secrets = @(Get-Content .env | Where-Object { $_ -match '^(DAROOBANK_SECRET_KEY|POSTGRES_PASSWORD)=' } | ForEach-Object { $_.Split('=')[1] })
Assert ($secrets.Count -eq 2 -and -not (Select-String -Path $log -SimpleMatch $secrets -Quiet)) 'no secret was printed'

$versions = "Windows PowerShell $($PSVersionTable.PSVersion), docker.exe $(& docker version --format '{{.Client.Version}}'), Linux engine $(& docker version --format '{{.Server.Version}}'), Compose $(& docker compose version --short)"
Write-Host "::notice::Real stack on Windows passed, from a path with a space and Persian letters. First start $seconds s. $versions."
# This is the only place in the repository that removes a volume, and it exists because the
# runner is thrown away afterwards. Refuse to do it anywhere else: the checks so far only ever
# touch the copy under the temp folder, and CI is the only caller.
$copy = (Get-Location).Path
if ($env:CI -ne 'true' -or -not $copy.StartsWith([IO.Path]::GetTempPath(), [StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to remove volumes: this is not a throwaway CI copy under $([IO.Path]::GetTempPath())."
}
Run 'docker compose down -v' | Out-Null
Remove-Item .env
exit 0
