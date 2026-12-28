#!/usr/bin/env python3
"""Lightweight monitored Docker target workload with controllable health and crash endpoints."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

WORKLOAD_NAME = os.environ.get("WORKLOAD_NAME", "dkmon-target")
WORKLOAD_ROLE = os.environ.get("WORKLOAD_ROLE", "service")
START_TIME = time.time()
STATE = {"healthy": True, "reason": "ok"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            code = 200 if STATE["healthy"] else 503
            self._send(code, {
                "workload": WORKLOAD_NAME,
                "role": WORKLOAD_ROLE,
                "healthy": STATE["healthy"],
                "reason": STATE["reason"],
                "uptime_sec": round(time.time() - START_TIME, 2),
            })
        elif self.path == "/status":
            self._send(200, {
                "workload": WORKLOAD_NAME,
                "role": WORKLOAD_ROLE,
                "healthy": STATE["healthy"],
                "reason": STATE["reason"],
                "pid": os.getpid(),
                "uptime_sec": round(time.time() - START_TIME, 2),
            })
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self):
        if self.path == "/unhealthy":
            STATE["healthy"] = False
            STATE["reason"] = "injected_unhealthy_probe"
            self._send(200, {"ok": True, "healthy": False})
        elif self.path == "/healthy":
            STATE["healthy"] = True
            STATE["reason"] = "ok"
            self._send(200, {"ok": True, "healthy": True})
        elif self.path == "/crash":
            self._send(200, {"ok": True, "action": "crashing_with_exit_1"})
            def _boom():
                time.sleep(0.15)
                os._exit(1)
            threading.Thread(target=_boom, daemon=True).start()
        else:
            self._send(404, {"error": "not_found"})


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
