<#
.SYNOPSIS  Creates .env from .env.example when .env is missing. Does not overwrite an existing file.
#>
[CmdletBinding()]
param()
. "$PSScriptRoot\common.ps1"
Set-Location $script:ProjectRoot
$dest = Join-Path $script:ProjectRoot '.env'
$src = Join-Path $script:ProjectRoot '.env.example'
if (-not (Test-Path $src)) { Write-Error ".env.example is missing" }
if (Test-Path $dest) { Write-Host ".env already exists (left unchanged)"; exit 0 }
Copy-Item $src $dest
Write-Host "Wrote .env from .env.example"
Write-Host "Slack, Telegram, and Sheets are blank, so alerts and sheet rows stay in Postgres until you paste a free-account webhook."
exit 0
