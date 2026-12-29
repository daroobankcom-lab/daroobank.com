<#
.SYNOPSIS
Shows whether DarooBank runs and answers, and its latest log lines. Changes nothing.
.PARAMETER Lines
How many log lines to show for each container.
#>
param([int]$Lines = 30)
. (Join-Path $PSScriptRoot 'Common.ps1')

Push-Location $Root
try {
    Assert-Docker
    Assert-EnvFile
    & docker compose ps --all
    Write-Host ''
    & docker compose logs --no-color --tail $Lines
    Write-Host ''
    $status = Get-PageStatus '/prices/'
    if ($status -ne 200) {
        $detail = if ($status) { "it answers with an error ($status)" } else { 'nothing answers' }
        Stop-WithMessage "$Url is not working: $detail. Run Start-DarooBank.ps1."
    }
    Write-Host "DarooBank works, with its database: $Url" -ForegroundColor Green
}
finally { Pop-Location }
