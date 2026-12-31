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
    $query = 'psql -U $POSTGRES_USER -d $POSTGRES_DB -Atc ''SELECT pg_encoding_to_char(encoding) FROM pg_database WHERE datname = current_database()'''
    $encoding = @(Get-DockerOutput compose exec -T db sh -c $query | Where-Object { "$_".Trim() -ne '' })
    if ($LASTEXITCODE -eq 0 -and $encoding.Count -gt 0) {
        $name = "$($encoding[$encoding.Count - 1])".Trim()
        Write-Host "Database text encoding: $name"
        if ($name -ne 'UTF8') {
            Write-Host 'DarooBank needs UTF-8 for Persian text; docs/LOCAL_REVIEW.md explains the choices.' -ForegroundColor Yellow
        }
    }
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
