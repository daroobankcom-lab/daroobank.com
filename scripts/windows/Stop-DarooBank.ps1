<#
.SYNOPSIS
Stops DarooBank and keeps the database, its volume and the .env file.
#>
. (Join-Path $PSScriptRoot 'Common.ps1')

Push-Location $Root
try {
    Assert-Docker
    Assert-EnvFile
    & docker compose stop
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'Docker could not stop the containers; the message above says why.' }
    # Say what was actually achieved rather than trusting the command: a container left running
    # is the one case where "stopped" would be wrong, and the owner would find it still on the port.
    $running = @(Get-DockerOutput compose ps --status running --quiet | Where-Object { "$_".Trim() -ne '' })
    if ($running.Count -gt 0) {
        Stop-WithMessage 'Docker reports containers that are still running. Try again; if it repeats, quit Docker Desktop and start it again. No data was removed.'
    }
    Write-Host 'DarooBank is stopped. All data is kept; Start-DarooBank.ps1 continues where it was.' -ForegroundColor Green
}
finally { Pop-Location }
