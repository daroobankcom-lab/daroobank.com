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
    # Compose knows the health of each container; a page that answers is the final word, but the
    # health column says whether a slow answer is "still starting" or "nothing is there".
    # Only the database carries a health check in this stack (ADR 0237), so the application
    # prints its state alone rather than an empty health column.
    $services = @(Get-DockerOutput compose ps --all --format '{{.Service}}|{{.State}}|{{.Health}}' | Where-Object { "$_".Trim() -ne '' })
    if ($services.Count -gt 0) {
        Write-Host 'Services:'
        foreach ($line in $services) {
            $parts = ("$line".Trim() -split '\|') + @('', '', '')
            $shown = $parts[0] + ': ' + $parts[1]
            if ($parts[2].Trim() -ne '') { $shown = $shown + ' (' + $parts[2].Trim() + ')' }
            Write-Host "  $shown"
        }
    }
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
        if ($status) { $detail = "it answers with an error ($status)" }
        else {
            $running = @(Get-DockerOutput compose ps --status running --quiet web | Where-Object { "$_".Trim() -ne '' })
            if ($running.Count -gt 0) {
                # Normal for the first minute after a start: the container exists, the server is
                # not listening yet. Saying "not working" here sends the owner to repair a start
                # that is still in progress.
                $detail = 'the application container is running but does not answer yet, so it is probably still starting'
            }
            else { $detail = 'nothing answers' }
        }
        Stop-WithMessage "$Url is not working: $detail. Run Start-DarooBank.ps1."
    }
    Write-Host "DarooBank works, with its database: $Url" -ForegroundColor Green
}
finally { Pop-Location }
