<#
.SYNOPSIS  Posts jobs and errors through the self-hosted n8n webhooks and checks the Postgres log.
#>
[CmdletBinding()]
param([string]$N8n = 'https://localhost:8443', [string]$App = 'http://127.0.0.1:8098')
. "$PSScriptRoot\common.ps1"
$evidence = Join-Path $script:ProjectRoot 'test-evidence'
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$lines = New-Object System.Collections.Generic.List[string]
function Add-Line([string]$Text) { $lines.Add($Text); Write-Host $Text }

$reset = Invoke-Http -Method POST -Url "$App/api/reset" -JsonBody @{} -TimeoutSec 20
Add-Line "reset HTTP $($reset.Code)"

function Invoke-Webhook([string]$Path, $Body) {
    $hit = $null
    for ($try = 1; $try -le 5; $try++) {
        $hit = Invoke-Http -Method POST -Url "$N8n/webhook/$Path" -JsonBody $Body -TimeoutSec 60 -Insecure
        if ($hit.Code -ne 0 -and $hit.Code -ne 404) { break }
        Start-Sleep -Seconds 3
    }
    return $hit
}

$passed = 0
$ok = Invoke-Webhook 'ops-job' @{ event_id = 'n8n-ok'; job_name = 'nightly-invoice'; scenario = 'ok'; source = 'n8n' }
$okPass = ($ok.Code -eq 200 -and $ok.Json.state -eq 'succeeded' -and [int]$ok.Json.attempt_count -eq 1 -and $ok.Json.alert.posted -eq $false -and $ok.Json.sheet.action -eq 'created')
if ($okPass) { $passed++ }
Add-Line ("  [" + $(if ($okPass) { 'PASS' } else { 'FAIL' }) + "] success  (HTTP $($ok.Code) $($ok.Ms) ms state=$($ok.Json.state) attempts=$($ok.Json.attempt_count) sheet=$($ok.Json.sheet.action))")

$transient = Invoke-Webhook 'ops-job' @{ event_id = 'n8n-transient'; job_name = 'webhook-replay'; scenario = 'transient'; source = 'n8n' }
$stored = Invoke-Http -Method GET -Url "$App/api/events/n8n-transient" -TimeoutSec 20
$trPass = ($transient.Code -eq 200 -and $transient.Json.state -eq 'succeeded' -and [int]$transient.Json.attempt_count -eq 3 -and $transient.Json.alert.destination -eq 'skipped' -and [int]$stored.Json.attempt_count -eq 3)
if ($trPass) { $passed++ }
Add-Line ("  [" + $(if ($trPass) { 'PASS' } else { 'FAIL' }) + "] transient recovers  (HTTP $($transient.Code) $($transient.Ms) ms attempts=$($transient.Json.attempt_count) stored=$($stored.Json.attempt_count))")

$dead = Invoke-Webhook 'ops-job' @{ event_id = 'n8n-dead'; job_name = 'bad-payload'; scenario = 'permanent'; source = 'n8n' }
$deadPass = ($dead.Code -eq 200 -and $dead.Json.state -eq 'dead' -and [int]$dead.Json.attempt_count -eq 1 -and $dead.Json.alert.posted -eq $true -and $dead.Json.alert.destination -eq 'mock')
if ($deadPass) { $passed++ }
Add-Line ("  [" + $(if ($deadPass) { 'PASS' } else { 'FAIL' }) + "] dead letter  (HTTP $($dead.Code) $($dead.Ms) ms alert=$($dead.Json.alert.destination) posted=$($dead.Json.alert.posted))")

$again = Invoke-Webhook 'ops-job' @{ event_id = 'n8n-dead'; job_name = 'bad-payload'; scenario = 'permanent'; source = 'n8n' }
$againPass = ($again.Code -eq 200 -and $again.Json.replayed -eq $true -and $again.Json.sheet.action -eq 'existing' -and $again.Json.alert.replayed -eq $true)
if ($againPass) { $passed++ }
Add-Line ("  [" + $(if ($againPass) { 'PASS' } else { 'FAIL' }) + "] replay keeps one alert  (HTTP $($again.Code) sheet=$($again.Json.sheet.action) alert_replayed=$($again.Json.alert.replayed))")

$invalid = Invoke-Webhook 'ops-job' @{ event_id = 'bad id'; job_name = 'x'; scenario = 'ok' }
$invalidPass = ($invalid.Code -eq 422 -and $invalid.Json.status -eq 'invalid')
if ($invalidPass) { $passed++ }
Add-Line ("  [" + $(if ($invalidPass) { 'PASS' } else { 'FAIL' }) + "] invalid job  (HTTP $($invalid.Code) $($invalid.Ms) ms)")

$critical = Invoke-Webhook 'ops-error' @{ event_id = 'n8n-critical'; job_name = 'billing-hook'; severity = 'critical'; message = 'payment provider returned 503'; source = 'n8n' }
$criticalPass = ($critical.Code -eq 200 -and $critical.Json.state -eq 'dead' -and $critical.Json.alert.posted -eq $true)
if ($criticalPass) { $passed++ }
Add-Line ("  [" + $(if ($criticalPass) { 'PASS' } else { 'FAIL' }) + "] external critical  (HTTP $($critical.Code) $($critical.Ms) ms alert=$($critical.Json.alert.destination))")

$warning = Invoke-Webhook 'ops-error' @{ event_id = 'n8n-warning'; job_name = 'disk-space'; severity = 'warning'; message = 'disk at 80 percent'; source = 'n8n' }
$warningPass = ($warning.Code -eq 200 -and $warning.Json.state -eq 'noted' -and $warning.Json.alert.destination -eq 'skipped')
if ($warningPass) { $passed++ }
Add-Line ("  [" + $(if ($warningPass) { 'PASS' } else { 'FAIL' }) + "] warning stays quiet  (HTTP $($warning.Code) $($warning.Ms) ms state=$($warning.Json.state))")

$total = 7
Add-Line "== RESULT: $passed/$total passed =="
[System.IO.File]::WriteAllText((Join-Path $evidence 'n8n-live.txt'), ($lines -join "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
if ($passed -ne $total) { exit 1 }
exit 0
