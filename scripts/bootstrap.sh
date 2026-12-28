#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

MODE="${1:-standalone}"
echo "[bootstrap] Project 13: n8n Docker & Kubernetes Status Monitor (mode=${MODE})"

if [ ! -f .env ]; then
  echo "[bootstrap] Generating .env with cryptographically random secrets..."
  rand_hex() { python3 -c "import secrets; print(secrets.token_hex($1))"; }
  cat >.env <<ENVEOF
PROJECT_VERSION=1.0.0
TZ=Asia/Manila

POSTGRES_DB=dkmon
POSTGRES_USER=dkmon_admin
POSTGRES_PASSWORD=$(rand_hex 20)

GRAFANA_HOST_PORT=3005
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=$(rand_hex 16)

CONTROL_UI_HOST_PORT=8103
DKMON_HMAC_SECRET=$(rand_hex 32)
DKMON_API_TOKEN=$(rand_hex 24)
K8S_BEARER_TOKEN=$(rand_hex 24)

K8S_API_URL=http://dkmon-control-ui:8103/k8s
K8S_NAMESPACE=production

N8N_HOST_PORT=5683
N8N_ENCRYPTION_KEY=$(rand_hex 24)
N8N_OWNER_EMAIL=admin@dkmon.local
N8N_OWNER_PASSWORD=DkMon!$(rand_hex 10)
N8N_WEBHOOK_BASE=http://127.0.0.1:5683
N8N_CONTAINER=dkmon-n8n

MAX_AUTO_RESTARTS=3
RESTART_WINDOW_MINUTES=10
SAMPLE_RETENTION_DAYS=30
ENVEOF
  chmod 600 .env
fi

load_env

if [ "${MODE}" = "standalone" ]; then
  ${DK} compose --profile standalone up -d --build
else
  ${DK} compose up -d --build
  if ${DK} ps --format "{{.Names}}" | grep -qx "n8n"; then
    ${DK} network connect dkmon_net n8n 2>/dev/null || true
    N8N_CONTAINER="n8n"
  fi
fi

echo "[bootstrap] Waiting for Postgres, Docker Socket Proxy, Control UI, Grafana, and n8n..."
for _ in $(seq 1 45); do
  if ${DK} exec dkmon-postgres pg_isready -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1 \
     && curl -sf "http://127.0.0.1:${CONTROL_UI_HOST_PORT}/health" >/dev/null 2>&1 \
     && curl -sf "http://127.0.0.1:${GRAFANA_HOST_PORT}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

if [ "${MODE}" = "standalone" ]; then
  for _ in $(seq 1 45); do
    if curl -sf "http://127.0.0.1:${N8N_HOST_PORT}/healthz/readiness" >/dev/null 2>&1; then
      break
    fi
    sleep 2
  done

  curl -s -X POST "http://127.0.0.1:${N8N_HOST_PORT}/rest/owner/setup" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${N8N_OWNER_EMAIL}\",\"firstName\":\"Jhaycee\",\"lastName\":\"Acain\",\"password\":\"${N8N_OWNER_PASSWORD}\"}" >/dev/null 2>&1 || true
fi

echo "[bootstrap] Importing Postgres credential into ${N8N_CONTAINER}..."
mkdir -p .runtime
CRED_FILE=".runtime/n8n-credentials.json"
python3 - <<"PY"
import json, os
from pathlib import Path
creds = [{
  "id": "dkmon-pg-cred",
  "name": "DKMon Postgres",
  "type": "postgres",
  "data": {
    "host": "dkmon-postgres",
    "database": os.environ.get("POSTGRES_DB", "dkmon"),
    "user": os.environ.get("POSTGRES_USER", "dkmon_admin"),
    "password": os.environ["POSTGRES_PASSWORD"],
    "port": 5432,
    "ssl": "disable"
  }
}]
Path(".runtime/n8n-credentials.json").write_text(json.dumps(creds, indent=2), encoding="utf-8")
PY
chmod 600 "${CRED_FILE}"

${DK} cp "${CRED_FILE}" "${N8N_CONTAINER}:/tmp/dkmon-creds.json"
${DK} exec -u root "${N8N_CONTAINER}" chown node "/tmp/dkmon-creds.json"
${DK} exec -u node "${N8N_CONTAINER}" n8n import:credentials --input=/tmp/dkmon-creds.json
${DK} exec -u node "${N8N_CONTAINER}" rm -f /tmp/dkmon-creds.json
rm -f "${CRED_FILE}"

echo "[bootstrap] Importing and activating Workflows 01-03..."
for wf in workflows/01-docker-k8s-status-monitor.json workflows/02-manual-restart-and-quarantine.json workflows/03-monitor-watchdog.json; do
  ${DK} cp "${wf}" "${N8N_CONTAINER}:/tmp/$(basename "${wf}")"
  ${DK} exec -u root "${N8N_CONTAINER}" chown node "/tmp/$(basename "${wf}")"
  ${DK} exec -u node "${N8N_CONTAINER}" n8n import:workflow --input="/tmp/$(basename "${wf}")"
  ${DK} exec -u node "${N8N_CONTAINER}" rm -f "/tmp/$(basename "${wf}")"
done

for wf_id in dkmon-wf-01 dkmon-wf-02 dkmon-wf-03; do
  ${DK} exec -u node "${N8N_CONTAINER}" n8n publish:workflow --id="${wf_id}" >/dev/null 2>&1 || \
  ${DK} exec -u node "${N8N_CONTAINER}" n8n update:workflow --id="${wf_id}" --active=true >/dev/null 2>&1 || true
done

echo "[bootstrap] Restarting ${N8N_CONTAINER} to register active webhooks..."
${DK} restart "${N8N_CONTAINER}" >/dev/null
for _ in $(seq 1 45); do
  if curl -sf "http://127.0.0.1:${N8N_HOST_PORT}/healthz/readiness" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "[bootstrap] Stack ready!"
echo "  - Control UI & Alert Sink : http://127.0.0.1:${CONTROL_UI_HOST_PORT}"
echo "  - Grafana Dashboard       : http://127.0.0.1:${GRAFANA_HOST_PORT}/d/dkmon-status-overview"
echo "  - Standalone n8n UI       : http://127.0.0.1:${N8N_HOST_PORT}"
