#!/usr/bin/env python3
"""Record the portfolio demo with Edge via Playwright, then build demo.mp4 and demo.gif."""
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo")
RAW = os.path.join(DEMO, "raw")
os.makedirs(RAW, exist_ok=True)
URL = os.environ.get("OPS_URL", "http://127.0.0.1:8098")
EDGE = os.environ.get("EDGE", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

urllib.request.urlopen(urllib.request.Request(URL + "/api/reset", data=b"{}", method="POST", headers={"Content-Type": "application/json"}), timeout=20)

TITLE = """<html><body style="margin:0;background:#fff;font-family:Segoe UI,Helvetica,Arial;display:flex;align-items:center;justify-content:center;height:100vh">
<div style="border-left:10px solid #111;padding-left:36px;max-width:980px">
<div style="font-size:16px;color:#555;letter-spacing:2px">PROJECT 6 · v1.0.1 · DEMO</div>
<div style="font-size:42px;font-weight:700;color:#111;margin:10px 0">Error Handling and Monitoring</div>
<div style="font-size:20px;color:#333">Retry → Postgres log → sheet row → Slack or Telegram</div>
<div style="font-size:16px;color:#666;margin-top:16px">Windows 11 · Docker · self-hosted n8n · $0</div>
</div></body></html>"""


def main() -> None:
    marks = {}
    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EDGE, headless=True, args=["--disable-gpu"])
        context = browser.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=RAW, record_video_size={"width": 1280, "height": 720})
        context.add_init_script("localStorage.setItem('ops-theme','light')")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_content(TITLE)
        page.wait_for_timeout(2000)
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(DEMO, "01-form.png"))

        def run(button, word, shot):
            before = page.inner_text("#attempts")
            page.click("#" + button)
            page.wait_for_function(
                """([before, word]) => {
                    const now = document.querySelector('#attempts').innerText;
                    const state = document.querySelector('#state').textContent.trim().toUpperCase();
                    return now !== before && now.length > 0 && state === word;
                }""",
                arg=[before, word],
                timeout=15000,
            )
            page.wait_for_timeout(1400)
            page.screenshot(path=os.path.join(DEMO, shot))

        marks["ok"] = time.time() - t0
        run("ex-ok", "SUCCEEDED", "02-success.png")
        marks["transient"] = time.time() - t0
        run("ex-transient", "SUCCEEDED", "03-recovered.png")
        marks["dead"] = time.time() - t0
        run("ex-permanent", "DEAD", "04-dead-letter.png")
        marks["critical"] = time.time() - t0
        run("ex-critical", "DEAD", "05-external-error.png")
        page.wait_for_timeout(1400)
        marks["end"] = time.time() - t0
        video = page.video.path()
        context.close()
        browser.close()
        assert not errors, errors
    src = os.path.join(RAW, "demo-raw.webm")
    if os.path.exists(src):
        os.remove(src)
    shutil.move(video, src)
    mp4 = os.path.join(DEMO, "demo.mp4")
    gif = os.path.join(DEMO, "demo.gif")
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or r"C:\Program Files\ImageMagick-7.1.0-Q16-HDRI\ffmpeg.exe"
    dur = media_duration(ff, src)
    speed = max(1.0, dur / 42.0)
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-vf", f"setpts=PTS/{speed:.3f},fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-movflags", "+faststart", "-an", mp4], check=True)
    mdur = media_duration(ff, mp4)
    gspeed = max(1.0, mdur / 12.0)
    pal = os.path.join(RAW, "palette.png")
    vf = f"setpts=PTS/{gspeed:.3f},fps=8,scale=880:-1:flags=lanczos"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", mp4, "-vf", vf + ",palettegen=max_colors=64:stats_mode=diff", pal], check=True)
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", mp4, "-i", pal, "-lavfi", vf + " [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", gif], check=True)
    print(json.dumps({"raw_s": round(dur, 1), "mp4_s": round(mdur, 1), "marks_s": {k: round(v, 1) for k, v in marks.items()}}))


def media_duration(ff: str, path: str) -> float:
    probe = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True)
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", probe.stderr)
    if not match:
        raise SystemExit(probe.stderr[-800:])
    return int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))


if __name__ == "__main__":
    main()
