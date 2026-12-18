# Shared helpers for the Windows scripts (Windows PowerShell 5.1 and PowerShell 7+).
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$script:ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (Get-Command 'curl.exe' -CommandType Application -ErrorAction SilentlyContinue) { $script:Curl = 'curl.exe' } else { $script:Curl = 'curl' }

function Invoke-Docker {
    # $args (not a param() block) so -d / --build are not parsed as PowerShell switches.
    & docker.exe @args
    if ($null -ne $LASTEXITCODE) { $script:LASTEXITCODE = $LASTEXITCODE }
}

function Get-ContainerState {
    param([string]$Name)
    $s = Invoke-Docker inspect -f '{{.State.Status}}/{{if .State.Health}}{{.State.Health.Status}}{{end}}' $Name 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $s) { return 'missing' }
    return "$s".Trim()
}

function Invoke-Http {
    param(
        [string]$Method = 'GET', [string]$Url, $JsonBody = $null,
        [hashtable]$Headers = @{}, [int]$TimeoutSec = 60, [switch]$Insecure
    )
    $bodyFile = [System.IO.Path]::GetTempFileName()
    $reqFile = $null
    $a = @('-s', '-o', $bodyFile, '-w', '%{http_code}', '-m', "$TimeoutSec", '-X', $Method)
    if ($Insecure) { $a += '-k' }
    foreach ($k in $Headers.Keys) { $a += @('-H', "$($k): $($Headers[$k])") }
    if ($null -ne $JsonBody) {
        $reqFile = [System.IO.Path]::GetTempFileName()
        $json = $JsonBody
        if ($JsonBody -isnot [string]) { $json = $JsonBody | ConvertTo-Json -Depth 8 -Compress }
        [System.IO.File]::WriteAllText($reqFile, $json, (New-Object System.Text.UTF8Encoding($false)))
        $a += @('-H', 'Content-Type: application/json', '--data-binary', "@$reqFile")
    }
    $a += $Url
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $code = & $script:Curl @a
    $sw.Stop()
    $body = [System.IO.File]::ReadAllText($bodyFile)
    Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue
    if ($reqFile) { Remove-Item $reqFile -Force -ErrorAction SilentlyContinue }
    $obj = $null
    try { if ($body) { $obj = $body | ConvertFrom-Json } } catch { $obj = $null }
    $c = 0; [void][int]::TryParse("$code", [ref]$c)
    return [pscustomobject]@{ Code = $c; Body = $body; Json = $obj; Ms = [math]::Round($sw.Elapsed.TotalMilliseconds, 1) }
}

function Write-Step { param([string]$Text) Write-Host "`n== $Text" }
