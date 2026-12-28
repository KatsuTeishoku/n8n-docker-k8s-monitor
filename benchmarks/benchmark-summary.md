# Project 13 — Quantified Live Benchmark Summary (v1.0.0)

- **Fleet Poll Benchmark:** 270/270 probes captured (100.0%), 99.41 probes/s
- **Docker Socket Proxy API Latency:** p50 `10.0 ms` / p95 `14.0 ms`
- **Kubernetes CoreV1 API Latency:** p50 `19.0 ms` / p95 `23.0 ms`
- **Postgres Batch Insert Latency:** p50 `7.0 ms` / p95 `10.0 ms`
- **End-to-End Poll Cycle Latency:** p50 `33.0 ms` / p95 `40.0 ms`
- **Real Docker Crash & Auto-Restart (`dkmon-worker-02`):** `exited` -> `running/healthy` (restart API `219 ms`, full healthy recovery `5557.6 ms`)
- **6-Class Fault Detection Matrix:** `6/6` (100.0% accuracy, 100% precision/recall)
- **Circuit-Breaker Protection:** `3/3` restarts in window, `0` extra restarts after threshold, quarantined=`True`, Workflow 02 unquarantine=`True`
- **Security & Least-Privilege Gates:** all_passed=`True` (WF-02 bad token 401, bad HMAC 401, bad K8s Bearer 401, Docker Proxy `/images/json` 403, `/exec` 403, `/volumes` 403, `/info` 403)
- **Watchdog 503 Outage & Recovery:** detected HTTP `503` in `38.03 ms`, recovered HTTP `200` in `27.42 ms`
- **Total Footprint:** `8` containers, `813.91 MiB` RAM, `₱0/mo`
