<#
.SYNOPSIS  Runs the in-container unit tests and the HTTP suite. Writes test-evidence/verify-output.txt.
#>
[CmdletBinding()]
param([string]$Base = 'http://127.0.0.1:8098')
. "$PSScriptRoot\common.ps1"
Set-Location $script:ProjectRoot
$evidence = Join-Path $script:ProjectRoot 'test-evidence'
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$transcript = Join-Path $evidence 'verify-output.txt'
$lines = New-Object System.Collections.Generic.List[string]
function Add-Line([string]$Text) { $lines.Add($Text); Write-Host $Text }

if ((Get-ContainerState 'ops-app') -notmatch 'running/healthy') { Write-Error "ops-app is not healthy. Run scripts\windows\start.ps1 first." }

function Invoke-QuietDocker {
    param([string]$Arguments)
    $outFile = [System.IO.Path]::GetTempFileName()
    cmd.exe /c "docker.exe $Arguments > `"$outFile`" 2>&1"
    $text = [System.IO.File]::ReadAllText($outFile)
    Remove-Item $outFile -Force -ErrorAction SilentlyContinue
    return $text
}

Add-Line '== unit tests inside ops-app =='
$unit = Invoke-QuietDocker 'exec ops-app python -m unittest discover -s /tests -v'
Add-Line $unit.TrimEnd()
$unitOk = $unit -match '(?m)^OK\s*$'
Add-Line ("unit tests: " + $(if ($unitOk) { 'PASS' } else { 'FAIL' }))

Add-Line '== HTTP suite =='
$http = Invoke-QuietDocker 'exec -e VERIFY_BASE=http://127.0.0.1:8098 ops-app python /app/verify_http.py'
Add-Line $http.TrimEnd()
$jsonLine = ($http -split "`n" | Where-Object { $_ -match '^VERIFY_JSON:' } | Select-Object -Last 1)
if ($jsonLine) {
    $json = $jsonLine.Substring($jsonLine.IndexOf(':') + 1)
    [System.IO.File]::WriteAllText((Join-Path $evidence 'verify-http.json'), $json, (New-Object System.Text.UTF8Encoding($false)))
}
$httpOk = $http -match 'RESULT: (\d+)/(\d+) passed, 0 failed'
Add-Line ("http suite: " + $(if ($httpOk) { 'PASS' } else { 'FAIL' }))

$hostHit = Invoke-Http -Method GET -Url "$Base/livez" -TimeoutSec 15
$hostOk = ($hostHit.Code -eq 200 -and $hostHit.Body -match '"status"')
Add-Line ("host port ${Base}/livez : HTTP $($hostHit.Code) " + $(if ($hostOk) { 'PASS' } else { 'FAIL' }))

$allOk = $unitOk -and $httpOk -and $hostOk
Add-Line ("== RESULT: " + $(if ($allOk) { 'PASS' } else { 'FAIL' }) + " ==")
[System.IO.File]::WriteAllText($transcript, ($lines -join "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
if (-not $allOk) { exit 1 }
exit 0
