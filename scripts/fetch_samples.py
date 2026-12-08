"""Download the human-written samples again from their sources and check them.

    uv run python scripts/fetch_samples.py            # download, then check
    uv run python scripts/fetch_samples.py --offline  # only check the shipped hashes

Two checks, for each of the 9 human texts:

1. Hash. The shipped file in src/prose_signals/samples/human/ must match its line
   in samples/SHA256SUMS. This needs no network.
2. Source. The script downloads the source (the dated Wayback snapshot or the
   original URL recorded in samples/catalog.json, with retries and a Wayback
   fallback) and confirms every paragraph of the shipped excerpt appears in it,
   after the disclosed edits are undone and quotes and spaces are normalized.
   For the Project Gutenberg texts it also rebuilds the excerpt from the book
   file and compares it byte for byte.

The 1900 Evening Star text is the exception: its OCR was corrected by hand against
the page scan, so the script can only report how close the raw OCR is (a
similarity ratio), not match it exactly. SOURCES.md lists the corrections.

Downloads go to a cache folder outside git (default: .cache/sources, ignored).
Nothing is downloaded with --offline. Standard library only. If your network
inspects HTTPS with its own certificate, run it with the OS trust store:

    uv run --with truststore python scripts/fetch_samples.py
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "src" / "prose_signals" / "samples"
USER_AGENT = "prose-signals-fetch/0.1 (sample verification script)"

# How each text is cut from its source. "start"/"end" are markers in the source
# (end inclusive). "undo" reverses a disclosed edit so the shipped text can be found
# in the source: (shipped form, source form).
RECIPES: dict[str, dict] = {
    "noaa-2021-hurricane-season": {"kind": "html"},
    "nasa-2021-osiris-rex": {"kind": "wp-json"},
    "nps-yellowstone-hydrothermal": {"kind": "html"},
    "usda-leftovers": {"kind": "html"},
    "sba-business-plan": {"kind": "html", "skip_headings": True},
    "evening-star-1900-galveston": {"kind": "alto"},
    "coulter-1900-galveston": {
        "kind": "gutenberg",
        "start": "The frightful West Indian hurricane",
        "end": "destroyed an entire family at once.",
    },
    "bly-1887-ten-days": {
        "kind": "gutenberg",
        "start": "On the 22d of September",
        "end": "I think my editor had less.",
        "undo": [("by the World if", "by the _World_ if")],
    },
    "stevenson-1877-idlers": {
        "kind": "gutenberg",
        "start": "JUST now, when every one is bound",
        "end": "have been to Richmond.",
        "undo": [("of lèse-respectability", "of _lèse_-respectability")],
    },
}


class _Text(HTMLParser):
    """HTML to paragraphs: block tags become blank lines; scripts and chrome are dropped."""

    BLOCK = frozenset({"p", "h1", "h2", "h3", "h4", "li", "br", "div", "tr", "td"})
    SKIP = frozenset({"script", "style", "noscript", "svg"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.out.append(data)


def html_to_text(markup: str) -> str:
    parser = _Text()
    parser.feed(markup)
    return "".join(parser.out)


def norm(text: str) -> str:
    """Compare text, not typography: one kind of quote, dash and space."""
    text = unicodedata.normalize("NFKC", html.unescape(text))
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-")):
        text = text.replace(a, b)
    text = text.replace("­", "")
    return re.sub(r"\s+", " ", text).strip().lower()


def _use_os_trust_store() -> None:
    try:
        import truststore
    except ImportError:
        return
    truststore.inject_into_ssl()


def fetch(urls: list[str], cache: Path, retries: int = 3) -> tuple[str, str]:
    """Return (url used, body) for the first URL that answers, trying each a few times."""
    cache.mkdir(parents=True, exist_ok=True)
    errors = []
    for url in urls:
        key = cache / (hashlib.sha256(url.encode()).hexdigest()[:20] + ".cache")
        if key.exists():
            return url, key.read_text(encoding="utf-8")
        for attempt in range(retries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    body = resp.read().decode("utf-8", errors="replace")
                key.write_text(body, encoding="utf-8")
                return url, body
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                errors.append(f"{url}: {exc}")
                if isinstance(exc, urllib.error.HTTPError) and exc.code in (403, 404, 410):
                    break  # retrying won't help; try the next URL
                time.sleep(2 * (attempt + 1))
        print(
            f"        could not get {url} ({errors[-1].split(': ', 1)[-1]}); trying the next copy"
        )
    raise RuntimeError("could not download any source. " + " | ".join(errors[-3:]))


def wayback_fallback(url: str) -> str:
    """The Wayback Machine's closest pre-2023 copy, for when the original has moved."""
    return f"https://web.archive.org/web/2022id_/{url}"


def source_urls(entry: dict) -> list[str]:
    urls = [entry["copy_used"]]
    if "web.archive.org" in entry["copy_used"]:
        # The id_ form serves the page as archived, without the Wayback toolbar.
        urls[0] = re.sub(r"/web/(\d+)/", r"/web/\1id_/", entry["copy_used"])
        urls.append(entry["url"])
    else:
        urls.append(wayback_fallback(entry["copy_used"]))
    return urls


def paragraphs(text: str, skip_headings: bool = False) -> list[str]:
    out = []
    for p in re.split(r"\n\s*\n", text):
        p = p.strip()
        if not p:
            continue
        if p.startswith("## "):
            if skip_headings:
                continue  # these were section labels, reworded into headings
            p = p[3:]
        if p.startswith("- "):
            p = p[2:]
        out.append(p)
    return out


def gutenberg_excerpt(book: str, start: str, end: str) -> str:
    book = book.replace("\r\n", "\n")

    def find(marker: str, pos: int = 0) -> re.Match[str]:
        # Markers may span one of the book's hard line wraps.
        found = re.compile(r"\s+".join(map(re.escape, marker.split()))).search(book, pos)
        if not found:
            raise ValueError(f"marker not found in the book: {marker!r}")
        return found

    first = find(start)
    last = find(end, first.start())
    keep = []
    for para in re.split(r"\n\s*\n", book[first.start() : last.end()]):
        para = re.sub(r"\s+", " ", " ".join(line.strip() for line in para.split("\n"))).strip()
        if para and not para.startswith("[Illustration"):
            keep.append(para)
    return "\n\n".join(keep) + "\n"


def alto_text(xml: str) -> str:
    """The plain OCR text of an ALTO XML page, word by word."""
    words = re.findall(r'<String[^>]*CONTENT="([^"]*)"', xml)
    return html.unescape(" ".join(words))


def check_hashes() -> bool:
    ok = True
    for line in (SAMPLES / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(maxsplit=1)
        actual = hashlib.sha256((SAMPLES / rel).read_bytes()).hexdigest()
        if actual != digest:
            print(f"HASH MISMATCH  {rel}")
            ok = False
    print("Hashes: all shipped sample files match SHA256SUMS." if ok else "Hashes: mismatch.")
    return ok


def check_source(entry: dict, cache: Path) -> bool:
    name = entry["name"]
    recipe = RECIPES[name]
    shipped = (SAMPLES / "human" / f"{name}.txt").read_text(encoding="utf-8")
    undone = shipped
    for ours, theirs in recipe.get("undo", []):
        undone = undone.replace(ours, theirs)
    try:
        url, body = fetch(source_urls(entry), cache)
    except RuntimeError as exc:
        print(f"ERROR   {name}: {exc}")
        return False

    kind = recipe["kind"]
    if kind == "gutenberg":
        try:
            rebuilt = gutenberg_excerpt(body, recipe["start"], recipe["end"])
        except ValueError as exc:
            print(f"DIFF    {name}: {exc} ({url})")
            return False
        same = rebuilt == undone
        verdict = "rebuilt, identical" if same else "rebuilt, DIFFERS"
        print(f"{'OK' if same else 'DIFF':<7} {name}: {verdict} ({url})")
        return same
    if kind == "alto":
        ocr = norm(alto_text(body))
        mine = norm(" ".join(paragraphs(shipped)))
        ratio = difflib.SequenceMatcher(None, mine, ocr, autojunk=False).find_longest_match(
            0, len(mine), 0, len(ocr)
        )
        # Score against the matching stretch of the page, not the whole page.
        lo = max(0, ratio.b - ratio.a - 200)
        window = ocr[lo : lo + len(mine) + 400]
        sim = difflib.SequenceMatcher(None, mine, window, autojunk=False).ratio()
        print(
            f"{'OK' if sim > 0.85 else 'CHECK':<7} {name}: hand-corrected OCR, "
            f"{sim:.0%} similar to the raw OCR ({url})"
        )
        return sim > 0.85
    if kind == "wp-json":
        body = json.loads(body)["content"]["rendered"]
    source = norm(html_to_text(body))
    paras = paragraphs(undone, skip_headings=recipe.get("skip_headings", False))
    missing = [p for p in paras if norm(p) not in source]
    if missing:
        print(f"DIFF    {name}: {len(missing)} of {len(paras)} paragraphs not found ({url})")
        for p in missing[:3]:
            print(f"          not found: {p[:90]}")
        return False
    print(f"OK      {name}: all {len(paras)} paragraphs found in the source ({url})")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--offline", action="store_true", help="Only check the shipped hashes.")
    ap.add_argument("--cache", type=Path, default=ROOT / ".cache" / "sources")
    ap.add_argument("names", nargs="*", help="Only these samples (default: all 9).")
    args = ap.parse_args(argv)
    _use_os_trust_store()

    ok = check_hashes()
    if args.offline:
        return 0 if ok else 1
    catalog = json.loads((SAMPLES / "catalog.json").read_text(encoding="utf-8"))
    for entry in catalog["pairs"]:
        if args.names and entry["name"] not in args.names:
            continue
        ok = check_source(entry, args.cache) and ok
    print("All checks passed." if ok else "Some checks failed; see above.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
