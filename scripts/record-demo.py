#!/usr/bin/env python3
"""
Records a 1280x720 Playwright portfolio demo for Project 13 touring:
  1. Control UI, HMAC Alert Sink & K8s CoreV1 Simulator (127.0.0.1:8103)
  2. Grafana Docker & Kubernetes Status Dashboard (127.0.0.1:3005)
  3. Standalone n8n Active Workflow 01 Canvas (127.0.0.1:5683)
Outputs demo/demo.mp4 (H.264 yuv420p), demo/demo.gif (<5 MiB), and demo/screenshots/*.png.
"""
import os
import shutil
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo"
SHOTS_DIR = DEMO_DIR / "screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR = DEMO_DIR / "_tmp_video"
if TMP_DIR.exists():
    shutil.rmtree(TMP_DIR)
TMP_DIR.mkdir(parents=True, exist_ok=True)


def load_env():
    env = dict(os.environ)
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        env[k.strip()] = v.strip()
    return env


ENV = load_env()
UI_URL = f"http://127.0.0.1:{ENV.get('CONTROL_UI_HOST_PORT', '8103')}"
GRAFANA_URL = f"http://127.0.0.1:{ENV.get('GRAFANA_HOST_PORT', '3005')}"
N8N_URL = f"http://127.0.0.1:{ENV.get('N8N_HOST_PORT', '5683')}"


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path="/usr/bin/google-chrome")
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(TMP_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        # 1. Control UI & Alert Sink
        page.goto(UI_URL, wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(SHOTS_DIR / "control-ui.png"))
        # Trigger a live poll from the UI toolbar
        page.get_by_text("Trigger Poll (WF-01)").click()
        page.wait_for_timeout(2000)
        page.mouse.wheel(0, 320)
        page.wait_for_timeout(1500)
        page.mouse.wheel(0, -320)
        page.wait_for_timeout(1000)

        # 2. Grafana Dashboard (sign in cleanly)
        page.goto(f"{GRAFANA_URL}/login", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(800)
        if page.locator("input[name='user']").count() > 0:
            page.fill("input[name='user']", ENV.get("GRAFANA_ADMIN_USER", "admin"))
            page.fill("input[name='password']", ENV["GRAFANA_ADMIN_PASSWORD"])
            page.click("button[type='submit']")
            page.wait_for_timeout(2500)
        page.goto(f"{GRAFANA_URL}/d/dkmon-status-overview?kiosk", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(SHOTS_DIR / "grafana-dashboard.png"))
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(2000)
        page.mouse.wheel(0, -420)
        page.wait_for_timeout(1000)

        # 3. n8n Workflow 01 Canvas (ensure owner exists, then authenticate session cookie via /rest/login)
        owner_email = ENV.get("N8N_OWNER_EMAIL", "admin@dkmon.local")
        owner_pw = ENV["N8N_OWNER_PASSWORD"]
        if not any(ch.isdigit() for ch in owner_pw):
            owner_pw = owner_pw + "9"
        context.request.post(
            f"{N8N_URL}/rest/owner/setup",
            data={"email": owner_email, "firstName": "Jhaycee", "lastName": "Acain", "password": owner_pw},
        )
        context.request.post(
            f"{N8N_URL}/rest/login",
            data={"emailOrLdapLoginId": owner_email, "password": owner_pw},
        )
        page.goto(f"{N8N_URL}/workflow/dkmon-wf-01", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(3500)
        # Fit view if zoom-to-fit button is present
        fit_btn = page.locator("[data-test-id='zoom-to-fit']").first
        if fit_btn.count() > 0:
            try:
                fit_btn.click()
                page.wait_for_timeout(800)
            except Exception:
                pass
        page.screenshot(path=str(SHOTS_DIR / "n8n-workflow.png"))
        page.wait_for_timeout(2000)

        video_path = page.video.path()
        context.close()
        browser.close()

    mp4_path = DEMO_DIR / "demo.mp4"
    gif_path = DEMO_DIR / "demo.gif"
    palette_path = TMP_DIR / "palette.png"

    subprocess.check_call([
        "ffmpeg", "-y", "-i", str(video_path),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "23", "-movflags", "+faststart",
        str(mp4_path)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    subprocess.check_call([
        "ffmpeg", "-y", "-i", str(mp4_path),
        "-vf", "fps=8,scale=960:-1:flags=lanczos,palettegen=stats_mode=diff",
        str(palette_path)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    subprocess.check_call([
        "ffmpeg", "-y", "-i", str(mp4_path), "-i", str(palette_path),
        "-lavfi", "fps=8,scale=960:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3",
        str(gif_path)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print(f"[demo] Recorded demo.mp4 ({mp4_path.stat().st_size / 1024:.1f} KiB) and demo.gif ({gif_path.stat().st_size / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
