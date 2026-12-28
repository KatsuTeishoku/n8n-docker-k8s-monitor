# Changelog

All notable changes to **n8n Docker & Kubernetes Status Monitor** are documented in this file.

## [1.0.0] - 2026-12-21

### Fixed (2026-12-23)
- `bootstrap.sh` and `bootstrap.ps1` now wait for `/healthz/readiness`, so the import and owner setup no longer race the first n8n database migration.
- Both scripts now give the copied files to the `node` user, so the cleanup inside the container also works on Windows.
- Added `.gitattributes` so Windows clones keep LF line endings in the shell scripts.
- The `bootstrap.ps1` changes are syntax-checked only, because PowerShell 7 is not installed on this PC.

### Verified on Windows 11 (2026-12-23)
- `verify.sh` passed 18/18 from a fresh standalone setup (n8n 3.5.8, Docker Desktop, mock data): `benchmarks/verify-windows-standalone-2026-12-23-0102.txt`.

### Added
- 8-container Docker Compose stack on isolated `dkmon_net` with strict `127.0.0.1` host port bindings (`3005`, `8103`, `5683`).
- Least-privilege Docker Socket Proxy (`tecnativa/docker-socket-proxy:0.3.0`, internal-only, `CONTAINERS=1, POST=1, EXEC=0, IMAGES=0, VOLUMES=0, NETWORKS=0, BUILD=0, SYSTEM=0, SWARM=0, SECRETS=0`).
- Three real monitored Docker target containers (`dkmon-web-01`, `dkmon-worker-02`, `dkmon-cache-03`) with `dkmon.managed=true`, `restart: "no"`, real Docker `HEALTHCHECK`, and controllable fault endpoints.
- FastAPI Control UI, HMAC-SHA256 Alert Sink, and Bearer-authenticated Kubernetes CoreV1 API Simulator (`k8s-checkout-api`, `k8s-payments-worker`, `k8s-search-indexer`).
- PostgreSQL 16 normalized schema (`workload_health_samples`, `workload_state`, `restart_audit_log`, `alert_events`, `watchdog_runs`).
- Three n8n workflows (`01-docker-k8s-status-monitor`, `02-manual-restart-and-quarantine`, `03-monitor-watchdog`) with sliding 10-minute circuit breaker (`MAX_AUTO_RESTARTS=3`).
- Provisioned Grafana OSS 13.0.2 dashboard (`dkmon-status-overview`).
- Cross-platform Bash and PowerShell 7 scripts (`bootstrap`, `verify`, `benchmark`, `security-checklist`, `scan-secrets`) passing `PSScriptAnalyzer` with 0 findings.
- Live quantified benchmarks (270/270 probes, 6/6 fault classes, real Docker crash recovery, circuit-breaker test, 8/8 security gates, Watchdog 503 outage/recovery).
- Playwright portfolio demo (`demo/demo.mp4`, `demo/demo.gif`, 3 live 1280x720 screenshots) and formal 12-page monochrome PDF documentation with embedded SVG workflow diagram.
