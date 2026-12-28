# Troubleshooting & FAQ (`v1.0.0`)

## Common Issues

### 1. Webhook returns HTTP 404 after importing workflows
**Cause:** n8n registers active production webhooks when the process starts after CLI import/publish.
**Fix:** Restart the n8n container and wait for `/healthz`:
```bash
docker restart dkmon-n8n
```

### 2. n8n Code node reports `process is not defined`
**Cause:** n8n's modern JsTaskRunner sandbox restricts direct `process` access.
**Fix:** All v1.0.0 workflows use `$env.<VAR>` with `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`. If attaching to an existing n8n container, ensure that env var and `NODE_FUNCTION_ALLOW_BUILTIN=crypto` are set.

### 3. Docker target container restarts before n8n detects it
**Cause:** Docker's own restart policy (`unless-stopped` or `always`) will race with n8n.
**Fix:** Keep `restart: "no"` on monitored test targets (`dkmon-web-01`, `dkmon-worker-02`, `dkmon-cache-03`) so n8n owns detection, circuit-breaker counting, and auto-restart.

### 4. Workload stays in `QUARANTINED` state
**Cause:** The workload exceeded `MAX_AUTO_RESTARTS=3` within the 10-minute sliding window.
**Fix:** Resolve the underlying crash cause, then click **Unquarantine** in the Control UI (`http://127.0.0.1:8103`) or call Workflow 02:
```bash
curl -X POST http://127.0.0.1:5683/webhook/dkmon-action \
  -H "Content-Type: application/json" \
  -H "X-DKMon-Token: <DKMON_API_TOKEN>" \
  -d '{"action":"unquarantine","platform":"kubernetes","workload_name":"k8s-checkout-api"}'
```

### 5. Port collision on Windows 11 or Linux
**Fix:** Edit `CONTROL_UI_HOST_PORT`, `GRAFANA_HOST_PORT`, or `N8N_HOST_PORT` in `.env` and re-run `docker compose --profile standalone up -d`.

## FAQ

- **Can I monitor a real k3s / Docker Desktop Kubernetes / EKS cluster?**
  Yes. Set `K8S_API_URL`, `K8S_NAMESPACE`, and `K8S_BEARER_TOKEN` in `.env` and restart `dkmon-n8n`. Workflow 01 uses standard CoreV1 paths (`/api/v1/namespaces/{ns}/pods`).
- **How do I stop and clean up all containers?**
  Run `docker compose --profile standalone down` (add `-v` to also remove Postgres/Grafana/n8n volumes).
