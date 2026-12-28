#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('standalone', 'attach')]
    [string]$Mode = 'standalone'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

function Get-RandomHex {
    param([int]$ByteLength = 16)
    $bytes = [byte[]]::new($ByteLength)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return ([System.BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}

Write-Information "[bootstrap] Project 13: n8n Docker & Kubernetes Status Monitor (mode=$Mode)" -InformationAction Continue

$EnvPath = Join-Path $RootDir '.env'
if (-not (Test-Path $EnvPath)) {
    Write-Information '[bootstrap] Generating .env with cryptographically random secrets...' -InformationAction Continue
    $envLines = @(
        'PROJECT_VERSION=1.0.0'
        'TZ=Asia/Manila'
        'POSTGRES_DB=dkmon'
        'POSTGRES_USER=dkmon_admin'
        "POSTGRES_PASSWORD=$(Get-RandomHex -ByteLength 20)"
        'GRAFANA_HOST_PORT=3005'
        'GRAFANA_ADMIN_USER=admin'
        "GRAFANA_ADMIN_PASSWORD=$(Get-RandomHex -ByteLength 16)"
        'CONTROL_UI_HOST_PORT=8103'
        "DKMON_HMAC_SECRET=$(Get-RandomHex -ByteLength 32)"
        "DKMON_API_TOKEN=$(Get-RandomHex -ByteLength 24)"
        "K8S_BEARER_TOKEN=$(Get-RandomHex -ByteLength 24)"
        'K8S_API_URL=http://dkmon-control-ui:8103/k8s'
        'K8S_NAMESPACE=production'
        'N8N_HOST_PORT=5683'
        "N8N_ENCRYPTION_KEY=$(Get-RandomHex -ByteLength 24)"
        'N8N_OWNER_EMAIL=admin@dkmon.local'
        "N8N_OWNER_PASSWORD=DkMon!$(Get-RandomHex -ByteLength 10)"
        'N8N_WEBHOOK_BASE=http://127.0.0.1:5683'
        'N8N_CONTAINER=dkmon-n8n'
        'MAX_AUTO_RESTARTS=3'
        'RESTART_WINDOW_MINUTES=10'
        'SAMPLE_RETENTION_DAYS=30'
    )
    Set-Content -Path $EnvPath -Value $envLines -Encoding utf8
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

if ($Mode -eq 'standalone') {
    & docker compose --profile standalone up -d --build
} else {
    & docker compose up -d --build
}

$uiPort = $EnvMap['CONTROL_UI_HOST_PORT']
$grafPort = $EnvMap['GRAFANA_HOST_PORT']
$n8nPort = $EnvMap['N8N_HOST_PORT']
$n8nContainer = if ($Mode -eq 'standalone') { $EnvMap['N8N_CONTAINER'] } else { 'n8n' }

Write-Information '[bootstrap] Waiting for Control UI, Grafana, and n8n...' -InformationAction Continue
for ($i = 0; $i -lt 45; $i++) {
    try {
        $r1 = Invoke-WebRequest -Uri "http://127.0.0.1:$uiPort/health" -TimeoutSec 3
        $r2 = Invoke-WebRequest -Uri "http://127.0.0.1:$grafPort/api/health" -TimeoutSec 3
        if ($r1.StatusCode -eq 200 -and $r2.StatusCode -eq 200) {
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}

if ($Mode -eq 'standalone') {
    for ($i = 0; $i -lt 45; $i++) {
        try {
            $r3 = Invoke-WebRequest -Uri "http://127.0.0.1:$n8nPort/healthz/readiness" -TimeoutSec 3
            if ($r3.StatusCode -eq 200) {
                break
            }
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    $ownerBody = @{
        email     = $EnvMap['N8N_OWNER_EMAIL']
        firstName = 'Jhaycee'
        lastName  = 'Acain'
        password  = $EnvMap['N8N_OWNER_PASSWORD']
    } | ConvertTo-Json -Compress
    try {
        Invoke-RestMethod -Uri "http://127.0.0.1:$n8nPort/rest/owner/setup" -Method Post -ContentType "application/json" -Body $ownerBody | Out-Null
    } catch {
        Write-Verbose 'Owner setup already completed.'
    }
}

$runtimeDir = Join-Path $RootDir '.runtime'
if (-not (Test-Path $runtimeDir)) {
    New-Item -ItemType Directory -Path $runtimeDir | Out-Null
}
$credFile = Join-Path $runtimeDir 'n8n-credentials.json'
$credPayload = @(
    @{
        id   = 'dkmon-pg-cred'
        name = 'DKMon Postgres'
        type = 'postgres'
        data = @{
            host     = 'dkmon-postgres'
            database = $EnvMap['POSTGRES_DB']
            user     = $EnvMap['POSTGRES_USER']
            password = $EnvMap['POSTGRES_PASSWORD']
            port     = 5432
            ssl      = 'disable'
        }
    }
) | ConvertTo-Json -Depth 5
Set-Content -Path $credFile -Value $credPayload -Encoding utf8

$targetCredPath = "${n8nContainer}:/tmp/dkmon-creds.json"
& docker cp $credFile $targetCredPath
& docker exec -u root $n8nContainer chown node "/tmp/dkmon-creds.json"
& docker exec -u node $n8nContainer n8n import:credentials --input=/tmp/dkmon-creds.json
& docker exec -u node $n8nContainer rm -f /tmp/dkmon-creds.json
Remove-Item -Path $credFile -Force

$wfFiles = @(
    'workflows/01-docker-k8s-status-monitor.json',
    'workflows/02-manual-restart-and-quarantine.json',
    'workflows/03-monitor-watchdog.json'
)
foreach ($wf in $wfFiles) {
    $base = Split-Path -Leaf $wf
    $targetWfPath = "${n8nContainer}:/tmp/$base"
    & docker cp $wf $targetWfPath
    & docker exec -u root $n8nContainer chown node "/tmp/$base"
    & docker exec -u node $n8nContainer n8n import:workflow --input="/tmp/$base"
    & docker exec -u node $n8nContainer rm -f "/tmp/$base"
}

foreach ($wfId in @('dkmon-wf-01', 'dkmon-wf-02', 'dkmon-wf-03')) {
    & docker exec -u node $n8nContainer n8n publish:workflow --id=$wfId 2>$null
}

& docker restart $n8nContainer | Out-Null
Write-Information "[bootstrap] Stack ready! Control UI: http://127.0.0.1:$uiPort | Grafana: http://127.0.0.1:$grafPort | n8n: http://127.0.0.1:$n8nPort" -InformationAction Continue
