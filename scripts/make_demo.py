"""Regenerate the demo media in docs/ from the bundled real samples.

    uv run python scripts/make_demo.py
    # first time only, if Chromium is missing:
    uv run playwright install chromium

Writes:

- docs/demo.gif: the web page on the 1900 Evening Star story (human, public
  domain) and the qwen3.5:9b draft on the same topic, then the SBA business-plan
  page with the example house phrase list, then a model draft the signals miss.
  Each frame carries a caption strip added for the demo; it is not part of the page.
- docs/screenshot.png: the page as it opens, on the default sample (the 1900 story).
- docs/mobile.png: the same page in a 390 px wide phone viewport.
- docs/cli.png: the CLI's own colored output for the 1900 model draft, turned into
  HTML and screenshotted with the same browser.

Needs ffmpeg on PATH and Playwright's Chromium. The script starts the app on a
spare local port and uses only the samples shipped in the package; nothing is
downloaded. Sources and credits for the texts: SOURCES.md.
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
from prose_signals.cli import render_report, sample_banner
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


CLI_SAMPLE = "evening-star-1900-galveston-qwen"


def cli_page() -> str:
    buf = io.StringIO()
    buf.write(f"$ prose-signals check --sample {CLI_SAMPLE}\n")
    buf.write(sample_banner(CLI_SAMPLE) + "\n\n")
    report = analyze(load_sample(CLI_SAMPLE))
    render_report(report, color=True, highlight=False, out=buf, width=96)
    body = ansi_to_html(buf.getvalue())
    return (
        "<!DOCTYPE html><meta charset=utf-8><body style='margin:0;background:#1e1e1e'>"
        "<pre style='margin:0;padding:18px 22px;color:#d4d4d4;"
        "font:13px/1.45 Menlo,Consolas,monospace;width:fit-content'>"
        f"{body}</pre>"
    )


# A caption strip fixed to the bottom edge of the cropped frame. Removed after each shot.
_CAPTION_JS = """({text, bottom}) => {
  let c = document.getElementById('demo-caption');
  if (!text) { if (c) c.remove(); return; }
  if (!c) {
    c = document.createElement('div');
    c.id = 'demo-caption';
    c.style.cssText = 'position:fixed;left:0;right:0;z-index:99;padding:9px 22px;'
      + 'background:#1f2328;color:#fff;border-top:3px solid #e5b740;'
      + 'font:15px/1.35 -apple-system,Segoe UI,Helvetica,Arial,sans-serif';
    document.body.appendChild(c);
  }
  c.textContent = text;
  c.style.top = (bottom - c.offsetHeight) + 'px';
}"""


class Recorder:
    """Screenshots plus how long each one stays on screen.

    Each frame carries its own duration, so typing can run quickly while holds
    are a single frame of a second or two (smaller and smoother than repeating
    one frame at a fixed rate).
    """

    def __init__(self, page: Page, folder: Path) -> None:
        self.page, self.folder = page, folder
        self.frames: list[tuple[Path, float]] = []
        # Where the main grid starts, below the page header.
        self.top = page.evaluate("document.querySelector('main').getBoundingClientRect().top")

    def hold(self, seconds: float, caption: str = "", top: bool = True) -> None:
        """Take one screenshot and show it for ``seconds``.

        ``caption`` is drawn as a strip along the bottom of the frame (a demo
        overlay, not part of the page). ``top`` scrolls back up first so the header
        and verdict stay in frame; filter frames pass False to keep the page where
        the filter scrolled it.
        """
        if top:
            self.page.evaluate("window.scrollTo(0, 0)")
        # Keep the grid's top edge in frame; once the page scrolls past the header, crop from 0.
        y = max(0, self.top - self.page.evaluate("window.scrollY"))
        self.page.evaluate(_CAPTION_JS, {"text": caption, "bottom": y + FRAME_HEIGHT})
        shot = self.folder / f"f{len(self.frames):03d}.png"
        clip = {"x": 0, "y": y, "width": WIDTH, "height": FRAME_HEIGHT}
        self.page.screenshot(path=str(shot), clip=clip)
        self.page.evaluate(_CAPTION_JS, {"text": "", "bottom": 0})
        self.frames.append((shot, seconds))

    def concat_list(self) -> Path:
        """An ffmpeg concat-demuxer list with a duration per frame."""
        lines = [f"file '{path.name}'\nduration {secs:.2f}" for path, secs in self.frames]
        # The demuxer ignores the last duration unless the last file is listed again.
        lines.append(f"file '{self.frames[-1][0].name}'")
        out = self.folder / "frames.txt"
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return out


HUMAN = "evening-star-1900-galveston"
MODEL = "evening-star-1900-galveston-qwen"


def _open_sample(page: Page, name: str) -> None:
    page.goto(page.url.split("?")[0] + f"?sample={name}")
    page.wait_for_selector(".card")
    page.wait_for_timeout(400)


def _reveal(page: Page, selector: str, below_top: int = 90) -> None:
    """Scroll so ``selector`` sits ``below_top`` px under the top of the cropped frame."""
    page.evaluate(
        """([sel, gap]) => {
          const r = document.querySelector(sel).getBoundingClientRect();
          window.scrollTo({top: Math.max(0, window.scrollY + r.top - gap), behavior: 'instant'});
        }""",
        [selector, below_top],
    )
    page.wait_for_timeout(200)


def record(base: str, frames: Path) -> Path:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        page.goto(base)
        # The page opens on the default sample (the 1900 story), already analyzed.
        page.wait_for_selector(".card")
        page.wait_for_timeout(400)
        page.screenshot(path=str(DOCS / "screenshot.png"))
        rec = Recorder(page, frames)

        # First frame: finished results. GitHub shows only the first frame to visitors
        # with reduced motion turned on, and link previews often do the same.
        rec.hold(
            3.5,
            "Human, 1900: Evening Star news story (Library of Congress). "
            "Passive voice flags high, a false positive.",
        )
        page.locator('mark[data-spans^="passive:"]').nth(1).click()
        page.wait_for_timeout(250)
        _reveal(page, "#selected", 380)
        rec.hold(
            3.0,
            "Click a highlight to see why. Newspapers wrote this way in 1900: "
            "read it, then dismiss the flag.",
            top=False,
        )
        page.keyboard.press("Escape")

        _open_sample(page, MODEL)
        rec.hold(
            3.5,
            "Same topic, drafted by qwen3.5:9b (unedited model output). "
            "Rhythm and stock phrases stand out too.",
        )
        page.locator("mark.f-transitions").first.click()
        page.wait_for_timeout(250)
        rec.hold(3.0, "A stock phrase in the model draft, with the note on why it was flagged.")
        page.keyboard.press("Escape")
        page.evaluate("window.scrollTo(0, 0)")
        page.click('.card[data-key="burstiness"]')
        page.wait_for_timeout(900)  # let the smooth scroll to the first passage finish
        _reveal(page, "#annotated .rbar", 60)
        rec.hold(
            2.5, "Rhythm alone: a run of sentences that are all about the same length.", top=False
        )
        page.click('.card[data-key="burstiness"]')

        # A real government page with an example house phrase list.
        _open_sample(page, "sba-business-plan")
        rec.hold(2.5, "Human: SBA business-plan guide. The built-in phrase list finds nothing.")
        page.click(".try-list")
        page.wait_for_selector('.card[data-key="transitions"] .badge.medium')
        page.wait_for_timeout(300)
        rec.hold(
            3.0,
            "With an example house list (examples/house-phrases.txt), "
            "its jargon shows: stock phrases go low to medium.",
        )
        page.fill("#phrases", "")

        # End on a miss, so the demo doesn't oversell the signals.
        _open_sample(page, "coulter-1900-galveston-qwen")
        rec.hold(
            3.5,
            "A miss: this qwen3.5:9b draft trips nothing. "
            "No flag doesn't mean a person wrote it.",
        )

        phone = browser.new_page(
            viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True
        )
        phone.goto(base)
        phone.wait_for_selector(".card")
        phone.wait_for_timeout(400)
        width = phone.evaluate("document.documentElement.scrollWidth")
        if width > 390:
            raise SystemExit(f"Page scrolls sideways at 390 px (scrollWidth {width}).")
        phone.screenshot(path=str(DOCS / "mobile.png"))

        term = browser.new_page(viewport={"width": 860, "height": 400}, device_scale_factor=1)
        term.set_content(cli_page())
        term.locator("pre").screenshot(path=str(DOCS / "cli.png"))
        browser.close()
        return rec.concat_list()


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
            listing = record(base, frames)
            palette = (
                "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                "[b][p]paletteuse=dither=none"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-vf", palette, "-fps_mode", "vfr",
                    str(DOCS / "demo.gif"),
                ],
                check=True,
            )  # fmt: skip
    finally:
        server.terminate()
        server.wait(timeout=10)
    size = (DOCS / "demo.gif").stat().st_size
    print(
        f"Wrote docs/demo.gif ({size / 1024:.0f} KB), docs/screenshot.png, docs/mobile.png "
        "and docs/cli.png"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
