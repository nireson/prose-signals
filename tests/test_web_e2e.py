"""End to end: the web page in headless Chromium against a live server.

Skipped when Chromium for Playwright isn't installed, unless PROSE_SIGNALS_E2E=1
(CI sets it, so a broken browser setup fails there instead of skipping).
Install once with: uv run playwright install chromium
"""

from __future__ import annotations

import os
import socket
import threading
import time
from collections.abc import Iterator

import pytest

pytestmark = pytest.mark.e2e

sync_api = pytest.importorskip("playwright.sync_api")
uvicorn = pytest.importorskip("uvicorn")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    port = _free_port()
    config = uvicorn.Config("prose_signals.api:app", host="127.0.0.1", port=port, log_level="error")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not srv.started and time.time() < deadline:
        time.sleep(0.05)
    assert srv.started, "server did not start"
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser() -> Iterator[object]:
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:  # browser binary missing
            if os.environ.get("PROSE_SIGNALS_E2E") == "1":
                raise
            pytest.skip(f"Chromium for Playwright is not installed: {exc}".splitlines()[0])
        yield b
        b.close()


def _page(browser, server: str, path: str = "/", **ctx):
    context = browser.new_context(**ctx)
    page = context.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(server + path)
    return page, errors


def test_default_sample_is_a_real_text_and_shows_its_source(browser, server) -> None:
    page, errors = _page(browser, server)
    page.wait_for_selector(".card")
    current = page.locator('.sample[aria-current="true"]')
    assert current.get_attribute("data-name") == "evening-star-1900-galveston"
    prov = page.locator("#provenance")
    assert prov.is_visible()
    assert "HUMAN-WRITTEN" in prov.inner_text()
    assert "Chronicling America" in prov.inner_text()
    # The known false positive on 1900 news copy shows as a high passive-voice card.
    passive = page.locator('.card[data-key="passive"]')
    assert "high" in passive.locator(".badge").inner_text()
    assert errors == []


def test_pick_a_model_draft_and_click_a_highlight(browser, server) -> None:
    page, errors = _page(browser, server)
    page.wait_for_selector(".card")
    page.locator("#samples-box > summary").click()
    page.click('.sample[data-name="noaa-2021-hurricane-season-qwen"]')
    page.wait_for_function(
        "document.querySelector('#provenance').innerText.includes('MODEL OUTPUT')"
    )
    page.wait_for_selector("#annotated mark")
    assert "qwen3.5:9b" in page.locator("#provenance").inner_text()
    page.locator("#annotated mark").first.click()
    box = page.locator("#selected")
    box.wait_for(state="visible")
    assert box.inner_text().strip()
    assert errors == []


def test_every_sample_button_is_listed(browser, server) -> None:
    from prose_signals.samples import list_samples

    page, errors = _page(browser, server)
    page.wait_for_selector(".sample", state="attached")
    names = page.eval_on_selector_all(".sample", "els => els.map(e => e.dataset.name)")
    assert names == list(list_samples())
    assert errors == []


def test_phone_width_has_no_sideways_scroll(browser, server) -> None:
    page, errors = _page(
        browser, server, viewport={"width": 390, "height": 844}, device_scale_factor=2
    )
    page.wait_for_selector(".card")
    overflow = "document.documentElement.scrollWidth - window.innerWidth"
    assert page.evaluate(overflow) <= 0
    # Still none with the sample list and the provenance details open.
    page.locator("#samples-box > summary").click()
    page.locator("#provenance summary").click()
    assert page.evaluate(overflow) <= 0
    page.click('.sample[data-name="nps-yellowstone-hydrothermal-qwen"]')
    page.wait_for_function("document.querySelector('#provenance').innerText.includes('MODEL')")
    page.locator("#provenance summary").click()
    assert page.evaluate(overflow) <= 0
    assert errors == []
