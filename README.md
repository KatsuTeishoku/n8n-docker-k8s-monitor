# n8n Docker & Kubernetes Status Monitor (`v1.0.0`)

Self-hosted, least-privilege **Docker Engine + Kubernetes CoreV1** health monitor, circuit-breaker auto-remediation engine, HMAC-SHA256 alert sink, and Grafana observability stack powered by **n8n**.

## Highlights & Live Verified Results

| Metric | Measured Live Result |
| --- | --- |
| **Fleet Poll Benchmark** | **270 / 270 probes (100.0%)**, **99.41 probes/s**, E2E **p50 33.0 ms / p95 40.0 ms** |
| **Docker Socket Proxy API Latency** | **p50 10.0 ms / p95 14.0 ms** (least-privilege HAProxy) |
| **Kubernetes CoreV1 API Latency** | **p50 19.0 ms / p95 23.0 ms** (Bearer-authenticated) |
| **PostgreSQL Batch Insert Latency** | **p50 7.0 ms / p95 10.0 ms** |
| **Real Docker Crash & Auto-Restart** | `dkmon-worker-02`: `exited` -> `running/healthy` in **219 ms** API (**5,557.6 ms** full healthy) |
| **6-Class Fault Detection Matrix** | **6 / 6 (100.0% accuracy, 100% precision/recall)** across Docker + Kubernetes |
| **Circuit-Breaker Storm Guard** | **3 / 3** restarts in 10m window, **0** extra restarts, quarantined + WF-02 unquarantine verified |
| **Security & Least-Privilege Gates** | **8 / 8 PASS** (WF-02 401, HMAC 401, K8s Bearer 401, Proxy `/images/json`, `/exec/*/start`, `/volumes`, `/info` 403) |
| **Watchdog 503 Outage & Recovery** | Outage detected in **38.03 ms** (HTTP 503), recovery in **27.42 ms** (HTTP 200) |
| **Verification & Linting** | `verify.sh` **18/18**, `verify.ps1` **8/8**, `PSScriptAnalyzer` **0 findings**, Secret Scan **0 hits** |
| **Total Footprint & Cost** | **8 containers**, **813.91 MiB** total RAM, **₱0/mo** |

![n8n Workflow Architecture](docs/diagrams/n8n-dkmon-workflow.svg)

## Prerequisites

- **Docker Desktop** (Windows 11 WSL2) or **Docker Engine** (Linux) with Docker Compose v2.20+
- **PowerShell 7 (`pwsh`)** on Windows 11, or **Bash + `curl`** on Linux/macOS
- **Python 3.10+** with `requests` (only needed to run `scripts/benchmark.py`)
- ~2 GiB free RAM (measured 8-container footprint: **813.91 MiB**)

## Quick Start (Windows 11 + Docker Desktop + PowerShell 7)

```powershell
# 1. Start standalone stack (generates random secrets in .env, builds images, imports & publishes Workflows 01-03)
.\scripts\bootstrap.ps1 -Mode standalone

# 2. Verify all endpoints, auth gates, and workflows
.\scripts\verify.ps1

# Optional: attach to an existing Project 1 n8n container (https://localhost:8443)
.\scripts\bootstrap.ps1 -Mode attach
```

## Quick Start (Linux / macOS + Bash)

```bash
./scripts/bootstrap.sh standalone
./scripts/verify.sh
python3 scripts/benchmark.py
python3 scripts/security-checklist.py
python3 scripts/scan-secrets.py
```

## Local Interfaces (Strictly `127.0.0.1`-Bound)

- **Control UI, HMAC Alert Sink & K8s CoreV1 Simulator:** `http://127.0.0.1:8103`
- **Grafana Dashboard:** `http://127.0.0.1:3005/d/dkmon-status-overview`
- **Standalone n8n UI:** `http://127.0.0.1:5683`
- **PostgreSQL 16 & Docker Socket Proxy:** internal `dkmon_net` only (never host-exposed)

## Three n8n Workflows

1. `workflows/01-docker-k8s-status-monitor.json` — Scheduled (1 min) + `POST /webhook/dkmon-poll`. Polls Docker targets (`dkmon.managed=true`) and Kubernetes pods in parallel, writes normalized samples to PostgreSQL, enforces the 10-minute `MAX_AUTO_RESTARTS=3` circuit breaker, executes real Docker restarts and K8s pod recreations, and sends HMAC-SHA256 signed alerts.
2. `workflows/02-manual-restart-and-quarantine.json` — `POST /webhook/dkmon-action` guarded by timing-safe `X-DKMon-Token`. Supports `restart`, `unquarantine`, and `ack`.
3. `workflows/03-monitor-watchdog.json` — Scheduled (5 min) + `POST /webhook/dkmon-watchdog`. Checks Docker Socket Proxy `/_ping`, Kubernetes `/healthz`, Alert Sink `/health` (HTTP 503 outage detection), collector freshness, and 30-day sample retention.

## Documentation & Demo Artifacts

- **Formal 12-Page PDF Documentation:** `docs/n8n-Docker-K8s-Status-Monitor-Documentation.pdf`
- **Portfolio Demo Video & GIF:** `demo/demo.mp4` and `demo/demo.gif`
- **Live Screenshots:** `demo/screenshots/control-ui.png`, `grafana-dashboard.png`, `n8n-workflow.png`
- **Security Checklist:** `docs/SECURITY-CHECKLIST.md`
- **Troubleshooting & FAQ:** `docs/TROUBLESHOOTING.md`
- **Changelog:** `CHANGELOG.md`

## Honest Untested / Environment-Dependent Limitations

- **Kubernetes CoreV1 Simulator vs. Live Cluster:** Kubernetes pod fault classes (`CrashLoopBackOff`, `OOMKilled`, `ImagePullBackOff`, `Pending`) and `DELETE` pod recreation were verified against our in-stack FastAPI CoreV1 simulator rather than a live multi-node k3s/EKS/GKE cluster. Point `K8S_API_URL` and `K8S_BEARER_TOKEN` at a real cluster to monitor live pods without editing workflows.
- **Windows 11 Execution Environment:** `bootstrap.ps1` and `verify.ps1` passed `PSScriptAnalyzer` (0 findings) and `verify.ps1` passed 8/8 checks under PowerShell 7 on Linux; physical Windows 11 + Docker Desktop execution was not run on this Linux host.
- **Local HMAC Alert Sink:** Alert delivery was verified against the local FastAPI HMAC-SHA256 sink rather than external Slack/PagerDuty endpoints.
- **HAProxy ACL Note:** In `tecnativa/docker-socket-proxy:0.3.0` with `CONTAINERS=1, POST=1, EXEC=0`, `POST /exec/{id}/start` is blocked with HTTP 403 (preventing command execution), whereas `POST /containers/{id}/exec` matches the `/containers` prefix.

## License

MIT License — Copyright (c) 2026 Jhaycee Anthony P. Acain.
