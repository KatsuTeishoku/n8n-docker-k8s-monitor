# Security & Secrets Checklist (`v1.0.0`)

## Verified Controls (8 / 8 PASS)

1. **Loopback-Only Host Bindings:** All exposed ports bind strictly to `127.0.0.1` (`8103`, `3005`, `5683`). Zero `0.0.0.0` bindings.
2. **Internal-Only Database:** `dkmon-postgres` has no host port mapping and is reachable only on `dkmon_net`.
3. **Internal-Only Docker Socket Proxy:** `dkmon-docker-proxy` has no host port mapping; `dkmon-n8n` never mounts `/var/run/docker.sock`.
4. **Least-Privilege Docker API Surface:** `EXEC=0`, `IMAGES=0`, `VOLUMES=0`, `NETWORKS=0`, `BUILD=0`, `SYSTEM=0`, `SWARM=0`, `SECRETS=0`. Live HTTP 403 verified on `GET /images/json`, `POST /exec/000000000000/start`, `GET /volumes`, and `GET /info`.
5. **Timing-Safe Webhook & API Auth:**
   - Workflow 02 (`/webhook/dkmon-action`) enforces `X-DKMon-Token` via `crypto.timingSafeEqual` (HTTP 401 on mismatch).
   - Alert Sink (`/api/alerts`) enforces `X-DKMon-Signature: sha256=...` via `hmac.compare_digest` (HTTP 401 on mismatch).
   - Kubernetes CoreV1 API enforces `Authorization: Bearer <K8S_BEARER_TOKEN>` (HTTP 401 on mismatch).
6. **Secret Hygiene:** `.env` is gitignored and created with `chmod 600` using cryptographically random hex values; `scripts/scan-secrets.py` confirms **0 secret hits** across all tracked files.
7. **Grafana Hardening:** `GF_AUTH_ANONYMOUS_ENABLED=false` and `GF_USERS_ALLOW_SIGN_UP=false`.
8. **Restart-Storm Circuit Breaker:** Caps auto-restarts at `MAX_AUTO_RESTARTS=3` per 10-minute sliding window, quarantining persistently failing workloads.

## Production Hardening Notes

- **HAProxy `/containers/*/exec` Note:** In `tecnativa/docker-socket-proxy:0.3.0` with `CONTAINERS=1` and `POST=1`, `EXEC=0` blocks `POST /exec/{id}/start` (HTTP 403, preventing command execution), while `POST /containers/{id}/exec` matches `/containers`. For stricter production environments, add a custom HAProxy deny rule for `^(/v[\d\.]+)?/containers/.*/exec`.
- **Kubernetes RBAC:** When pointing `K8S_API_URL` at a live cluster, bind the ServiceAccount to a namespaced `Role` granting only `get, list, delete` on `pods`.
