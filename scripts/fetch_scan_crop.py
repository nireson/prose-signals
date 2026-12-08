"""Download the scan crop of the 1900 Evening Star story shown in the README.

    uv run python scripts/fetch_scan_crop.py           # download to .cache/, compare
    uv run python scripts/fetch_scan_crop.py --write   # also replace docs/ copy

The image is a region of the Library of Congress page scan (Chronicling America,
Evening Star, Washington, D.C., Sept. 11, 1900, page 1), served by the LoC IIIF
image service: the top of the article column, from the headline through the first
lines of the lead. The crop is the only edit; the pixels are the Library's.
Public domain: see SOURCES.md. Standard library only. If your network inspects
HTTPS with its own certificate, add `--with truststore` to `uv run`.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "evening-star-1900-scan.jpg"
SERVICE = (
    "https://tile.loc.gov/image-services/iiif/"
    "service:ndnp:dlc:batch_dlc_alf_ver01:data:sn83045462:00280655351:1900091101:0255"
)
REGION = "1890,1250,960,1060"  # x, y, width, height in the full-size scan
URL = f"{SERVICE}/{REGION}/full/0/default.jpg"
# Hash of the download on 2026-12-08 (the copy in docs/).
SHA256 = "a2ae2f05309f94df10ccd304aa2a6580095ce18e3acbf20dacc6ea6ae6a79a3d"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="replace the copy in docs/")
    args = ap.parse_args(argv)
    try:
        import truststore  # type: ignore[import-not-found]

        truststore.inject_into_ssl()
    except ImportError:
        pass
    req = urllib.request.Request(URL, headers={"User-Agent": "prose-signals-fetch/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Could not download the scan crop from the Library of Congress: {exc}.")
        return 1
    cache = ROOT / ".cache" / "sources"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / TARGET.name).write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    if args.write:
        TARGET.write_bytes(data)
        print(f"Wrote {TARGET.relative_to(ROOT)} ({len(data) / 1024:.0f} KB).")
    print(f"Downloaded {len(data) / 1024:.0f} KB, sha256 {digest[:16]}...")
    if digest == SHA256:
        print("Matches the hash recorded on 2026-12-08.")
        return 0
    print("Differs from the hash recorded on 2026-12-08 (the server may have re-encoded it).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
