<#
.SYNOPSIS  Imports the ops-monitor workflow into self-hosted n8n and publishes it.
           Re-running overwrites workflow id opsmon000000001 only.
#>
[CmdletBinding()]
param([string]$N8nContainer = 'n8n', [switch]$NoPublish)
. "$PSScriptRoot\common.ps1"
$id = 'opsmon000000001'
$file = 'ops-monitor-n8n-workflow.json'
$src = Join-Path (Join-Path $script:ProjectRoot 'workflows') $file
if (-not (Test-Path $src)) { Write-Error "Missing $src" }
Invoke-Docker cp $src "${N8nContainer}:/tmp/$file"
if ($LASTEXITCODE -ne 0) { Write-Error 'docker cp failed' }
$imported = Invoke-Docker exec $N8nContainer n8n import:workflow "--input=/tmp/$file" 2>&1 | Out-String
if ($imported -notmatch 'Successfully imported') { Write-Error "Import failed: $imported" }
Write-Host "[OK] imported $file (id $id)"
if (-not $NoPublish) {
    $published = Invoke-Docker exec $N8nContainer n8n publish:workflow "--id=$id" 2>&1 | Out-String
    if ($published -notmatch 'Publishing workflow|published') { Write-Error "Publish failed: $published" }
    Write-Host "[OK] published $id"
    Write-Host $published.Trim()
}
Write-Host 'Webhooks: https://localhost:8443/webhook/ops-job and https://localhost:8443/webhook/ops-error'
exit 0
