#!/usr/bin/env python3
"""Render the monochrome SVG diagrams to PNG with Edge."""
import os
import subprocess
from pathlib import Path

EDGE = os.environ.get("EDGE", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "diagrams"
for svg in sorted(OUT.glob("*.svg")):
    png = svg.with_suffix(".png")
    uri = svg.resolve().as_uri()
    subprocess.run(
        [EDGE, "--headless", "--disable-gpu", f"--screenshot={png}", "--window-size=1600,980", "--hide-scrollbars", uri],
        check=True,
        timeout=60,
    )
    print(png.name, png.stat().st_size)
