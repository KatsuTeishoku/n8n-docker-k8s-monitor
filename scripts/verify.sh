#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_env

PASS=0
FAIL=0

check() {
  local name="$1"
  shift
  if "$@" >/dev/null 2>&1; then
    echo "  [PASS] ${name}"
    PASS=$((PASS + 1))
  else
    echo "  [FAIL] ${name}"
    FAIL=$((FAIL + 1))
  fi
}

echo "[verify] Running Project 13 end-to-end verification..."

for c in dkmon-postgres dkmon-docker-proxy dkmon-control-ui dkmon-grafana dkmon-n8n; do
  check "Container ${c} is running" bash -c "${DK} inspect -f '{{.State.Running}}' ${c} | grep -qx true"
done

for c in dkmon-web-01 dkmon-worker-02 dkmon-cache-03; do
  check "Target container ${c} is running" bash -c "${DK} inspect -f '{{.State.Running}}' ${c} | grep -qx true"
done

check "All host ports bound strictly to 127.0.0.1" bash -c "ports=\$(${DK} ps --filter name=dkmon- --format '{{.Ports}}' | tr ',' '\n' | grep '->' || true); echo \"\$ports\" | grep -qv '0.0.0.0:'"
check "Control UI /health returns HTTP 200" curl -sf "http://127.0.0.1:${CONTROL_UI_HOST_PORT}/health"
check "Grafana /api/health returns HTTP 200" curl -sf "http://127.0.0.1:${GRAFANA_HOST_PORT}/api/health"
check "n8n /healthz returns HTTP 200" curl -sf "http://127.0.0.1:${N8N_HOST_PORT}/healthz"

check "Docker Socket Proxy /_ping OK & /images/json blocked (403)" bash -c "
  p=\$(${DK} exec dkmon-control-ui python3 -c \"import urllib.request; print(urllib.request.urlopen('http://dkmon-docker-proxy:2375/_ping').status)\")
  i=\$(${DK} exec dkmon-control-ui python3 -c \"import urllib.request, urllib.error
try:
  print(urllib.request.urlopen('http://dkmon-docker-proxy:2375/images/json').status)
except urllib.error.HTTPError as e:
  print(e.code)\")
  [ \"\$p\" = '200' ] && [ \"\$i\" = '403' ]
"

check "K8s CoreV1 API Bearer auth enforced (401 unauth, 200 valid)" bash -c "
  c1=\$(curl -s -o /dev/null -w '%{http_code}' 'http://127.0.0.1:${CONTROL_UI_HOST_PORT}/k8s/api/v1/namespaces/production/pods')
  c2=\$(curl -s -o /dev/null -w '%{http_code}' -H 'Authorization: Bearer ${K8S_BEARER_TOKEN}' 'http://127.0.0.1:${CONTROL_UI_HOST_PORT}/k8s/api/v1/namespaces/production/pods')
  [ \"\$c1\" = '401' ] && [ \"\$c2\" = '200' ]
"

check "HMAC Alert Sink rejects invalid signature with HTTP 401" bash -c "
  code=\$(curl -s -o /dev/null -w '%{http_code}' -X POST 'http://127.0.0.1:${CONTROL_UI_HOST_PORT}/api/alerts' -H 'Content-Type: application/json' -H 'X-DKMon-Signature: sha256=deadbeef' -d '{\"workload_name\":\"test\"}')
  [ \"\$code\" = '401' ]
"

check "Workflow 01 poll returns 6 workloads (3 Docker + 3 K8s)" bash -c "
  resp=\$(curl -sf -X POST 'http://127.0.0.1:${N8N_HOST_PORT}/webhook/dkmon-poll' -H 'Content-Type: application/json' -d '{\"source\":\"verify\"}')
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d.get(\"ok\") is True and d.get(\"workloads_polled\") == 6' \"\$resp\"
"

check "Workflow 02 rejects bad token (401) & accepts valid ack (200)" bash -c "
  c1=\$(curl -s -o /dev/null -w '%{http_code}' -X POST 'http://127.0.0.1:${N8N_HOST_PORT}/webhook/dkmon-action' -H 'Content-Type: application/json' -H 'X-DKMon-Token: wrong' -d '{\"action\":\"ack\",\"platform\":\"docker\",\"workload_name\":\"dkmon-web-01\"}')
  c2=\$(curl -s -o /dev/null -w '%{http_code}' -X POST 'http://127.0.0.1:${N8N_HOST_PORT}/webhook/dkmon-action' -H 'Content-Type: application/json' -H 'X-DKMon-Token: ${DKMON_API_TOKEN}' -d '{\"action\":\"ack\",\"platform\":\"docker\",\"workload_name\":\"dkmon-web-01\",\"operator\":\"verify-sh\"}')
  [ \"\$c1\" = '401' ] && [ \"\$c2\" = '200' ]
"

check "Workflow 03 watchdog returns overall_status=ok" bash -c "
  resp=\$(curl -sf -X POST 'http://127.0.0.1:${N8N_HOST_PORT}/webhook/dkmon-watchdog' -H 'Content-Type: application/json' -d '{}')
  python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d.get(\"overall_status\") == \"ok\"' \"\$resp\"
"

echo "[verify] Result: ${PASS} passed, ${FAIL} failed (total $((PASS + FAIL)))"
[ "${FAIL}" -eq 0 ]
