"""Tests on the bundled real samples: provenance, labels, pinned levels and span alignment."""

from __future__ import annotations

import hashlib
import json
import re
from importlib import resources
from pathlib import Path

import pytest

from prose_signals import analyze
from prose_signals.cli import main
from prose_signals.samples import (
    DEFAULT_SAMPLE,
    all_samples,
    list_samples,
    load_sample,
    sample_info,
)
from prose_signals.text import sentences

ROOT = Path(__file__).parent.parent
PKG = resources.files("prose_signals.samples")
NAMES = list(list_samples())

# Levels as of this commit, in the order rhythm, openers, stock phrases, passive.
# A rule change that moves any of these fails here: update the pin on purpose, then
# rerun `prose-signals results` and refresh docs/results-table.md.
PINNED = {
    "noaa-2021-hurricane-season": ("medium", "low", "medium", "medium"),
    "noaa-2021-hurricane-season-qwen": ("high", "low", "medium", "low"),
    "nasa-2021-osiris-rex": ("medium", "low", "low", "low"),
    "nasa-2021-osiris-rex-qwen": ("medium", "low", "medium", "medium"),
    "nps-yellowstone-hydrothermal": ("medium", "low", "low", "low"),
    "nps-yellowstone-hydrothermal-qwen": ("high", "low", "high", "low"),
    "usda-leftovers": ("medium", "low", "low", "high"),
    "usda-leftovers-qwen": ("medium", "low", "low", "low"),
    "sba-business-plan": ("low", "low", "low", "low"),
    "sba-business-plan-qwen": ("medium", "low", "medium", "low"),
    "evening-star-1900-galveston": ("low", "low", "low", "high"),
    "evening-star-1900-galveston-qwen": ("medium", "low", "medium", "high"),
    "coulter-1900-galveston": ("medium", "low", "low", "high"),
    "coulter-1900-galveston-qwen": ("low", "low", "low", "low"),
    "bly-1887-ten-days": ("low", "low", "low", "low"),
    "bly-1887-ten-days-qwen": ("medium", "medium", "low", "medium"),
    "stevenson-1877-idlers": ("low", "low", "low", "high"),
    "stevenson-1877-idlers-qwen": ("medium", "low", "low", "medium"),
}


def test_every_sample_is_pinned_and_paired() -> None:
    assert set(PINNED) == set(NAMES)
    humans = [s for s in all_samples() if s.kind == "human"]
    models = [s for s in all_samples() if s.kind == "model"]
    assert len(humans) == len(models) == 9
    assert {s.pair for s in humans} == {s.pair for s in models}
    assert sample_info(DEFAULT_SAMPLE).kind == "human"


@pytest.mark.parametrize("name", NAMES)
def test_levels_are_pinned(name: str) -> None:
    report = analyze(load_sample(name))
    assert not report.too_short
    assert tuple(s.level for s in report.signals) == PINNED[name]


def test_shipped_files_match_the_checksums() -> None:
    sums = PKG.joinpath("SHA256SUMS").read_text(encoding="utf-8").split("\n")
    listed = {}
    for line in filter(None, sums):
        digest, path = line.split(maxsplit=1)
        listed[path] = digest
    for info in all_samples():
        assert info.path in listed
    for path, digest in listed.items():
        data = PKG.joinpath(path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest, path


def test_every_file_on_disk_is_in_the_catalog() -> None:
    known = {s.path for s in all_samples()}
    for kind in ("human", "model"):
        for f in PKG.joinpath(kind).iterdir():
            if f.name.endswith(".txt"):
                assert f"{kind}/{f.name}" in known, f.name


@pytest.mark.parametrize("info", [s for s in all_samples() if s.kind == "model"], ids=str)
def test_model_drafts_carry_their_generation_record(info) -> None:
    meta = json.loads(PKG.joinpath(f"model/{info.pair}.json").read_text(encoding="utf-8"))
    assert meta["label"].startswith("MODEL OUTPUT")
    assert meta["model"] == "qwen3.5:9b"
    assert meta["ollama_version"] and meta["generated_at"].startswith("2026-")
    assert meta["prompt"] and meta["system"]
    assert meta["options"]["temperature"] == 0.7 and meta["options"]["seed"] == 20261208
    assert meta["edits"] == "none"
    assert meta["paired_human_sample"] == info.pair
    assert "may be wrong" in meta["note"]
    assert "qwen3.5:9b" in info.title and "Model output" in info.description


@pytest.mark.parametrize("info", [s for s in all_samples() if s.kind == "human"], ids=str)
def test_human_texts_name_date_source_license_and_edits(info) -> None:
    m = info.meta
    for key in ("title", "creator", "published", "url", "license", "rights_url", "edits"):
        assert m[key], key
    assert m["rights_url"].startswith("https://")
    # Text after November 2022 could be machine-assisted; it must say so.
    year = m["published"][:4]
    if not year.isdigit() or (int(year) >= 2022 and m["published"] > "2022-11"):
        assert m.get("post_2022_possible") is True
        assert "2022" in info.source
    if "government" in m["license"].lower() or "SBA" in m["license"]:
        assert "does not imply endorsement" in m["credit"]


@pytest.mark.parametrize("name", NAMES)
def test_no_contact_details_in_samples(name: str) -> None:
    text = load_sample(name)
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", text)
    assert not re.search(r"\(?\b\d{3}\)?[-. ]\d{3}-\d{4}\b", text)
    assert "_" not in text  # Gutenberg italics markers were removed (and disclosed)


def _quoted(note: str) -> str:
    return note.split('"')[1]


@pytest.mark.parametrize("name", NAMES)
def test_every_span_lines_up_with_its_note(name: str) -> None:
    """text[start:end] is exactly the passage each note describes, curly quotes and all."""
    text = load_sample(name)
    report = analyze(text)
    sents = [s for s in sentences(text) if s.kind != "heading"]
    starts = {s.start for s in sents}
    ends = {s.end for s in sents}
    by_span = {(s.start, s.end): s for s in sents}
    for sig in report.signals:
        for sp in sig.spans:
            piece = text[sp.start : sp.end]
            assert 0 <= sp.start < sp.end <= len(text)
            assert piece == piece.strip(), (sig.key, piece)
            if sig.key == "transitions":
                want = _quoted(sp.note).lower().replace("’", "'")
                got = piece.lower().replace("’", "'")
                if " ... " in want:
                    head, tail = want.split(" ... ", 1)
                    assert got.startswith(head) and got.endswith(tail), (want, got)
                else:
                    assert got == want, (want, got)
            elif sig.key == "openers":
                assert piece == _quoted(sp.note)
                assert sp.start in starts
            elif sig.key == "passive":
                assert (sp.start, sp.end) in by_span, piece
            elif sig.key == "burstiness":
                n = int(sp.note.split()[0])
                assert sp.start in starts and sp.end in ends
                inside = [s for s in sents if sp.start <= s.start and s.end <= sp.end]
                assert len(inside) == n, (sp.note, len(inside))
    # Segments tile the text with nothing lost or shifted.
    assert "".join(seg.text for seg in report.segments()) == text


def test_non_ascii_text_in_the_samples_is_exercised() -> None:
    """The span test above only proves something if the texts contain these characters."""
    joined = "".join(load_sample(n) for n in NAMES)
    for ch in ("’", "“", "”", "—", "è", "ñ", "°"):
        assert ch in joined, ch


def test_check_sample_prints_where_it_came_from(capsys) -> None:
    assert main(["check", "--sample", "evening-star-1900-galveston", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Sample evening-star-1900-galveston (HUMAN-WRITTEN).")
    assert "Chronicling America" in out
    assert "[ HIGH ] Passive voice" in out  # the known false positive on 1900 news copy

    assert main(["check", "--sample", "nasa-2021-osiris-rex-qwen", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Sample nasa-2021-osiris-rex-qwen (MODEL OUTPUT).")
    assert "Generated by qwen3.5:9b through Ollama" in out


def test_check_sample_json_has_no_banner(capsys) -> None:
    assert main(["check", "--sample", "noaa-2021-hurricane-season", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["word_count"] > 500


def test_unknown_sample_is_one_plain_sentence(capsys) -> None:
    assert main(["check", "--sample", "nope"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip().splitlines() == [
        "There is no sample called 'nope'. Run 'prose-signals samples' to see the list."
    ]


def test_file_over_the_cap_is_one_plain_sentence(tmp_path, capsys) -> None:
    from prose_signals.limits import MAX_CHARS

    big = tmp_path / "big.txt"
    big.write_text("The river rose. " * (MAX_CHARS // 16 + 10), encoding="utf-8")
    assert main(["check", str(big)]) == 1
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1
    assert err[0].startswith(f"{big} is ") and "-character limit" in err[0]
    assert "Traceback" not in err[0]


def test_results_table_in_docs_is_current() -> None:
    """docs/results-table.md must be exactly what `prose-signals results` prints."""
    from prose_signals.results import to_markdown

    shipped = (ROOT / "docs" / "results-table.md").read_text(encoding="utf-8")
    assert shipped == to_markdown()


def test_results_summary_counts() -> None:
    from prose_signals.results import collect, summarize

    s = summarize(collect())
    assert s["human"]["n"] == s["model"]["n"] == 9
    assert s["model"]["elevated"]["burstiness"] == 8
    assert s["human"]["elevated"]["burstiness"] == 5
    assert s["model"]["elevated"]["transitions"] == 5
    assert s["human"]["elevated"]["transitions"] == 1
    assert s["human"]["elevated"]["passive"] == 5


def test_results_command(capsys) -> None:
    assert main(["results"]) == 0
    out = capsys.readouterr().out
    assert "| Rhythm | 5 of 9 | 8 of 9 |" in out
    assert "`coulter-1900-galveston-qwen` | model (qwen3.5:9b)" in out
    assert main(["results", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["rows"]) == 18
