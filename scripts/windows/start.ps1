<#
.SYNOPSIS  Builds and starts the ops monitor. Waits until ops-app is healthy.
#>
[CmdletBinding()]
param([int]$TimeoutMinutes = 10)
. "$PSScriptRoot\common.ps1"
Set-Location $script:ProjectRoot
if (-not (Test-Path (Join-Path $script:ProjectRoot '.env'))) { & "$PSScriptRoot\setup.ps1" }
Write-Step "docker compose up"
& docker.exe compose up -d --build
if ($LASTEXITCODE -ne 0) { Write-Error "docker compose up failed" }
$deadline = (Get-Date).AddMinutes($TimeoutMinutes)
do {
    Start-Sleep -Seconds 4
    $state = Get-ContainerState 'ops-app'
    Write-Host "ops-app: $state"
    if ($state -match 'running/healthy') {
        Write-Host "Open http://localhost:8098"
        exit 0
    }
} while ((Get-Date) -lt $deadline)
Write-Error "ops-app did not become healthy (last state: $state). See: docker compose logs ops-app"
