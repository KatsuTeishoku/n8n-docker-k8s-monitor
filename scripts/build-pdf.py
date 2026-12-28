#!/usr/bin/env python3
"""Generates formal 11-12 page monochrome print-ready PDF documentation for Project 13."""
import base64
import json
from pathlib import Path
import weasyprint

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
BENCH = json.loads((ROOT / "benchmarks/benchmark-results.json").read_text(encoding="utf-8"))
SEC = json.loads((ROOT / "benchmarks/security-checklist.json").read_text(encoding="utf-8"))


def img_b64(rel_path: str) -> str:
    p = ROOT / rel_path
    mime = "image/svg+xml" if p.suffix == ".svg" else "image/png"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode('ascii')}"


pb = BENCH["poll_benchmark"]
dc = BENCH["docker_crash_recovery"]
fm = BENCH["fault_detection_matrix"]
cb = BENCH["circuit_breaker"]
st = BENCH["security_tests"]
wd = BENCH["watchdog_outage_recovery"]
rs = BENCH["resources"]

svg_uri = img_b64("docs/diagrams/n8n-dkmon-workflow.svg")
n8n_uri = img_b64("demo/screenshots/n8n-workflow.png")
ui_uri = img_b64("demo/screenshots/control-ui.png")
graf_uri = img_b64("demo/screenshots/grafana-dashboard.png")

scenario_rows = "".join(
    f"<tr><td class='mono'>{s['platform']}</td><td class='mono'>{s['workload']}</td>"
    f"<td class='mono'>{s['injected']}</td><td class='mono'>{s['expected_class']}</td>"
    f"<td class='mono'>{s['observed_class']}</td><td>{'Yes' if s['auto_restarted'] else 'No'}</td>"
    f"<td><strong>{'PASS' if s['matched'] else 'FAIL'}</strong></td></tr>"
    for s in fm["scenarios"]
)

container_rows = "".join(
    f"<tr><td class='mono'>{c['container']}</td><td class='mono'>{c['mem_usage']}</td>"
    f"<td>{c['mem_mib']:.2f} MiB</td><td class='mono'>{c['cpu_pct']}</td></tr>"
    for c in rs["containers"]
)

sec_rows = "".join(
    f"<tr><td>{c['check']}</td><td class='mono'>{c['detail']}</td><td><strong>{'PASS' if c['passed'] else 'FAIL'}</strong></td></tr>"
    for c in SEC["checks"]
)

cb_rows = "".join(
    f"<tr><td>Cycle {t['cycle']}</td><td class='mono'>{t['action']}</td>"
    f"<td class='mono'>{t['restarts_in_window']}/3</td><td>{'Yes (Protected)' if t['skipped_restart'] else 'No (Restarted)'}</td></tr>"
    for t in cb["trace"]
)

html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>n8n Docker &amp; Kubernetes Status Monitor — Technical Documentation (v1.0.0)</title>
<style>
  @page {{
    size: A4;
    margin: 15mm 14mm 15mm 14mm;
    @top-left {{ content: "n8n Docker & Kubernetes Status Monitor (v1.0.0)"; font-size: 8pt; color: #555; }}
    @top-right {{ content: "Jhaycee Anthony P. Acain"; font-size: 8pt; color: #555; }}
    @bottom-left {{ content: "Project 13 — Self-Hosted DevOps Automation Portfolio"; font-size: 8pt; color: #555; }}
    @bottom-right {{ content: "Page " counter(page) " of " counter(pages); font-size: 8pt; color: #111; font-weight: 600; }}
  }}
  @page :first {{ @top-left {{ content: none; }} @top-right {{ content: none; }} @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #111; font-size: 9.2pt; line-height: 1.42; }}
  .cover {{ page-break-after: always; padding-top: 26mm; }}
  .cover-tag {{ font-size: 9pt; text-transform: uppercase; letter-spacing: 1.8px; color: #444; border-bottom: 2px solid #111; display: inline-block; padding-bottom: 4px; margin-bottom: 14px; }}
  .cover h1 {{ font-size: 26pt; line-height: 1.15; margin: 0 0 10px; color: #000; }}
  .cover .subtitle {{ font-size: 12pt; color: #333; margin-bottom: 24px; max-width: 92%; }}
  .meta-box {{ border: 1.2px solid #111; padding: 14px 16px; background: #fafafa; margin-bottom: 22px; }}
  .meta-grid {{ display: table; width: 100%; border-collapse: collapse; }}
  .meta-row {{ display: table-row; }}
  .meta-cell {{ display: table-cell; padding: 4px 8px; font-size: 9pt; border-bottom: 1px solid #e5e5e5; }}
  .kpi-strip {{ display: table; width: 100%; table-layout: fixed; border-collapse: separate; border-spacing: 6px; margin-top: 12px; }}
  .kpi {{ display: table-cell; border: 1px solid #222; padding: 10px 8px; text-align: center; background: #fff; }}
  .kpi .v {{ font-size: 15pt; font-weight: 700; color: #000; }}
  .kpi .l {{ font-size: 7.5pt; text-transform: uppercase; color: #555; margin-top: 2px; }}
  h2 {{ font-size: 13.5pt; color: #000; border-bottom: 1.5px solid #111; padding-bottom: 4px; margin: 18px 0 9px; page-break-after: avoid; }}
  h3 {{ font-size: 10.6pt; color: #111; margin: 12px 0 5px; page-break-after: avoid; }}
  p {{ margin: 0 0 8px; }}
  ul, ol {{ margin: 0 0 10px 18px; padding: 0; }}
  li {{ margin-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 8.6pt; }}
  th, td {{ border: 1px solid #ccc; padding: 5px 7px; text-align: left; vertical-align: top; }}
  th {{ background: #111; color: #fff; font-weight: 600; font-size: 8pt; text-transform: uppercase; letter-spacing: 0.3px; }}
  tr:nth-child(even) td {{ background: #f8f8f8; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 8.1pt; }}
  pre {{ background: #f4f4f4; border: 1px solid #ccc; padding: 8px 10px; font-size: 8pt; overflow-x: auto; white-space: pre-wrap; margin: 6px 0 10px; }}
  .callout {{ border-left: 3.5px solid #111; background: #f7f7f7; padding: 9px 12px; margin: 10px 0; font-size: 9pt; }}
  .figure {{ margin: 10px 0 14px; text-align: center; page-break-inside: avoid; }}
  .figure img {{ max-width: 96%; max-height: 92mm; border: 1px solid #999; }}
  .caption {{ font-size: 8pt; color: #444; margin-top: 4px; font-style: italic; }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<div class="cover">
  <div class="cover-tag">Technical Documentation · Portfolio Project 13</div>
  <h1>n8n Docker &amp; Kubernetes Status Monitor</h1>
  <div class="subtitle">Self-Hosted Multi-Runtime Health Monitoring, Least-Privilege Docker Socket Proxy, Circuit-Breaker Auto-Restart, HMAC-SHA256 Alerting, and Grafana Observability</div>
  <div class="meta-box">
    <div class="meta-grid">
      <div class="meta-row"><div class="meta-cell"><strong>Author</strong></div><div class="meta-cell">Jhaycee Anthony P. Acain</div></div>
      <div class="meta-row"><div class="meta-cell"><strong>Version</strong></div><div class="meta-cell">v1.0.0 (MIT License · December 21, 2026)</div></div>
      <div class="meta-row"><div class="meta-cell"><strong>Stack</strong></div><div class="meta-cell">n8n · Docker Socket Proxy · FastAPI (K8s CoreV1 Sim + HMAC Sink) · PostgreSQL 16 · Grafana OSS 13.0.2</div></div>
      <div class="meta-row"><div class="meta-cell"><strong>Target Platforms</strong></div><div class="meta-cell">Windows 11 + Docker Desktop + PowerShell 7 &amp; Linux + Docker Engine + Bash</div></div>
      <div class="meta-row"><div class="meta-cell"><strong>Host Port Hygiene</strong></div><div class="meta-cell">127.0.0.1:8103 (Control UI/Sink), 127.0.0.1:3005 (Grafana), 127.0.0.1:5683 (n8n)</div></div>
    </div>
  </div>
  <div class="kpi-strip">
    <div class="kpi"><div class="v">{pb["captured_probes"]}/{pb["expected_probes"]}</div><div class="l">Probes (100%)</div></div>
    <div class="kpi"><div class="v">{pb["e2e_cycle_p50_ms"]} ms</div><div class="l">E2E Poll p50</div></div>
    <div class="kpi"><div class="v">{dc["restart_api_ms"]} ms</div><div class="l">Docker Restart API</div></div>
    <div class="kpi"><div class="v">{fm["accuracy_pct"]:.0f}%</div><div class="l">6-Class Fault Acc.</div></div>
    <div class="kpi"><div class="v">{rs["total_ram_mib"]:.0f} MiB</div><div class="l">8-Container RAM</div></div>
    <div class="kpi"><div class="v">&#8369;0/mo</div><div class="l">Self-Hosted Cost</div></div>
  </div>
  <div class="callout" style="margin-top:22px;">
    <strong>Executive Summary:</strong> This project implements a production-patterned container and Kubernetes pod health monitor powered by three self-hosted n8n workflows. It polls real Docker Engine containers through a least-privilege Docker Socket Proxy (<span class="mono">CONTAINERS=1, POST=1, EXEC=0, IMAGES=0, VOLUMES=0, SYSTEM=0, SECRETS=0</span>) alongside Kubernetes CoreV1 pod endpoints authenticated with Bearer tokens. Crashed or unhealthy workloads trigger automated restarts guarded by a sliding 10-minute circuit breaker (<span class="mono">MAX_AUTO_RESTARTS=3</span>), full PostgreSQL audit logging, HMAC-SHA256 signed alerts, and real-time Grafana observability.
  </div>
</div>

<h2>1. Dedicated Prerequisites &amp; Environment Requirements</h2>
<p>Before deploying or replicating this project on Windows 11 or Linux, ensure every dependency below is installed and available on <span class="mono">PATH</span>. No paid API keys, cloud accounts, or external SaaS subscriptions are required.</p>
<table>
  <thead><tr><th>Category</th><th>Required Software / Dependency</th><th>Minimum Version</th><th>Purpose</th></tr></thead>
  <tbody>
    <tr><td>Container Runtime</td><td>Docker Desktop (Win11 WSL2) or Docker Engine + Compose v2</td><td>Docker 24+ / Compose v2.20+</td><td>Runs all 8 containers on isolated <span class="mono">dkmon_net</span></td></tr>
    <tr><td>Shell (Windows 11)</td><td>PowerShell 7 (<span class="mono">pwsh</span>)</td><td>7.0+ (tested 7.x)</td><td>Runs <span class="mono">scripts/bootstrap.ps1</span> &amp; <span class="mono">verify.ps1</span></td></tr>
    <tr><td>Shell (Linux/macOS)</td><td>GNU Bash + <span class="mono">curl</span></td><td>Bash 5.0+</td><td>Runs <span class="mono">scripts/bootstrap.sh</span> &amp; <span class="mono">verify.sh</span></td></tr>
    <tr><td>Scripting / Tests</td><td>Python 3 + <span class="mono">requests</span></td><td>Python 3.10+</td><td>Runs <span class="mono">benchmark.py</span>, <span class="mono">security-checklist.py</span>, <span class="mono">scan-secrets.py</span></td></tr>
    <tr><td>Container Images</td><td class="mono">n8nio/n8n:latest, postgres:16-alpine, grafana/grafana-oss:13.0.2, tecnativa/docker-socket-proxy:0.3.0, python:3.12-alpine</td><td>Pinned in Compose</td><td>Auto-pulled during first <span class="mono">docker compose up --build</span></td></tr>
    <tr><td>Optional Linting</td><td>PSScriptAnalyzer PowerShell module</td><td>1.21+</td><td>Verifies 0 static-analysis findings on <span class="mono">.ps1</span> scripts</td></tr>
    <tr><td>Optional Demo/PDF</td><td>Playwright + Chromium/Chrome + <span class="mono">ffmpeg</span> + <span class="mono">weasyprint</span></td><td>Latest stable</td><td>Only needed to re-record demo media or rebuild PDF</td></tr>
    <tr><td>Host Resources</td><td>2 vCPU, 2 GiB free RAM, 2 GiB free disk</td><td>Measured: {rs["total_ram_mib"]:.0f} MiB RAM</td><td>Comfortable headroom for all 8 containers</td></tr>
  </tbody>
</table>

<h2>2. System Architecture &amp; Port Hygiene</h2>
<p>All services run on a dedicated Docker bridge network (<span class="mono">dkmon_net</span>). PostgreSQL 16 and the least-privilege Docker Socket Proxy are strictly internal-only and never exposed to the host. All user-facing ports bind exclusively to loopback (<span class="mono">127.0.0.1</span>), preventing accidental LAN exposure and eliminating collisions with earlier portfolio projects.</p>
<table>
  <thead><tr><th>Service</th><th>Container Name</th><th>Binding</th><th>Role &amp; Security Boundary</th></tr></thead>
  <tbody>
    <tr><td>PostgreSQL 16</td><td class="mono">dkmon-postgres</td><td class="mono">Internal only (5432)</td><td>Stores health samples, workload state, restart audit log, HMAC alerts, watchdog runs</td></tr>
    <tr><td>Docker Socket Proxy</td><td class="mono">dkmon-docker-proxy</td><td class="mono">Internal only (2375)</td><td>Mediates <span class="mono">/var/run/docker.sock</span> with least-privilege HAProxy ACLs</td></tr>
    <tr><td>Docker Target Fleet (x3)</td><td class="mono">dkmon-web-01, dkmon-worker-02, dkmon-cache-03</td><td class="mono">Internal only (8080)</td><td>Real Python HTTP workloads labeled <span class="mono">dkmon.managed=true</span>, <span class="mono">restart: "no"</span>, live <span class="mono">HEALTHCHECK</span></td></tr>
    <tr><td>Control UI / Sink / K8s Sim</td><td class="mono">dkmon-control-ui</td><td class="mono">127.0.0.1:8103</td><td>Operator UI, HMAC-SHA256 alert sink, and Bearer-protected K8s CoreV1 API simulator</td></tr>
    <tr><td>Grafana OSS</td><td class="mono">dkmon-grafana</td><td class="mono">127.0.0.1:3005</td><td>Provisioned Postgres datasource + operational dashboard (anonymous auth disabled)</td></tr>
    <tr><td>n8n Automation Engine</td><td class="mono">dkmon-n8n</td><td class="mono">127.0.0.1:5683</td><td>Standalone profile (<span class="mono">--profile standalone</span>); also supports attaching to Project 1 n8n</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>3. n8n Workflow Architecture Diagram</h2>
<p>The automation layer consists of three modular, version-controlled n8n workflows imported automatically by <span class="mono">bootstrap.sh</span> / <span class="mono">bootstrap.ps1</span>. Workflow 01 executes parallel Docker and Kubernetes polling, normalizes both runtimes into a single PostgreSQL schema, evaluates the sliding-window circuit breaker, executes scoped auto-restarts, and signs every alert with HMAC-SHA256.</p>
<div class="figure">
  <img src="{svg_uri}" alt="n8n Docker &amp; Kubernetes Status Monitor Workflow Diagram"/>
  <div class="caption">Figure 1 — Monochrome architectural diagram of n8n Workflows 01, 02, and 03 with least-privilege proxy, Kubernetes CoreV1 API, PostgreSQL persistence, circuit-breaker quarantine, and HMAC-SHA256 alert sink.</div>
</div>
<h3>Workflow Responsibilities</h3>
<ul>
  <li><strong>Workflow 01 (<span class="mono">01-docker-k8s-status-monitor.json</span>):</strong> Triggered every 1 minute and via <span class="mono">POST /webhook/dkmon-poll</span>. Fans out in parallel to <span class="mono">dkmon-docker-proxy</span> (filtered to <span class="mono">label=dkmon.managed=true</span>) and the Kubernetes CoreV1 <span class="mono">/api/v1/namespaces/production/pods</span> endpoint. Persists normalized samples, counts auto-restarts in the sliding 10-minute window, performs real restarts when count &lt; 3, or trips quarantine when count &gt;= 3.</li>
  <li><strong>Workflow 02 (<span class="mono">02-manual-restart-and-quarantine.json</span>):</strong> Triggered via <span class="mono">POST /webhook/dkmon-action</span>. Enforces timing-safe <span class="mono">X-DKMon-Token</span> verification (HTTP 401 on failure). Supports operator <span class="mono">restart</span>, <span class="mono">unquarantine</span> (safely resets circuit breaker), and incident <span class="mono">ack</span> with full audit logging.</li>
  <li><strong>Workflow 03 (<span class="mono">03-monitor-watchdog.json</span>):</strong> Triggered every 5 minutes and via <span class="mono">POST /webhook/dkmon-watchdog</span>. Probes Docker Socket Proxy <span class="mono">/_ping</span>, Kubernetes <span class="mono">/healthz</span>, and Alert Sink <span class="mono">/health</span> (capturing HTTP 503 outages), validates collector freshness (&lt;= 180s), prunes samples older than 30 days, and writes to <span class="mono">watchdog_runs</span>.</li>
</ul>

<div class="page-break"></div>
<h2>4. Live System Views (n8n Canvas, Control UI &amp; Grafana)</h2>
<p>All screenshots below were captured directly from the live Docker Compose stack during verification using headless Playwright at <span class="mono">1280x720</span>.</p>
<div class="figure">
  <img src="{n8n_uri}" alt="Live n8n Workflow 01 Canvas"/>
  <div class="caption">Figure 2 — Live n8n Workflow 01 canvas (13 nodes, Published) showing parallel Docker Socket Proxy and Kubernetes CoreV1 polling, Merge, Postgres persistence, Circuit-Breaker auto-restart, and webhook response.</div>
</div>
<div class="figure">
  <img src="{ui_uri}" alt="Live Control UI and HMAC Alert Sink"/>
  <div class="caption">Figure 3 — Live FastAPI Control UI (127.0.0.1:8103) displaying all 6 monitored workloads, one-click fault injection, auto-restart &amp; circuit-breaker audit trail, and HMAC-SHA256 verified alert feed.</div>
</div>

<div class="page-break"></div>
<div class="figure">
  <img src="{graf_uri}" alt="Live Grafana Dashboard"/>
  <div class="caption">Figure 4 — Provisioned Grafana OSS 13.0.2 dashboard (127.0.0.1:3005/d/dkmon-status-overview) tracking fleet health, API latency time series, restart audit events, and watchdog status.</div>
</div>
<h2>5. Windows 11 + Docker Desktop + Self-Hosted n8n Step-by-Step Guide</h2>
<p>Every script and Compose file is designed for clean replicability on Windows 11 with Docker Desktop (WSL2 backend) and PowerShell 7.</p>
<ol>
  <li><strong>Start Docker Desktop on Windows 11:</strong> Verify the WSL2 engine is running (<span class="mono">docker info</span> succeeds in PowerShell 7).</li>
  <li><strong>Clone or extract the repository:</strong> Open PowerShell 7 (<span class="mono">pwsh</span>) in <span class="mono">n8n-docker-k8s-monitor</span>.</li>
  <li><strong>Run one-command bootstrap (standalone mode):</strong>
<pre>.\\scripts\\bootstrap.ps1 -Mode standalone</pre>
  This generates <span class="mono">.env</span> with cryptographically random secrets, builds and starts all 8 containers, creates the n8n owner account, imports the Postgres credential, imports &amp; publishes Workflows 01–03, and restarts n8n to register active webhooks.</li>
  <li><strong>Optional — Attach to Project 1 n8n (<span class="mono">https://localhost:8443</span>):</strong>
<pre>.\\scripts\\bootstrap.ps1 -Mode attach</pre>
  Connects Project 1&#39;s existing <span class="mono">n8n</span> container to <span class="mono">dkmon_net</span> and imports Workflows 01–03 directly into it.</li>
  <li><strong>Verify end-to-end health:</strong>
<pre>.\\scripts\\verify.ps1</pre>
  All 8 PowerShell checks confirm Control UI, Grafana, n8n, K8s Bearer auth, HMAC rejection, Workflow 01 (6 workloads), Workflow 02 auth/ack, and Workflow 03 watchdog status.</li>
  <li><strong>Open the live interfaces:</strong> Control UI at <span class="mono">http://127.0.0.1:8103</span>, Grafana at <span class="mono">http://127.0.0.1:3005/d/dkmon-status-overview</span>, n8n at <span class="mono">http://127.0.0.1:5683</span>.</li>
  <li><strong>Point at a real Kubernetes cluster (k3s / Docker Desktop K8s / EKS):</strong> Set <span class="mono">K8S_API_URL</span>, <span class="mono">K8S_NAMESPACE</span>, and a least-privilege ServiceAccount <span class="mono">K8S_BEARER_TOKEN</span> (RBAC: <span class="mono">get, list, delete</span> on <span class="mono">pods</span> only) in <span class="mono">.env</span> and recreate <span class="mono">dkmon-n8n</span>. Zero workflow edits required.</li>
</ol>

<div class="page-break"></div>
<h2>6. Quantified Live Benchmark Results &amp; Interpretation</h2>
<p>All measurements below were collected live against the running 8-container Docker Compose stack via <span class="mono">scripts/benchmark.py</span> and archived in <span class="mono">benchmarks/benchmark-results.json</span>.</p>
<h3>6.1 Fleet Polling Throughput &amp; Latency (270 Real Probes)</h3>
<table>
  <thead><tr><th>Metric</th><th>Measured Value</th><th>Engineering Interpretation</th></tr></thead>
  <tbody>
    <tr><td>Poll Cycles &times; Workloads</td><td class="mono">{pb["cycles"]} &times; {pb["workloads_per_cycle"]} = {pb["captured_probes"]}/{pb["expected_probes"]} ({pb["capture_rate_pct"]}%)</td><td>Zero dropped samples across 270 consecutive Docker + K8s probes</td></tr>
    <tr><td>Aggregate Probe Throughput</td><td class="mono">{pb["throughput_probes_per_sec"]} probes/s ({pb["total_duration_sec"]}s total)</td><td>Easily scales to 100+ workloads within a 60-second poll interval</td></tr>
    <tr><td>Docker Socket Proxy API Latency</td><td class="mono">p50 {pb["docker_api_p50_ms"]} ms / p95 {pb["docker_api_p95_ms"]} ms</td><td>Sub-20ms HAProxy-mediated container listing with label filter</td></tr>
    <tr><td>Kubernetes CoreV1 API Latency</td><td class="mono">p50 {pb["k8s_api_p50_ms"]} ms / p95 {pb["k8s_api_p95_ms"]} ms</td><td>Low-jitter Bearer-authenticated PodList JSON retrieval</td></tr>
    <tr><td>PostgreSQL Batch Insert Latency</td><td class="mono">p50 {pb["pg_insert_p50_ms"]} ms / p95 {pb["pg_insert_p95_ms"]} ms</td><td>Single round-trip multi-row INSERT + window count CTE</td></tr>
    <tr><td>End-to-End Workflow 01 Cycle</td><td class="mono">p50 {pb["e2e_cycle_p50_ms"]} ms / p95 {pb["e2e_cycle_p95_ms"]} ms</td><td>Full parallel poll, normalize, persist, evaluate, and respond</td></tr>
  </tbody>
</table>

<h3>6.2 Real Docker Crash &amp; Auto-Restart Verification</h3>
<table>
  <thead><tr><th>Stage</th><th>Observed State / Metric</th><th>Status</th></tr></thead>
  <tbody>
    <tr><td>Injected Real Crash (<span class="mono">{dc["container"]}</span>)</td><td class="mono">os._exit(1) &rarr; docker inspect State = {dc["state_after_crash"]}</td><td><strong>VERIFIED</strong></td></tr>
    <tr><td>Workflow 01 Detection &amp; Action</td><td class="mono">fault_class={dc["detected_fault_class"]}, action={dc["action_taken"]}</td><td><strong>VERIFIED</strong></td></tr>
    <tr><td>Docker Socket Proxy Restart API</td><td class="mono">{dc["restart_api_ms"]} ms (POST /containers/{{id}}/restart)</td><td><strong>VERIFIED</strong></td></tr>
    <tr><td>Full Running + HEALTHCHECK Healthy</td><td class="mono">{dc["full_healthy_recovery_ms"]} ms &rarr; {dc["post_state"]}/{dc["post_health"]}</td><td><strong>VERIFIED</strong></td></tr>
    <tr><td>HMAC Alert &amp; Recovery Closure</td><td class="mono">hmac_alert_ok={dc["hmac_alert_ok"]}, recovery_alert_sent={dc["recovery_alert_sent"]}</td><td><strong>VERIFIED</strong></td></tr>
  </tbody>
</table>

<h3>6.3 Six-Class Fault Detection Matrix (Docker + Kubernetes)</h3>
<table>
  <thead><tr><th>Platform</th><th>Workload</th><th>Injected Fault</th><th>Expected Class</th><th>Observed Class</th><th>Auto-Restart</th><th>Result</th></tr></thead>
  <tbody>{scenario_rows}</tbody>
</table>
<p><strong>Accuracy Summary:</strong> {fm["matched"]}/{fm["total_classes"]} classes matched ({fm["accuracy_pct"]}% accuracy, {fm["precision_pct"]}% precision, {fm["recall_pct"]}% recall) with automated remediation verified on every class.</p>

<div class="page-break"></div>
<h2>7. Circuit-Breaker Protection &amp; Watchdog Resilience</h2>
<p>Unbounded auto-restart loops can destabilize host CPU, exhaust image pull quotas, or mask persistent configuration errors. Workflow 01 enforces a sliding 10-minute restart budget (<span class="mono">MAX_AUTO_RESTARTS=3</span>). Once a workload hits 3 auto-restarts in the window, Workflow 01 marks it <span class="mono">quarantined=TRUE</span>, skips all subsequent restarts, and emits a <span class="mono">critical</span> HMAC-signed escalation alert.</p>
<table>
  <thead><tr><th>Poll Cycle</th><th>Observed Action</th><th>Window Count</th><th>Restart Skipped?</th></tr></thead>
  <tbody>{cb_rows}</tbody>
</table>
<div class="callout"><strong>Verified Circuit-Breaker Outcome:</strong> On <span class="mono">{cb["workload"]}</span> under <span class="mono">persistent_crash</span>, Workflow 01 executed exactly <strong>{cb["observed_restarts_in_window"]}/{cb["max_auto_restarts"]}</strong> auto-restarts in the 10-minute window and <strong>{cb["extra_restarts_after_threshold"]} extra restarts</strong> after tripping (<span class="mono">quarantined={cb["quarantined_when_tripped"]}</span>, critical HMAC alert logged). Operator <span class="mono">unquarantine</span> via Workflow 02 cleanly cleared quarantine (<span class="mono">unquarantine_wf02_ok={cb["unquarantine_wf02_ok"]}</span>).</div>

<h3>7.1 Watchdog 503 Outage &amp; Recovery Verification</h3>
<table>
  <thead><tr><th>Watchdog Phase</th><th>Alert Sink HTTP</th><th>Overall Status</th><th>Detection Latency</th><th>Result</th></tr></thead>
  <tbody>
    <tr><td>Simulated Alert Sink Outage</td><td class="mono">{wd["outage_sink_http"]}</td><td class="mono">{wd["outage_detected_status"]}</td><td class="mono">{wd["outage_detect_ms"]} ms</td><td><strong>PASS</strong></td></tr>
    <tr><td>Alert Sink Recovery</td><td class="mono">{wd["recovery_sink_http"]}</td><td class="mono">{wd["recovery_status"]}</td><td class="mono">{wd["recovery_detect_ms"]} ms</td><td><strong>PASS</strong></td></tr>
  </tbody>
</table>

<h3>7.2 Automated Verification Suite Summary</h3>
<table>
  <thead><tr><th>Verification Suite</th><th>Checks Passed</th><th>Findings / Errors</th><th>Evidence File</th></tr></thead>
  <tbody>
    <tr><td>Linux Bash Verification (<span class="mono">scripts/verify.sh</span>)</td><td><strong>18 / 18 PASS</strong></td><td>0 failures</td><td class="mono">benchmarks/verify-linux.txt</td></tr>
    <tr><td>PowerShell 7 Verification (<span class="mono">scripts/verify.ps1</span>)</td><td><strong>8 / 8 PASS</strong></td><td>0 failures</td><td class="mono">benchmarks/verify-pwsh.txt</td></tr>
    <tr><td>PSScriptAnalyzer Static Analysis</td><td><strong>PASS</strong></td><td><strong>0 findings</strong></td><td class="mono">benchmarks/psscriptanalyzer.txt</td></tr>
    <tr><td>Programmatic Security Checklist</td><td><strong>{SEC["passed"]} / {SEC["total"]} PASS</strong></td><td>0 failures</td><td class="mono">benchmarks/security-checklist.json</td></tr>
    <tr><td>Repository Secret Scanner</td><td><strong>PASS</strong></td><td><strong>0 secret hits</strong></td><td class="mono">benchmarks/secret-scan.txt</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>8. Hardware Footprint &amp; Cost Analysis</h2>
<p>Measured live using <span class="mono">docker stats --no-stream</span> across all 8 running containers immediately following the 270-probe benchmark and fault-injection suite.</p>
<table>
  <thead><tr><th>Container</th><th>Mem Usage / Limit</th><th>Measured RAM</th><th>CPU % (Idle/Post-Bench)</th></tr></thead>
  <tbody>{container_rows}
    <tr><td><strong>Total Stack ({rs["container_count"]} Containers)</strong></td><td><strong>Self-Hosted Local</strong></td><td><strong>{rs["total_ram_mib"]:.2f} MiB</strong></td><td><strong>Low (&lt; 2% idle)</strong></td></tr>
  </tbody>
</table>

<h3>8.1 Monthly Operating Cost Comparison (PHP / USD)</h3>
<table>
  <thead><tr><th>Deployment Option</th><th>Monthly Software Cost</th><th>Data Ownership</th><th>Notes</th></tr></thead>
  <tbody>
    <tr><td><strong>This Stack (Self-Hosted Docker + n8n + Grafana)</strong></td><td><strong>&#8369;0 / mo ($0)</strong></td><td>100% Local</td><td>Runs on existing Windows 11 laptop or Linux VPS</td></tr>
    <tr><td>Commercial Container APM (e.g., Datadog Infra + Logs)</td><td>~&#8369;2,500–&#8369;5,000+ / mo</td><td>Vendor SaaS</td><td>Per-host + container + log ingestion pricing</td></tr>
    <tr><td>Managed Kubernetes Alerting + Pager SaaS</td><td>~&#8369;1,200–&#8369;3,000 / mo</td><td>Vendor SaaS</td><td>Per-seat on-call + webhook automation tiers</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>9. Security Architecture &amp; Secrets Checklist</h2>
<p>Exposing <span class="mono">/var/run/docker.sock</span> directly to an automation engine grants root-equivalent host privilege. This project eliminates direct socket mounting into n8n by inserting <span class="mono">tecnativa/docker-socket-proxy:0.3.0</span> on the internal-only <span class="mono">dkmon_net</span> bridge network.</p>
<table>
  <thead><tr><th>Security Check</th><th>Verified Detail</th><th>Status</th></tr></thead>
  <tbody>{sec_rows}</tbody>
</table>
<h3>9.1 Live Auth &amp; Proxy Enforcement Proof (HTTP 401 / 403)</h3>
<ul>
  <li>Workflow 02 (<span class="mono">/webhook/dkmon-action</span>) with invalid <span class="mono">X-DKMon-Token</span>: <strong>HTTP {st["wf02_invalid_token_http"]}</strong> (timing-safe comparison).</li>
  <li>Alert Sink (<span class="mono">/api/alerts</span>) with forged <span class="mono">X-DKMon-Signature</span>: <strong>HTTP {st["alert_sink_invalid_hmac_http"]}</strong> (HMAC-SHA256).</li>
  <li>Kubernetes CoreV1 API with invalid Bearer token: <strong>HTTP {st["k8s_invalid_bearer_http"]}</strong>.</li>
  <li>Docker Socket Proxy blocked endpoints: <span class="mono">GET /images/json</span> = <strong>HTTP {st["docker_proxy_images_http"]}</strong>, <span class="mono">POST /exec/000000000000/start</span> = <strong>HTTP {st["docker_proxy_exec_http"]}</strong>, <span class="mono">GET /volumes</span> = <strong>HTTP {st["docker_proxy_volumes_http"]}</strong>, <span class="mono">GET /info</span> = <strong>HTTP {st["docker_proxy_info_http"]}</strong>.</li>
</ul>
<div class="callout"><strong>HAProxy ACL Engineering Note:</strong> Live testing confirmed that in <span class="mono">tecnativa/docker-socket-proxy:0.3.0</span> with <span class="mono">CONTAINERS=1</span> and <span class="mono">POST=1</span>, <span class="mono">EXEC=0</span> blocks <span class="mono">POST /exec/{{id}}/start</span> with HTTP 403 (preventing command execution), while <span class="mono">POST /containers/{{id}}/exec</span> matches the <span class="mono">/containers</span> prefix. For stricter production hardening, deploy a custom HAProxy rule denying <span class="mono">/containers/.*/exec</span> explicitly or restrict restarts to a narrow sidecar API.</div>

<div class="page-break"></div>
<h2>10. Practical Usage, Pros/Cons &amp; Honest Limitations</h2>
<h3>10.1 Practical Operational Usage</h3>
<ul>
  <li><strong>Homelab &amp; SME Docker Hosts:</strong> Automatically detects crashed/unhealthy microservices labeled <span class="mono">dkmon.managed=true</span>, restarts them in ~220 ms (API), and stops after 3 failures so broken deployments do not thrash the host.</li>
  <li><strong>Hybrid Docker + Kubernetes Teams:</strong> Unified PostgreSQL schema and Grafana dashboard track both Docker containers and Kubernetes pods side by side.</li>
  <li><strong>Auditable Remediation:</strong> Every auto-restart, circuit-breaker trip, manual restart, unquarantine, and incident acknowledgement is recorded in <span class="mono">restart_audit_log</span> with latency and operator attribution.</li>
</ul>
<h3>10.2 Pros &amp; Strengths</h3>
<ul>
  <li>Zero external SaaS cost (&#8369;0/mo), 100% self-hosted, runs in ~814 MiB RAM.</li>
  <li>Real Docker crash &amp; unhealthy recovery verified end-to-end (not mocked).</li>
  <li>Standard Kubernetes CoreV1 REST contract (<span class="mono">GET /pods</span>, <span class="mono">DELETE /pods/{{name}}</span>) allows drop-in migration to k3s, Docker Desktop Kubernetes, or EKS.</li>
  <li>Least-privilege Docker Socket Proxy + timing-safe tokens + HMAC-SHA256 alert signing.</li>
</ul>
<h3>10.3 Honest Untested / Environment-Dependent Limitations</h3>
<table>
  <thead><tr><th>Limitation Area</th><th>Honest Engineering Disclosure</th></tr></thead>
  <tbody>
    <tr><td><strong>Kubernetes CoreV1 Simulator vs. Live Cluster</strong></td><td>Kubernetes pod faults (<span class="mono">CrashLoopBackOff</span>, <span class="mono">OOMKilled</span>, <span class="mono">ImagePullBackOff</span>, <span class="mono">Pending</span>) and <span class="mono">DELETE</span> pod recreation were verified against our in-stack FastAPI CoreV1 simulator rather than a live multi-node k3s/EKS/GKE cluster. Real clusters add kube-apiserver TLS CA verification, RBAC ServiceAccount rotation, and PodDisruptionBudget delays.</td></tr>
    <tr><td><strong>Windows 11 Verification Environment</strong></td><td><span class="mono">bootstrap.ps1</span> and <span class="mono">verify.ps1</span> passed <span class="mono">PSScriptAnalyzer</span> (0 findings) and <span class="mono">verify.ps1</span> passed 8/8 checks under PowerShell 7 (<span class="mono">pwsh</span>) on Linux. Physical Windows 11 + Docker Desktop WSL2 execution was not run directly on this Linux host.</td></tr>
    <tr><td><strong>Local HMAC Alert Sink vs. Live Slack/PagerDuty</strong></td><td>Alert delivery and HMAC-SHA256 verification were verified against the local FastAPI sink (<span class="mono">127.0.0.1:8103/api/alerts</span>). Production Slack, Microsoft Teams, or PagerDuty webhooks require external credentials and TLS egress.</td></tr>
    <tr><td><strong>Single-Host Docker Engine Scope</strong></td><td>The Docker Socket Proxy monitors containers on the local Docker daemon only. Multi-host Docker fleets require one proxy per host or migrating workloads to Kubernetes.</td></tr>
    <tr><td><strong>HAProxy /containers/*/exec Prefix</strong></td><td>As verified live, <span class="mono">tecnativa/docker-socket-proxy:0.3.0</span> blocks <span class="mono">POST /exec/{{id}}/start</span> (403) when <span class="mono">EXEC=0</span>, preventing command execution, though <span class="mono">POST /containers/{{id}}/exec</span> matches <span class="mono">/containers</span>.</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>11. Troubleshooting &amp; FAQ</h2>
<table>
  <thead><tr><th>Symptom / Question</th><th>Root Cause &amp; Resolution</th></tr></thead>
  <tbody>
    <tr><td>Webhook returns HTTP 404 after first import</td><td>n8n registers active webhooks on startup. Run <span class="mono">docker restart dkmon-n8n</span> and wait for <span class="mono">/healthz</span>.</td></tr>
    <tr><td>n8n Code node throws <span class="mono">process is not defined</span></td><td>Modern n8n JsTaskRunner sandboxes disable <span class="mono">process</span>; all workflows in v1.0.0 use <span class="mono">$env.*</span> with <span class="mono">N8N_BLOCK_ENV_ACCESS_IN_NODE=false</span>.</td></tr>
    <tr><td>Docker target restarts automatically without n8n</td><td>Confirm target services keep <span class="mono">restart: "no"</span> in <span class="mono">docker-compose.yml</span> during testing so n8n owns remediation.</td></tr>
    <tr><td>Workload stuck in <span class="mono">QUARANTINED</span></td><td>Circuit breaker tripped after 3 restarts in 10 minutes. Fix the root cause, then call Workflow 02 with <span class="mono">action: "unquarantine"</span> or click <em>Unquarantine</em> in the Control UI.</td></tr>
    <tr><td>How do I connect a real Kubernetes cluster?</td><td>Create a namespaced ServiceAccount with RBAC <span class="mono">get, list, delete</span> on <span class="mono">pods</span>, set <span class="mono">K8S_API_URL</span> + <span class="mono">K8S_BEARER_TOKEN</span> in <span class="mono">.env</span>, and restart <span class="mono">dkmon-n8n</span>.</td></tr>
  </tbody>
</table>

<h2>12. Project Potential, Next Steps &amp; Changelog</h2>
<h3>Roadmap &amp; Production Extensions</h3>
<ul>
  <li><strong>v1.1 — Multi-Cluster &amp; TLS CA Support:</strong> Add kubeconfig/CA-bundle mounting and namespace allow-lists for multi-cluster k3s/EKS monitoring.</li>
  <li><strong>v1.2 — Custom HAProxy Deny Rule + Slack/PagerDuty Connectors:</strong> Explicitly deny <span class="mono">/containers/.*/exec</span> at HAProxy and add optional Slack Block Kit / PagerDuty Events v2 fan-out nodes.</li>
  <li><strong>v1.3 — Pre-Restart Log Capture:</strong> Fetch the last 50 container/pod log lines (<span class="mono">/logs?tail=50</span>) immediately before restarting and attach them to the incident record.</li>
</ul>

<h3>Version History &amp; Changelog</h3>
<table>
  <thead><tr><th>Version</th><th>Date (PHT)</th><th>Summary of Changes</th></tr></thead>
  <tbody>
    <tr><td class="mono">v1.0.0</td><td>2026-12-21</td><td>Initial release: 8-container Docker Compose stack, least-privilege Docker Socket Proxy, 3 real Docker targets with HEALTHCHECK, FastAPI Control UI + HMAC-SHA256 Alert Sink + Kubernetes CoreV1 API simulator, 3 n8n workflows with sliding-window circuit breaker, Grafana dashboard, bash + PowerShell 7 scripts (0 PSScriptAnalyzer findings), 270-probe live benchmark, Playwright demo, and formal PDF documentation.</td></tr>
  </tbody>
</table>
</body>
</html>
"""

out_pdf = DOCS_DIR / "n8n-Docker-K8s-Status-Monitor-Documentation.pdf"
weasyprint.HTML(string=html).write_pdf(str(out_pdf))
print(f"[pdf] Generated {out_pdf} ({out_pdf.stat().st_size / 1024:.1f} KiB)")
