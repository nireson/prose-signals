"""Regenerate docs/demo.gif, docs/screenshot.png and docs/cli.png.

Usage (needs ffmpeg on PATH and a Playwright Chromium build):

    uv run --with playwright==1.58.0 python scripts/make_demo.py
    # first time only, if Chromium is missing:
    uv run --with playwright==1.58.0 playwright install chromium

The script starts `prose-signals serve` on a spare local port, drives the page
with headless Chromium using only the bundled sample texts, and stitches the
frames into a GIF with ffmpeg. The terminal image is the CLI's own colored
output for a bundled sample, turned into HTML and screenshotted with the same
browser. Nothing outside the repo's own samples is used.
"""

from __future__ import annotations

import html
import io
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from prose_signals import analyze
from prose_signals.cli import render_report
from prose_signals.samples import load_sample

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
# 1000 px wide: GitHub's README column is about 880 px, so text stays readable when
# it scales down. Frames are cropped to the main grid (the header would otherwise
# repeat in every frame), so each one is WIDTH x FRAME_HEIGHT.
WIDTH, FRAME_HEIGHT = 1000, 700
VIEWPORT = {"width": WIDTH, "height": FRAME_HEIGHT + 220}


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


# xterm-256 colors used by the CLI, plus the basic level colors, on a dark terminal.
_ANSI = {
    "31": "#f0625a", "32": "#6cc070", "33": "#e5b740", "2": "#8c8c8c",
    "166": "#d7742a", "97": "#b48ee0", "71": "#5faf5f", "124": "#c0392b", "33x": "#3b9cff",
}  # fmt: skip


def ansi_to_html(text: str) -> str:
    """Turn the CLI's SGR codes into styled spans (only the codes the CLI emits)."""
    out: list[str] = []
    pos = 0
    for m in re.finditer(r"\033\[([0-9;]*)m", text):
        out.append(html.escape(text[pos : m.start()]))
        pos = m.end()
        codes = m.group(1).split(";")
        if codes == ["0"]:
            out.append("</span>")
            continue
        css = []
        if "1" in codes:
            css.append("font-weight:700")
        if "4" in codes:
            css.append("text-decoration:underline;text-underline-offset:3px")
        if "38" in codes:
            color = codes[codes.index("38") + 2]
            css.append(f"color:{_ANSI.get(color + 'x' if color == '33' else color, '#ddd')}")
        else:
            css.extend(f"color:{_ANSI[c]}" for c in codes if c in _ANSI)
        out.append(f'<span style="{";".join(css)}">')
    out.append(html.escape(text[pos:]))
    return "".join(out)


def cli_page() -> str:
    buf = io.StringIO()
    buf.write("$ prose-signals check --sample stock-explainer --highlight\n")
    report = analyze(load_sample("stock-explainer"))
    render_report(report, color=True, highlight=True, out=buf, width=88)
    body = ansi_to_html(buf.getvalue())
    return (
        "<!DOCTYPE html><meta charset=utf-8><body style='margin:0;background:#1e1e1e'>"
        "<pre style='margin:0;padding:18px 22px;color:#d4d4d4;"
        "font:13px/1.45 Menlo,Consolas,monospace;width:fit-content'>"
        f"{body}</pre>"
    )


class Recorder:
    def __init__(self, page: Page, folder: Path) -> None:
        self.page, self.folder, self.n = page, folder, 0
        # Where the main grid starts, below the page header.
        self.top = page.evaluate("document.querySelector('main').getBoundingClientRect().top")

    def hold(self, frames: int, top: bool = True) -> None:
        """Take one screenshot and repeat it ``frames`` times (2 frames = 1 second).

        ``top`` scrolls back up first so the header and verdict stay in frame; filter
        frames pass False to keep the page where the filter scrolled it.
        """
        if top:
            self.page.evaluate("window.scrollTo(0, 0)")
        # Keep the grid's top edge in frame; once the page scrolls past the header, crop from 0.
        y = max(0, self.top - self.page.evaluate("window.scrollY"))
        shot = self.folder / f"f{self.n:03d}.png"
        clip = {"x": 0, "y": y, "width": WIDTH, "height": FRAME_HEIGHT}
        self.page.screenshot(path=str(shot), clip=clip)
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
        rec.hold(3)

        # Paste-your-own beat: type the first two paragraphs of the formulaic sample.
        text = "\n\n".join(load_sample("stock-explainer").split("\n\n")[:2])
        page.click("#input")
        for end in range(90, len(text) + 90, 90):
            page.fill("#input", text[:end])
            rec.hold(1)
        rec.hold(2)
        page.click("#analyze")
        page.wait_for_selector(".card")
        page.wait_for_timeout(300)
        rec.hold(6)

        # Click a highlighted stock phrase to show the "why" panel and its passage.
        page.locator("mark.f-transitions").nth(3).click()
        page.wait_for_timeout(200)
        rec.hold(5)
        # The rhythm bar in the margin opens the note for the whole flat stretch.
        page.locator(".rbar").first.click()
        page.wait_for_timeout(200)
        rec.hold(5)
        page.keyboard.press("Escape")

        page.click('.sample[data-name="stock-explainer"]')
        page.wait_for_selector(".card")
        page.wait_for_timeout(300)
        rec.hold(5)
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=str(DOCS / "screenshot.png"))

        for key in ("burstiness", "transitions", "passive"):
            page.evaluate("window.scrollTo(0, 0)")
            page.click(f'.card[data-key="{key}"]')
            page.wait_for_timeout(900)  # let the smooth scroll to the first passage finish
            # The page only scrolls when the passage is off screen; the cropped frame is
            # shorter than the window, so center it explicitly.
            page.evaluate(
                "document.querySelector('#annotated mark')"
                "?.scrollIntoView({block: 'center', behavior: 'instant'})"
            )
            page.wait_for_timeout(200)
            rec.hold(5, top=False)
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

        term = browser.new_page(viewport={"width": 760, "height": 400}, device_scale_factor=1)
        term.set_content(cli_page())
        term.locator("pre").screenshot(path=str(DOCS / "cli.png"))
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
            palette = (
                "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                "[b][p]paletteuse=dither=none"
            )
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
    print(f"Wrote docs/demo.gif ({size / 1024:.0f} KB), docs/screenshot.png and docs/cli.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
