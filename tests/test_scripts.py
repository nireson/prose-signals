"""Offline tests for the sample scripts (no network, no Ollama)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPTS = Path(__file__).parent.parent / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fetch = _load("fetch_samples")
drafts = _load("make_model_drafts")


def test_shipped_hashes_check_offline(capsys) -> None:
    assert fetch.main(["--offline"]) == 0
    assert "all shipped sample files match" in capsys.readouterr().out


def test_every_human_sample_has_a_recipe() -> None:
    import json

    catalog = json.loads((fetch.SAMPLES / "catalog.json").read_text(encoding="utf-8"))
    assert {e["name"] for e in catalog["pairs"]} == set(fetch.RECIPES)


def test_gutenberg_excerpt_handles_wrapped_markers() -> None:
    book = (
        "Header text.\r\n\r\nThe frightful West Indian\r\nhurricane came. It was\r\nbad.\r\n"
        "\r\n[Illustration]\r\n\r\nThe end of\r\nit all.\r\n\r\nMore."
    )
    got = fetch.gutenberg_excerpt(book, "The frightful West Indian hurricane", "end of it all.")
    assert got == "The frightful West Indian hurricane came. It was bad.\n\nThe end of it all.\n"


def test_norm_ignores_typography() -> None:
    assert fetch.norm("It’s “fine” — really") == fetch.norm('It\'s "fine" - really')


def test_wayback_urls_use_the_raw_snapshot() -> None:
    entry = {
        "url": "https://example.gov/page",
        "copy_used": "http://web.archive.org/web/20220102082236/https://example.gov/page",
    }
    assert fetch.source_urls(entry) == [
        "http://web.archive.org/web/20220102082236id_/https://example.gov/page",
        "https://example.gov/page",
    ]


def test_make_drafts_without_ollama_is_one_plain_line(tmp_path, capsys) -> None:
    assert drafts.main(["--out", str(tmp_path), "--host", "http://127.0.0.1:9"]) == 1
    err = capsys.readouterr().err.strip().splitlines()
    assert err == [
        "Could not reach Ollama at http://127.0.0.1:9. Start it with 'ollama serve', "
        "or set OLLAMA_HOST."
    ]
    assert list(tmp_path.iterdir()) == []


def test_make_drafts_unknown_name(tmp_path, capsys) -> None:
    assert drafts.main(["--out", str(tmp_path), "nope"]) == 1
    assert "No recorded draft called nope." in capsys.readouterr().err


scan = _load("fetch_scan_crop")
DOCS = SCRIPTS.parent / "docs"


def test_scan_crop_matches_recorded_hash() -> None:
    import hashlib

    data = scan.TARGET.read_bytes()
    assert hashlib.sha256(data).hexdigest() == scan.SHA256


def test_demo_media_stays_small() -> None:
    """Each committed image under 3 MB, all of docs/ under 15 MB."""
    media = [p for p in DOCS.iterdir() if p.suffix in {".gif", ".png", ".jpg"}]
    assert {"demo.gif", "screenshot.png", "mobile.png", "cli.png"} <= {p.name for p in media}
    assert all(p.stat().st_size < 3 * 1024 * 1024 for p in media)
    assert sum(p.stat().st_size for p in media) < 15 * 1024 * 1024


def test_demo_script_uses_only_shipped_samples() -> None:
    import re

    from prose_signals.samples import list_samples

    source = (SCRIPTS / "make_demo.py").read_text(encoding="utf-8")
    named = set(re.findall(r'"([a-z0-9]+(?:-[a-z0-9]+)+)"', source))
    samples = {n for n in named if re.search(r"\d{4}", n)}
    assert samples, "expected the demo to name bundled samples"
    assert samples <= set(list_samples())


def test_rule_variants_match_docs() -> None:
    """The before/after numbers quoted in docs/method.md."""
    got = _load("rule_variants").run()
    counts = {k: (len(v["human"]), len(v["model"])) for k, v in got.items()}
    assert list(counts.values()) == [(0, 1), (7, 9), (1, 2)]
    third = list(got.values())[2]
    assert third["human"] == ["evening-star-1900-galveston"]
