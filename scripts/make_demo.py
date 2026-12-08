"""Regenerate docs/demo.gif and docs/screenshot.png from the running web demo.

Usage (needs ffmpeg on PATH and a Playwright Chromium build):

    uv run --with playwright==1.58.0 python scripts/make_demo.py
    # first time only, if Chromium is missing:
    uv run --with playwright==1.58.0 playwright install chromium

The script starts `prose-signals serve` on a spare local port, drives the page
with headless Chromium using only the bundled sample texts, and stitches the
frames into a GIF with ffmpeg. Nothing outside the repo's own samples is used.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
VIEWPORT = {"width": 1100, "height": 760}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(url: str, seconds: float = 20) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except OSError:
            time.sleep(0.2)
    raise SystemExit(f"Server did not start at {url}")


class Recorder:
    def __init__(self, page: Page, folder: Path) -> None:
        self.page, self.folder, self.n = page, folder, 0

    def hold(self, frames: int) -> None:
        """Take one screenshot and repeat it ``frames`` times (2 frames = 1 second)."""
        self.page.evaluate("window.scrollTo(0, 0)")  # keep the header and verdict in frame
        shot = self.folder / f"f{self.n:03d}.png"
        self.page.screenshot(path=str(shot))
        self.n += 1
        for _ in range(frames - 1):
            shutil.copy(shot, self.folder / f"f{self.n:03d}.png")
            self.n += 1


def record(base: str, frames: Path) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        page.goto(base)
        page.wait_for_selector(".sample")
        rec = Recorder(page, frames)
        rec.hold(4)

        page.click('.sample[data-name="stock-explainer"]')
        page.wait_for_selector(".card")
        page.wait_for_timeout(300)
        rec.hold(7)
        page.screenshot(path=str(DOCS / "screenshot.png"))

        # Click a highlighted stock phrase to show the "why" panel.
        page.locator("mark.f-transitions").nth(4).click()
        page.wait_for_timeout(200)
        rec.hold(5)

        for key in ("burstiness", "transitions", "passive"):
            page.click(f'.card[data-key="{key}"]')
            page.wait_for_timeout(200)
            rec.hold(5)
        page.click('.card[data-key="passive"]')

        page.click('.sample[data-name="agency-memo"]')
        page.wait_for_selector(".card")
        page.wait_for_timeout(300)
        rec.hold(7)

        # End on the human field notes, where nothing fires.
        page.click('.sample[data-name="field-notes"]')
        page.wait_for_selector(".card")
        page.wait_for_timeout(300)
        rec.hold(7)
        browser.close()


def main() -> int:
    if shutil.which("ffmpeg") is None:
        print("ffmpeg is required on PATH.", file=sys.stderr)
        return 1
    DOCS.mkdir(exist_ok=True)
    port = free_port()
    base = f"http://127.0.0.1:{port}/"
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "prose_signals.api:app", "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_for(base + "api/health")
        with tempfile.TemporaryDirectory() as tmp:
            frames = Path(tmp)
            record(base, frames)
            palette = "split[a][b];" "[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=none"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-framerate", "2",
                    "-i", str(frames / "f%03d.png"), "-vf", palette,
                    str(DOCS / "demo.gif"),
                ],
                check=True,
            )  # fmt: skip
    finally:
        server.terminate()
        server.wait(timeout=10)
    size = (DOCS / "demo.gif").stat().st_size
    print(f"Wrote docs/demo.gif ({size / 1024:.0f} KB) and docs/screenshot.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
