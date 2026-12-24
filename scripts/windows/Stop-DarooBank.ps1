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
    Write-Host 'DarooBank is stopped. All data is kept; Start-DarooBank.ps1 continues where it was.' -ForegroundColor Green
}
finally { Pop-Location }
