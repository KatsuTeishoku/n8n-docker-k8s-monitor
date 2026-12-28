#Requires -Version 7.0
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $PSScriptRoot
$EnvPath = Join-Path $RootDir '.env'
if (-not (Test-Path $EnvPath)) {
    throw "Missing .env at $EnvPath. Run scripts/bootstrap.ps1 first."
}

$EnvMap = @{}
foreach ($line in Get-Content -Path $EnvPath) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith('#') -or -not $trimmed.Contains('=')) {
        continue
    }
    $parts = $trimmed.Split('=', 2)
    $EnvMap[$parts[0].Trim()] = $parts[1].Trim()
}

$uiPort = $EnvMap['CONTROL_UI_HOST_PORT']
$grafPort = $EnvMap['GRAFANA_HOST_PORT']
$n8nPort = $EnvMap['N8N_HOST_PORT']
$apiToken = $EnvMap['DKMON_API_TOKEN']
$k8sToken = $EnvMap['K8S_BEARER_TOKEN']

$passed = 0
$failed = 0

function Test-Check {
    param(
        [string]$Name,
        [scriptblock]$Action
    )
    try {
        $ok = & $Action
        if ($ok) {
            Write-Information "  [PASS] $Name" -InformationAction Continue
            $script:passed++
        } else {
            Write-Information "  [FAIL] $Name" -InformationAction Continue
            $script:failed++
        }
    } catch {
        Write-Information "  [FAIL] $Name ($($_.Exception.Message))" -InformationAction Continue
        $script:failed++
    }
}

Write-Information '[verify.ps1] Running PowerShell 7 cross-platform verification...' -InformationAction Continue

Test-Check -Name 'Control UI /health returns HTTP 200' -Action {
    (Invoke-WebRequest -Uri "http://127.0.0.1:$uiPort/health" -TimeoutSec 5).StatusCode -eq 200
}

Test-Check -Name 'Grafana /api/health returns HTTP 200' -Action {
    (Invoke-WebRequest -Uri "http://127.0.0.1:$grafPort/api/health" -TimeoutSec 5).StatusCode -eq 200
}

Test-Check -Name 'n8n /healthz returns HTTP 200' -Action {
    (Invoke-WebRequest -Uri "http://127.0.0.1:$n8nPort/healthz" -TimeoutSec 5).StatusCode -eq 200
}

Test-Check -Name 'K8s CoreV1 API enforces Bearer auth (401 without, 200 with)' -Action {
    $c1 = (Invoke-WebRequest -Uri "http://127.0.0.1:$uiPort/k8s/api/v1/namespaces/production/pods" -SkipHttpErrorCheck -TimeoutSec 5).StatusCode
    $c2 = (Invoke-WebRequest -Uri "http://127.0.0.1:$uiPort/k8s/api/v1/namespaces/production/pods" -Headers @{ Authorization = "Bearer $k8sToken" } -TimeoutSec 5).StatusCode
    ($c1 -eq 401) -and ($c2 -eq 200)
}

Test-Check -Name 'HMAC Alert Sink rejects invalid signature (401)' -Action {
    $c = (Invoke-WebRequest -Uri "http://127.0.0.1:$uiPort/api/alerts" -Method Post -ContentType "application/json" -Headers @{ "X-DKMon-Signature" = "sha256=deadbeef" } -Body '{"workload_name":"test"}' -SkipHttpErrorCheck -TimeoutSec 5).StatusCode
    $c -eq 401
}

Test-Check -Name 'Workflow 01 polls 6 workloads (3 Docker + 3 K8s)' -Action {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:$n8nPort/webhook/dkmon-poll" -Method Post -ContentType "application/json" -Body '{"source":"verify-ps1"}' -TimeoutSec 15
    ($r.ok -eq $true) -and ($r.workloads_polled -eq 6)
}

Test-Check -Name 'Workflow 02 enforces X-DKMon-Token (401 bad, 200 valid)' -Action {
    $badBody = '{"action":"ack","platform":"docker","workload_name":"dkmon-web-01"}'
    $c1 = (Invoke-WebRequest -Uri "http://127.0.0.1:$n8nPort/webhook/dkmon-action" -Method Post -ContentType "application/json" -Headers @{ "X-DKMon-Token" = "invalid" } -Body $badBody -SkipHttpErrorCheck -TimeoutSec 10).StatusCode
    $c2 = (Invoke-WebRequest -Uri "http://127.0.0.1:$n8nPort/webhook/dkmon-action" -Method Post -ContentType "application/json" -Headers @{ "X-DKMon-Token" = $apiToken } -Body $badBody -TimeoutSec 10).StatusCode
    ($c1 -eq 401) -and ($c2 -eq 200)
}

Test-Check -Name 'Workflow 03 watchdog reports overall_status=ok' -Action {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:$n8nPort/webhook/dkmon-watchdog" -Method Post -ContentType "application/json" -Body '{}' -TimeoutSec 10
    $r.overall_status -eq 'ok'
}

Write-Information "[verify.ps1] Result: $passed passed, $failed failed" -InformationAction Continue
if ($failed -gt 0) {
    exit 1
}
