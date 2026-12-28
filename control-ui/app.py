#!/usr/bin/env python3
"""
Project 13: n8n Docker & Kubernetes Status Monitor
FastAPI Control UI + HMAC-SHA256 Alert Sink + Kubernetes CoreV1 API Simulator.
"""
import hashlib
import hmac
import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
import psycopg
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

POSTGRES_HOST = os.environ.get("POSTGRES_HOST", "dkmon-postgres")
POSTGRES_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
POSTGRES_DB = os.environ.get("POSTGRES_DB", "dkmon")
POSTGRES_USER = os.environ.get("POSTGRES_USER", "dkmon_admin")
POSTGRES_PASSWORD = os.environ["POSTGRES_PASSWORD"]

DKMON_HMAC_SECRET = os.environ["DKMON_HMAC_SECRET"]
DKMON_API_TOKEN = os.environ["DKMON_API_TOKEN"]
K8S_BEARER_TOKEN = os.environ["K8S_BEARER_TOKEN"]
K8S_NAMESPACE = os.environ.get("K8S_NAMESPACE", "production")
N8N_INTERNAL_WEBHOOK_BASE = os.environ.get("N8N_INTERNAL_WEBHOOK_BASE", "http://dkmon-n8n:5678")

app = FastAPI(title="DKMon Control UI, Alert Sink & K8s CoreV1 Simulator", version="1.0.0")

STATE_LOCK = threading.Lock()
SINK_OUTAGE = False


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_pod(name: str, image: str, role: str) -> Dict[str, Any]:
    return {
        "name": name,
        "namespace": K8S_NAMESPACE,
        "uid": str(uuid.uuid4()),
        "image": image,
        "role": role,
        "mode": "healthy",
        "persistent_crash": False,
        "restart_count": 0,
        "created_at": _now_iso(),
        "node_name": "k8s-worker-node-01",
    }


K8S_PODS: Dict[str, Dict[str, Any]] = {
    "k8s-checkout-api": _new_pod("k8s-checkout-api", "registry.local/checkout-api:2.4.1", "api"),
    "k8s-payments-worker": _new_pod("k8s-payments-worker", "registry.local/payments-worker:1.9.0", "worker"),
    "k8s-search-indexer": _new_pod("k8s-search-indexer", "registry.local/search-indexer:3.1.2", "indexer"),
}


def pg_conn():
    return psycopg.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        dbname=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        autocommit=True,
    )


def _require_k8s_auth(authorization: Optional[str]):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or malformed Kubernetes Bearer token")
    token = authorization[len("Bearer "):].strip()
    if not hmac.compare_digest(token, K8S_BEARER_TOKEN):
        raise HTTPException(status_code=401, detail="Invalid Kubernetes Bearer token")


def _serialize_k8s_pod(p: Dict[str, Any]) -> Dict[str, Any]:
    mode = p["mode"]
    phase = "Running"
    ready = True
    container_state: Dict[str, Any] = {"running": {"startedAt": p["created_at"]}}
    last_state: Dict[str, Any] = {}

    if mode in ("CrashLoopBackOff", "persistent_crash"):
        phase = "Running"
        ready = False
        container_state = {
            "waiting": {
                "reason": "CrashLoopBackOff",
                "message": "back-off 10s restarting failed container in pod",
            }
        }
        last_state = {"terminated": {"exitCode": 1, "reason": "Error", "finishedAt": _now_iso()}}
    elif mode == "OOMKilled":
        phase = "Failed"
        ready = False
        container_state = {
            "terminated": {
                "exitCode": 137,
                "reason": "OOMKilled",
                "message": "Container exceeded memory limit (512Mi)",
                "finishedAt": _now_iso(),
            }
        }
        last_state = {"terminated": {"exitCode": 137, "reason": "OOMKilled", "finishedAt": _now_iso()}}
    elif mode == "ImagePullBackOff":
        phase = "Pending"
        ready = False
        container_state = {
            "waiting": {
                "reason": "ImagePullBackOff",
                "message": f"Back-off pulling image {p['image']}",
            }
        }
    elif mode == "Pending":
        phase = "Pending"
        ready = False
        container_state = {
            "waiting": {
                "reason": "ContainerCreating",
                "message": "Pod unschedulable: insufficient cpu",
            }
        }

    return {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "name": p["name"],
            "namespace": p["namespace"],
            "uid": p["uid"],
            "creationTimestamp": p["created_at"],
            "labels": {"app": p["name"], "role": p["role"], "dkmon.managed": "true"},
        },
        "spec": {
            "nodeName": p["node_name"],
            "containers": [{"name": p["name"], "image": p["image"]}],
        },
        "status": {
            "phase": phase,
            "conditions": [
                {"type": "Ready", "status": "True" if ready else "False", "lastTransitionTime": _now_iso()}
            ],
            "containerStatuses": [
                {
                    "name": p["name"],
                    "image": p["image"],
                    "ready": ready,
                    "started": ready,
                    "restartCount": p["restart_count"],
                    "state": container_state,
                    "lastState": last_state,
                }
            ],
        },
    }


@app.get("/health")
def health():
    with STATE_LOCK:
        outage = SINK_OUTAGE
    if outage:
        return JSONResponse(status_code=503, content={"status": "outage_simulated", "service": "dkmon-control-ui"})
    return {"status": "ok", "service": "dkmon-control-ui", "version": "1.0.0", "time": _now_iso()}


@app.post("/api/alerts")
async def receive_alert(request: Request, x_dkmon_signature: Optional[str] = Header(default=None)):
    with STATE_LOCK:
        outage = SINK_OUTAGE
    if outage:
        raise HTTPException(status_code=503, detail="Alert sink temporarily unavailable (simulated outage)")

    raw_body = await request.body()
    if not x_dkmon_signature or not x_dkmon_signature.startswith("sha256="):
        raise HTTPException(status_code=401, detail="Missing X-DKMon-Signature header")

    provided = x_dkmon_signature[len("sha256="):].strip()
    expected = hmac.new(DKMON_HMAC_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid HMAC-SHA256 signature")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    platform = str(payload.get("platform", "system"))
    workload_name = str(payload.get("workload_name", "unknown"))
    severity = str(payload.get("severity", "warning"))
    if severity not in ("info", "warning", "critical"):
        severity = "warning"
    action = str(payload.get("action", "alert"))
    fault_class = str(payload.get("fault_class", "none"))
    message = str(payload.get("message", ""))

    with pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO alert_events (platform, workload_name, severity, action, fault_class, message, hmac_verified, payload_json)
                VALUES (%s, %s, %s, %s, %s, %s, TRUE, %s::jsonb)
                RETURNING id
                """,
                (platform, workload_name, severity, action, fault_class, message, json.dumps(payload)),
            )
            alert_id = cur.fetchone()[0]

    return {"ok": True, "hmac_verified": True, "alert_id": alert_id}


@app.get("/k8s/healthz")
def k8s_healthz(authorization: Optional[str] = Header(default=None)):
    _require_k8s_auth(authorization)
    return Response(content="ok", media_type="text/plain", status_code=200)


@app.get("/k8s/api/v1/namespaces/{namespace}/pods")
def k8s_list_pods(namespace: str, authorization: Optional[str] = Header(default=None)):
    _require_k8s_auth(authorization)
    with STATE_LOCK:
        items = [_serialize_k8s_pod(p) for p in K8S_PODS.values() if p["namespace"] == namespace]
    return {
        "apiVersion": "v1",
        "kind": "PodList",
        "metadata": {"resourceVersion": str(int(time.time() * 1000))},
        "items": items,
    }


@app.delete("/k8s/api/v1/namespaces/{namespace}/pods/{name}")
def k8s_delete_pod(namespace: str, name: str, authorization: Optional[str] = Header(default=None)):
    _require_k8s_auth(authorization)
    with STATE_LOCK:
        pod = K8S_PODS.get(name)
        if not pod or pod["namespace"] != namespace:
            raise HTTPException(status_code=404, detail=f"Pod {namespace}/{name} not found")
        old_uid = pod["uid"]
        pod["uid"] = str(uuid.uuid4())
        pod["restart_count"] += 1
        pod["created_at"] = _now_iso()
        if pod["persistent_crash"]:
            pod["mode"] = "CrashLoopBackOff"
        else:
            pod["mode"] = "healthy"
        recreated = _serialize_k8s_pod(pod)

    return {
        "apiVersion": "v1",
        "kind": "Status",
        "status": "Success",
        "message": f"Pod {namespace}/{name} deleted and recreated by Deployment controller",
        "details": {"name": name, "previousUid": old_uid, "newUid": recreated["metadata"]["uid"]},
        "pod": recreated,
    }


class K8sFaultReq(BaseModel):
    pod: str
    mode: str


class DockerFaultReq(BaseModel):
    container: str
    mode: str


class OutageReq(BaseModel):
    enabled: bool


class ActionReq(BaseModel):
    action: str
    platform: str
    workload_name: str
    operator: str = "ui-operator"


@app.post("/api/sim/k8s/fault")
def sim_k8s_fault(req: K8sFaultReq):
    valid = {"healthy", "CrashLoopBackOff", "OOMKilled", "ImagePullBackOff", "Pending", "persistent_crash"}
    if req.mode not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid mode; expected one of {sorted(valid)}")
    with STATE_LOCK:
        pod = K8S_PODS.get(req.pod)
        if not pod:
            raise HTTPException(status_code=404, detail=f"Unknown pod {req.pod}")
        if req.mode == "persistent_crash":
            pod["mode"] = "CrashLoopBackOff"
            pod["persistent_crash"] = True
        else:
            pod["mode"] = req.mode
            pod["persistent_crash"] = False
        snap = _serialize_k8s_pod(pod)
    return {"ok": True, "pod": req.pod, "mode": req.mode, "persistent_crash": pod["persistent_crash"], "snapshot": snap}


@app.post("/api/sim/docker/fault")
async def sim_docker_fault(req: DockerFaultReq):
    allowed_containers = {"dkmon-web-01", "dkmon-worker-02", "dkmon-cache-03"}
    allowed_modes = {"crash", "unhealthy", "healthy"}
    if req.container not in allowed_containers:
        raise HTTPException(status_code=400, detail="Unsupported Docker container")
    if req.mode not in allowed_modes:
        raise HTTPException(status_code=400, detail="Unsupported mode")
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.post(f"http://{req.container}:8080/{req.mode}")
        return {"ok": True, "container": req.container, "mode": req.mode, "status_code": r.status_code, "body": r.text}


@app.post("/api/sim/sink-outage")
def sim_sink_outage(req: OutageReq):
    global SINK_OUTAGE
    with STATE_LOCK:
        SINK_OUTAGE = req.enabled
    return {"ok": True, "sink_outage": SINK_OUTAGE}


@app.post("/api/sim/reset-all")
def sim_reset_all():
    global SINK_OUTAGE
    with STATE_LOCK:
        SINK_OUTAGE = False
        for pod in K8S_PODS.values():
            pod["mode"] = "healthy"
            pod["persistent_crash"] = False
    return {"ok": True, "message": "All simulated K8s pods restored to Running/Ready and sink outage disabled"}


@app.post("/api/proxy/poll")
async def proxy_poll():
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(f"{N8N_INTERNAL_WEBHOOK_BASE}/webhook/dkmon-poll", json={"source": "control-ui"})
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text}
        return JSONResponse(status_code=r.status_code, content=data)


@app.post("/api/proxy/action")
async def proxy_action(req: ActionReq):
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            f"{N8N_INTERNAL_WEBHOOK_BASE}/webhook/dkmon-action",
            headers={"X-DKMon-Token": DKMON_API_TOKEN},
            json=req.model_dump(),
        )
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text}
        return JSONResponse(status_code=r.status_code, content=data)


@app.post("/api/proxy/watchdog")
async def proxy_watchdog():
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(f"{N8N_INTERNAL_WEBHOOK_BASE}/webhook/dkmon-watchdog", json={"source": "control-ui"})
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text}
        return JSONResponse(status_code=r.status_code, content=data)


@app.get("/api/overview")
def api_overview():
    with pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ws.workload_name, ws.platform, ws.namespace, ws.status,
                       ws.consecutive_failures, ws.quarantined, ws.last_fault_class,
                       ws.incident_acked, ws.last_seen_at,
                       COALESCE(lat.raw_state, 'unknown'), COALESCE(lat.health_status, 'unknown'),
                       COALESCE(lat.restart_count, 0), COALESCE(lat.api_latency_ms, 0)
                FROM workload_state ws
                LEFT JOIN LATERAL (
                    SELECT raw_state, health_status, restart_count, api_latency_ms
                    FROM workload_health_samples s
                    WHERE s.workload_name = ws.workload_name
                    ORDER BY s.sampled_at DESC
                    LIMIT 1
                ) lat ON TRUE
                ORDER BY ws.platform, ws.workload_name
                """
            )
            workloads = [
                {
                    "workload_name": r[0],
                    "platform": r[1],
                    "namespace": r[2],
                    "status": r[3],
                    "consecutive_failures": r[4],
                    "quarantined": r[5],
                    "last_fault_class": r[6],
                    "incident_acked": r[7],
                    "last_seen_at": r[8].isoformat() if r[8] else None,
                    "raw_state": r[9],
                    "health_status": r[10],
                    "restart_count": r[11],
                    "api_latency_ms": round(float(r[12]), 2),
                }
                for r in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT id, created_at, platform, workload_name, trigger_source, action,
                       fault_class, restarts_in_window, max_restarts, success, recovery_ms, detail
                FROM restart_audit_log
                ORDER BY created_at DESC
                LIMIT 15
                """
            )
            audit = [
                {
                    "id": r[0],
                    "created_at": r[1].isoformat(),
                    "platform": r[2],
                    "workload_name": r[3],
                    "trigger_source": r[4],
                    "action": r[5],
                    "fault_class": r[6],
                    "restarts_in_window": r[7],
                    "max_restarts": r[8],
                    "success": r[9],
                    "recovery_ms": round(float(r[10]), 1),
                    "detail": r[11],
                }
                for r in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT id, created_at, platform, workload_name, severity, action, fault_class, message, hmac_verified
                FROM alert_events
                ORDER BY created_at DESC
                LIMIT 15
                """
            )
            alerts = [
                {
                    "id": r[0],
                    "created_at": r[1].isoformat(),
                    "platform": r[2],
                    "workload_name": r[3],
                    "severity": r[4],
                    "action": r[5],
                    "fault_class": r[6],
                    "message": r[7],
                    "hmac_verified": r[8],
                }
                for r in cur.fetchall()
            ]

            cur.execute("SELECT COUNT(*) FROM workload_health_samples")
            total_samples = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM restart_audit_log WHERE action = 'auto_restarted'")
            total_auto_restarts = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM alert_events WHERE hmac_verified = TRUE")
            total_hmac_alerts = cur.fetchone()[0]

    with STATE_LOCK:
        outage = SINK_OUTAGE

    return {
        "summary": {
            "total_workloads": len(workloads),
            "healthy": sum(1 for w in workloads if w["status"] == "healthy" and not w["quarantined"]),
            "degraded_or_crashed": sum(1 for w in workloads if w["status"] != "healthy" and not w["quarantined"]),
            "quarantined": sum(1 for w in workloads if w["quarantined"]),
            "total_samples": total_samples,
            "total_auto_restarts": total_auto_restarts,
            "total_hmac_alerts": total_hmac_alerts,
            "sink_outage": outage,
        },
        "workloads": workloads,
        "audit": audit,
        "alerts": alerts,
    }


DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>DKMon — Docker &amp; Kubernetes Status Monitor</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f5f5f5; color: #111; }
  header { background: #111; color: #fff; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }
  header h1 { margin: 0; font-size: 18px; letter-spacing: 0.3px; }
  header .sub { font-size: 12px; color: #ccc; }
  .toolbar { display: flex; gap: 8px; }
  button { border: 1px solid #222; background: #fff; color: #111; padding: 5px 10px; border-radius: 4px; font-size: 11px; font-weight: 600; cursor: pointer; }
  button:hover { background: #e8e8e8; }
  button.primary { background: #111; color: #fff; border-color: #fff; }
  button.primary:hover { background: #333; }
  button.danger { border-color: #991b1b; color: #991b1b; }
  main { max-width: 1240px; margin: 14px auto; padding: 0 18px 24px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin-bottom: 14px; }
  .kpi { background: #fff; border: 1px solid #d4d4d4; border-radius: 6px; padding: 10px 14px; }
  .kpi .label { font-size: 10px; text-transform: uppercase; color: #555; letter-spacing: 0.4px; }
  .kpi .val { font-size: 22px; font-weight: 700; margin-top: 4px; }
  .card { background: #fff; border: 1px solid #d4d4d4; border-radius: 6px; padding: 12px 14px; margin-bottom: 12px; }
  .card h2 { margin: 0 0 8px; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px; color: #222; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #e5e5e5; }
  th { font-size: 10px; text-transform: uppercase; color: #555; background: #fafafa; }
  .badge { display: inline-block; padding: 2px 7px; border-radius: 10px; font-size: 10px; font-weight: 700; border: 1px solid #ccc; }
  .b-ok { background: #f0fdf4; color: #166534; border-color: #86efac; }
  .b-warn { background: #fefce8; color: #854d0e; border-color: #fde047; }
  .b-crit { background: #fef2f2; color: #991b1b; border-color: #fca5a5; }
  .b-dark { background: #111; color: #fff; border-color: #111; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; }
  #toast { position: fixed; bottom: 16px; right: 18px; background: #111; color: #fff; padding: 8px 14px; border-radius: 4px; font-size: 12px; display: none; }
</style>
</head>
<body>
<header>
  <div>
    <h1>DKMon — Docker &amp; Kubernetes Status Monitor (v1.0.0)</h1>
    <div class="sub">Control UI, HMAC-SHA256 Alert Sink &amp; Kubernetes CoreV1 API Simulator · 127.0.0.1:8103</div>
  </div>
  <div class="toolbar">
    <button class="primary" onclick="triggerPoll()">Trigger Poll (WF-01)</button>
    <button onclick="triggerWatchdog()">Run Watchdog (WF-03)</button>
    <button onclick="resetAll()">Reset Simulated Faults</button>
    <button onclick="refresh()">Refresh</button>
  </div>
</header>
<main>
  <div class="kpi-grid" id="kpis"></div>
  <div class="card">
    <h2>Monitored Fleet (3 Real Docker Targets + 3 Kubernetes Production Pods)</h2>
    <table>
      <thead><tr><th>Workload</th><th>Platform</th><th>Status</th><th>Raw State / Health</th><th>Fault Class</th><th>Restarts</th><th>API Lat.</th><th>Quick Actions</th></tr></thead>
      <tbody id="fleet-body"></tbody>
    </table>
  </div>
  <div class="grid-2">
    <div class="card">
      <h2>Auto-Restart &amp; Circuit-Breaker Audit Log</h2>
      <table><thead><tr><th>Time</th><th>Workload</th><th>Action</th><th>Window</th><th>Recovery</th></tr></thead><tbody id="audit-body"></tbody></table>
    </div>
    <div class="card">
      <h2>HMAC-SHA256 Verified Alert Feed</h2>
      <table><thead><tr><th>Time</th><th>Severity</th><th>Workload</th><th>Action</th><th>HMAC</th></tr></thead><tbody id="alerts-body"></tbody></table>
    </div>
  </div>
</main>
<div id="toast"></div>
<script>
function toast(msg) { var el = document.getElementById('toast'); el.textContent = msg; el.style.display = 'block'; setTimeout(function(){ el.style.display = 'none'; }, 3000); }
function badge(status, quarantined) {
  if (quarantined) return "<span class='badge b-dark'>QUARANTINED</span>";
  if (status === 'healthy') return "<span class='badge b-ok'>HEALTHY</span>";
  if (status === 'degraded' || status === 'unhealthy') return "<span class='badge b-warn'>" + status.toUpperCase() + '</span>';
  return "<span class='badge b-crit'>" + status.toUpperCase() + '</span>';
}
async function post(url, body) {
  var r = await fetch(url, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {}) });
  return r.json();
}
async function triggerPoll() { toast('Polling Docker + K8s fleet...'); await post('/api/proxy/poll'); await refresh(); toast('Poll cycle complete'); }
async function triggerWatchdog() { toast('Running watchdog...'); await post('/api/proxy/watchdog'); await refresh(); toast('Watchdog complete'); }
async function resetAll() { await post('/api/sim/reset-all'); await refresh(); toast('Simulated faults reset'); }
document.addEventListener('click', async function(ev) {
  var b = ev.target.closest('button[data-cmd]');
  if (!b) return;
  var cmd = b.dataset.cmd, name = b.dataset.name, plat = b.dataset.plat, mode = b.dataset.mode;
  if (cmd === 'docker') { await post('/api/sim/docker/fault', {container: name, mode: mode}); toast('Injected ' + mode + ' on ' + name); }
  else if (cmd === 'k8s') { await post('/api/sim/k8s/fault', {pod: name, mode: mode}); toast('Injected ' + mode + ' on ' + name); }
  else if (cmd === 'action') { await post('/api/proxy/action', {action: mode, platform: plat, workload_name: name}); await refresh(); toast(mode + ' on ' + name); }
});
async function refresh() {
  var d = await (await fetch('/api/overview')).json();
  var s = d.summary;
  var kpis = [['Workloads', s.total_workloads], ['Healthy', s.healthy], ['Degraded / Crashed', s.degraded_or_crashed], ['Quarantined', s.quarantined], ['Auto-Restarts', s.total_auto_restarts], ['HMAC Alerts', s.total_hmac_alerts]];
  document.getElementById('kpis').innerHTML = kpis.map(function(x){ return "<div class='kpi'><div class='label'>" + x[0] + "</div><div class='val'>" + x[1] + '</div></div>'; }).join('');
  document.getElementById('fleet-body').innerHTML = d.workloads.map(function(w){
    var btns = w.platform === 'docker'
      ? "<button class='danger' data-cmd='docker' data-name='" + w.workload_name + "' data-mode='crash'>Crash</button> <button data-cmd='action' data-plat='docker' data-name='" + w.workload_name + "' data-mode='restart'>Restart</button>"
      : "<button class='danger' data-cmd='k8s' data-name='" + w.workload_name + "' data-mode='CrashLoopBackOff'>CrashLoop</button> <button data-cmd='k8s' data-name='" + w.workload_name + "' data-mode='OOMKilled'>OOM</button> <button data-cmd='action' data-plat='kubernetes' data-name='" + w.workload_name + "' data-mode='restart'>Restart</button>";
    var unq = w.quarantined ? " <button data-cmd='action' data-plat='" + w.platform + "' data-name='" + w.workload_name + "' data-mode='unquarantine'>Unquarantine</button>" : '';
    return "<tr><td class='mono'><strong>" + w.workload_name + '</strong></td><td>' + w.platform + '</td><td>' + badge(w.status, w.quarantined) + "</td><td class='mono'>" + w.raw_state + ' / ' + w.health_status + "</td><td class='mono'>" + w.last_fault_class + '</td><td>' + w.restart_count + "</td><td class='mono'>" + w.api_latency_ms + ' ms</td><td>' + btns + unq + '</td></tr>';
  }).join('');
  document.getElementById('audit-body').innerHTML = d.audit.slice(0, 7).map(function(a){
    return "<tr><td class='mono'>" + a.created_at.slice(11, 19) + "</td><td class='mono'>" + a.workload_name + "</td><td class='mono'>" + a.action + "</td><td class='mono'>" + a.restarts_in_window + '/' + a.max_restarts + "</td><td class='mono'>" + a.recovery_ms + ' ms</td></tr>';
  }).join('') || "<tr><td colspan='5'>No audit entries yet</td></tr>";
  document.getElementById('alerts-body').innerHTML = d.alerts.slice(0, 7).map(function(a){
    var cls = a.severity === 'critical' ? 'b-crit' : (a.severity === 'warning' ? 'b-warn' : 'b-ok');
    return "<tr><td class='mono'>" + a.created_at.slice(11, 19) + "</td><td><span class='badge " + cls + "'>" + a.severity.toUpperCase() + "</span></td><td class='mono'>" + a.workload_name + "</td><td class='mono'>" + a.action + '</td><td>' + (a.hmac_verified ? 'VERIFIED' : 'FAIL') + '</td></tr>';
  }).join('') || "<tr><td colspan='5'>No alerts yet</td></tr>";
}
refresh();
setInterval(refresh, 5000);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return DASHBOARD_HTML
