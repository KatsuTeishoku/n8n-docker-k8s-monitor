#!/usr/bin/env python3
"""Programmatic security & least-privilege verification for Project 13."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DK = ["docker"] if subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 else ["sudo", "docker"]


def main():
    checks = []
    compose_txt = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    gitignore_txt = (ROOT / ".gitignore").read_text(encoding="utf-8")

    ports_out = subprocess.check_output(DK + ["ps", "--filter", "name=dkmon-", "--format", "{{.Ports}}"], text=True)
    no_wildcard = "0.0.0.0:" not in ports_out
    checks.append({"check": "Loopback-only host port bindings (127.0.0.1)", "detail": "0 wildcard 0.0.0.0 bindings", "passed": no_wildcard})

    pg_ports = subprocess.check_output(DK + ["ps", "--filter", "name=^dkmon-postgres$", "--format", "{{.Ports}}"], text=True).strip()
    checks.append({"check": "Postgres internal dkmon_net only (no host port)", "detail": pg_ports or "internal only", "passed": "->" not in pg_ports})

    px_ports = subprocess.check_output(DK + ["ps", "--filter", "name=^dkmon-docker-proxy$", "--format", "{{.Ports}}"], text=True).strip()
    checks.append({"check": "Docker Socket Proxy internal dkmon_net only", "detail": px_ports or "internal only", "passed": "->" not in px_ports})

    lp_flags = all(f'{k}: "0"' in compose_txt for k in ("EXEC", "IMAGES", "VOLUMES", "NETWORKS", "BUILD", "SYSTEM", "SWARM", "SECRETS"))
    checks.append({"check": "Docker Socket Proxy disables EXEC/IMAGES/VOLUMES/SYSTEM/SECRETS", "detail": "All 8 dangerous APIs set to 0", "passed": lp_flags})

    env_path = ROOT / ".env"
    env_mode = oct(env_path.stat().st_mode & 0o777) if env_path.exists() else "missing"
    checks.append({"check": ".env gitignored and chmod 600", "detail": f"gitignore={('.env' in gitignore_txt)}, mode={env_mode}", "passed": ".env" in gitignore_txt and env_mode == "0o600"})

    gf_ok = 'GF_AUTH_ANONYMOUS_ENABLED: "false"' in compose_txt and 'GF_USERS_ALLOW_SIGN_UP: "false"' in compose_txt
    checks.append({"check": "Grafana anonymous access & signup disabled", "detail": "ANONYMOUS=false, SIGN_UP=false", "passed": gf_ok})

    bench_path = ROOT / "benchmarks/benchmark-results.json"
    sec_live = False
    if bench_path.exists():
        b = json.loads(bench_path.read_text(encoding="utf-8"))
        sec_live = bool(b.get("security_tests", {}).get("all_passed"))
    checks.append({"check": "Live auth & proxy 401/403 gates verified", "detail": f"all_passed={sec_live}", "passed": sec_live})

    cb_live = False
    if bench_path.exists():
        b = json.loads(bench_path.read_text(encoding="utf-8"))
        cb_live = bool(b.get("circuit_breaker", {}).get("passed"))
    checks.append({"check": "Circuit-breaker quarantine prevents restart storms", "detail": f"passed={cb_live}", "passed": cb_live})

    out = {"passed": sum(1 for c in checks if c["passed"]), "total": len(checks), "all_passed": all(c["passed"] for c in checks), "checks": checks}
    (ROOT / "benchmarks/security-checklist.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[security] {out['passed']}/{out['total']} checks passed")
    if not out["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
