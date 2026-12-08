"""Command-line interface.

prose-signals check draft.txt          # human-readable report
prose-signals check - < draft.txt      # read from stdin
prose-signals check --sample evening-star-1900-galveston --highlight
prose-signals check draft.txt --json   # machine-readable
prose-signals samples                  # list bundled sample texts
prose-signals results                  # signal table over every bundled sample
prose-signals serve                    # web demo on http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import sys
import textwrap
from collections.abc import Sequence
from typing import TextIO

from . import __version__
from .analyzer import analyze
from .limits import MAX_CHARS, too_long_message
from .models import Report, SignalResult
from .samples import all_samples, load_sample, sample_info, unknown_sample_message
from .signals.perplexity import PerplexityUnavailableError
from .signals.transitions import load_phrase_file

_LEVEL_STYLE = {"low": "32", "medium": "33", "high": "31", "n/a": "2", "early": "2;33"}
# One style per signal, matching the web page's palette as closely as ANSI allows.
# Narrow signals come first so they win where passages overlap.
_SIGNAL_STYLE = {
    "transitions": "1;38;5;166",  # bold orange
    "openers": "1;38;5;97",  # bold purple
    "passive": "4;38;5;71",  # underlined green
    "perplexity": "4;38;5;124",  # underlined red
    "burstiness": "38;5;33",  # blue, light enough for dark terminals
}
_SIGNAL_TAG = {
    "transitions": "T",
    "openers": "O",
    "passive": "P",
    "perplexity": "X",
    "burstiness": "R",
}
# Signals that cover whole sentences or runs of them; the rest mark a word or phrase.
_WIDE = frozenset({"burstiness", "passive", "perplexity"})
INDENT = " " * 9
# Exit status when --fail-on trips. 1 is for errors (unreadable file, empty input),
# 2 is argparse's usage error, so a flagged draft gets its own code.
EXIT_FLAGGED = 3


def _style(text: str, code: str, enabled: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if enabled else text


def _wrap(text: str, width: int, indent: str = INDENT, first: str | None = None) -> str:
    return (
        textwrap.fill(
            text,
            width=width,
            initial_indent=first if first is not None else indent,
            subsequent_indent=indent,
            break_on_hyphens=False,
        )
        + "\n"
    )


def render_report(
    report: Report, *, color: bool, highlight: bool, out: TextIO, width: int | None = None
) -> None:
    width = width or min(shutil.get_terminal_size((100, 24)).columns, 100)
    w = out.write
    w(counts_line(report) + "\n")
    if report.too_short:
        w(
            _wrap(
                f"{report.short_reason} EARLY marks something that showed up "
                "but can't be weighed yet, and N/A means nothing showed up.",
                width,
                indent="",
            )
            + "\n"
        )
    else:
        w(_wrap(verdict(report), width, indent="") + "\n")

    for sig in ordered(report):
        level = _shown_level(report, sig)
        tag = _style(f"[{level.upper():^6}]", _LEVEL_STYLE[level], color)
        w(f"{tag} {sig.label}\n")
        w(_wrap(sig.explanation, width))
        if sig.level != "low" and sig.advice:
            w(_wrap(sig.advice, width, first=INDENT + "Try: ", indent=INDENT + "     "))
        for sp in sig.spans[:8]:
            prefix = f"{INDENT}  - {sp.note}: "
            if width - len(prefix) < 30:  # long note: wrap it, excerpt on its own line
                w(_wrap(f"{sp.note}:", width, first=INDENT + "  - ", indent=INDENT + "    "))
                prefix = INDENT + "    "
            w(prefix + _excerpt(report.text, sp.start, sp.end, width - len(prefix)) + "\n")
        if len(sig.spans) > 8:
            w(f"{INDENT}  ... and {len(sig.spans) - 8} more\n")
        w("\n")

    if highlight:
        present = [s for s in report.signals if s.spans]
        if color:
            legend = "  ".join(_style(s.label, _SIGNAL_STYLE[s.key], True) for s in present)
            visible = len("Highlighted text. Key: ") + len("  ".join(s.label for s in present))
            sep = " " if visible <= width else "\n  "
            w(f"Highlighted text. Key:{sep}{legend}\n\n")
        else:
            # Non-breaking spaces keep "[[ ]]" and "<< >>" whole when the line wraps.
            legend = ", ".join(f"{_SIGNAL_TAG[s.key]}\u00a0=\u00a0{s.label}" for s in present)
            line = _wrap(
                "Highlighted text. Words and phrases are wrapped in [[\u00a0]], longer "
                f"passages in <<\u00a0>>, each followed by its signal letters ({legend}):",
                width,
                indent="",
            )
            w(line.replace("\u00a0", " ") + "\n")
        w(highlight_text(report, color=color, width=width))
        w("\n")


# Same order as the web page's cards: what fired first, not-measured last.
_LEVEL_ORDER = {"high": 0, "medium": 1, "early": 2, "low": 3, "n/a": 4}


def _shown_level(report: Report, sig: SignalResult) -> str:
    if not sig.measured:
        return "n/a"
    if report.too_short:
        return "early"  # fired, but on too little text to call it medium or high
    return sig.level


def ordered(report: Report) -> list[SignalResult]:
    """Signals sorted by level (stable, so ties keep the usual order)."""
    return sorted(report.signals, key=lambda s: _LEVEL_ORDER[_shown_level(report, s)])


def _line_breaks(text: str, width: int) -> str:
    """Replace spaces with newlines so no line exceeds ``width`` visible characters.

    The result has the same length as ``text``, so span offsets still apply and
    color codes can be added afterwards without upsetting the wrapping.
    """
    chars = list(text)
    line_start = 0
    last_space = -1
    for i, ch in enumerate(text):
        if ch == "\n":
            line_start, last_space = i + 1, -1
            continue
        if ch == " ":
            last_space = i
        if i - line_start >= width and last_space > line_start:
            chars[last_space] = "\n"
            line_start, last_space = last_space + 1, -1
    return "".join(chars)


def _wrap_tagged(text: str, width: int) -> str:
    """Wrap plain tagged text line by line, keeping blank lines between paragraphs."""
    # Keep a marked phrase on one line: "[[In conclusion]]" should not split.
    glued = re.sub(r"\[\[[^\]]*\]\]", lambda m: m.group().replace(" ", "\0"), text)
    wrapped = "\n".join(
        textwrap.fill(line, width=width, break_long_words=False, break_on_hyphens=False)
        if line.strip()
        else line
        for line in glued.split("\n")
    )
    return wrapped.replace("\0", " ")


def highlight_text(report: Report, *, color: bool, width: int | None = None) -> str:
    """Return the text with flagged passages styled per signal (color) or tagged (plain).

    In color, each passage takes the style of its narrowest signal (a stock phrase
    inside a flat-rhythm stretch shows as a stock phrase). In plain mode, words and
    phrases are wrapped in [[ ]] and longer passages in << >>, so a stock phrase
    inside a flat stretch keeps its own mark: <<... [[Furthermore]]{T}, ...>>{R}.
    """
    order = list(_SIGNAL_STYLE)
    if color:
        text = _line_breaks(report.text, width) if width else report.text
        parts = []
        for seg in report.segments():
            piece = text[seg.start : seg.end]
            if not seg.signals:
                parts.append(piece)
                continue
            key = min(seg.signals, key=lambda k: order.index(k) if k in order else 99)
            # Style each line on its own so a wrapped line never starts mid-escape.
            parts.append(
                "\n".join(
                    _style(line, _SIGNAL_STYLE.get(key, "4"), True) if line else line
                    for line in piece.split("\n")
                )
            )
        return "".join(parts)

    def tags(keys: tuple[str, ...]) -> str:
        return "{" + "".join(_SIGNAL_TAG.get(k, "?") for k in keys) + "}"

    out: list[str] = []
    wide_cur: tuple[str, ...] = ()
    narrow_cur: tuple[str, ...] = ()
    buf: list[str] = []

    def close_narrow() -> None:
        nonlocal narrow_cur
        if narrow_cur:
            out.append(f"[[{''.join(buf)}]]{tags(narrow_cur)}")
        buf.clear()
        narrow_cur = ()

    for seg in report.segments():
        ranked = sorted(seg.signals, key=lambda k: order.index(k) if k in order else 99)
        wide = tuple(k for k in ranked if k in _WIDE)
        narrow = tuple(k for k in ranked if k not in _WIDE)
        if narrow != narrow_cur or wide != wide_cur:
            close_narrow()
        if wide != wide_cur:
            if wide_cur:
                out.append(">>" + tags(wide_cur))
            if wide:
                out.append("<<")
            wide_cur = wide
        if narrow:
            narrow_cur = narrow
            buf.append(seg.text)
        else:
            out.append(seg.text)
    close_narrow()
    if wide_cur:
        out.append(">>" + tags(wide_cur))
    tagged = "".join(out)
    # Keep the marks tight against the words: "risk.>>{R} " rather than "risk. >>{R}".
    tagged = re.sub(r"(\s+)(>>\{[A-Z]+\})", r"\2\1", tagged)
    tagged = re.sub(r"(<<)(\s+)", r"\2\1", tagged)
    return _wrap_tagged(tagged, width) if width else tagged


def counts_line(report: Report) -> str:
    """ "281 words, 12 sentences (8 in running prose; headings and list items aren't
    counted for rhythm or openers)" so the openers card's 8 doesn't look like a bug."""
    line = f"{_plural(report.word_count, 'word')}, {_plural(report.sentence_count, 'sentence')}"
    prose_n = report.prose_sentence_count
    if prose_n is not None and prose_n != report.sentence_count:
        line += (
            f" ({prose_n:,} in running prose; headings and list items aren't counted "
            "for rhythm or openers)"
        )
    return line


def verdict(report: Report) -> str:
    """The same headline the web page uses."""
    measured = [s for s in report.signals if s.measured]
    up = [s for s in ordered(report) if s.level != "low"]
    if not up:
        return "No signal stands out"
    n = len(up)
    names = ", ".join(s.label for s in up)
    return f"{n} of {len(measured)} signals {'stands' if n == 1 else 'stand'} out: {names}"


def _plural(n: int, noun: str) -> str:
    return f"{n:,} {noun}{'' if n == 1 else 's'}"


def _excerpt(text: str, start: int, end: int, room: int) -> str:
    """A one-line excerpt of a span that fits in ``room`` characters.

    A word or short phrase is shown with the rest of its line for context. An
    ellipsis is added only when something was actually cut.
    """
    room = max(room, 20)
    if end - start < 25:
        line_end = text.find("\n", start)
        end = len(text) if line_end == -1 else max(line_end, end)
    excerpt = " ".join(text[start:end].split())
    if len(excerpt) > room:
        excerpt = excerpt[: room - 3].rstrip() + "..."
    return excerpt


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prose-signals",
        description="Measure the signals AI-text detectors use and show which passages trip them.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  prose-signals check draft.txt --highlight     report plus the marked-up text\n"
            "  prose-signals check --sample noaa-2021-hurricane-season\n"
            "                                                try a bundled real sample\n"
            "  pbpaste | prose-signals check -               read from standard input\n"
            "  prose-signals check draft.txt --phrases house-list.txt --json\n"
            "  prose-signals check draft.txt --fail-on high  exit 3 if any signal is high\n"
            "  prose-signals serve                           web page on http://127.0.0.1:8000"
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Analyze a text file, stdin, or a bundled sample.")
    src = check.add_mutually_exclusive_group(required=True)
    src.add_argument("file", nargs="?", help="Path to a text file, or - for stdin.")
    src.add_argument(
        "--sample",
        metavar="NAME",
        help="Use a bundled sample (see 'prose-signals samples' for the names).",
    )
    check.add_argument("--json", action="store_true", help="Print the full report as JSON.")
    check.add_argument(
        "--highlight",
        action="store_true",
        help="Also print the text with each signal's passages marked.",
    )
    check.add_argument(
        "--perplexity",
        action="store_true",
        help=(
            "Add GPT-2 perplexity (install with: uv sync --extra perplexity). If it can't "
            "run, the report still prints and the exit status is 1."
        ),
    )
    check.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    check.add_argument(
        "--phrases",
        metavar="FILE",
        help="Extra stock phrases to flag, one per line (lines starting with # are ignored).",
    )
    check.add_argument(
        "--fail-on",
        choices=["medium", "high"],
        help=(
            f"Exit with status {EXIT_FLAGGED} when any measured signal reaches this level, "
            "for scripts and CI. The report still prints. This takes precedence over "
            "status 1 for a skipped perplexity check (the skip note goes to stderr)."
        ),
    )

    sub.add_parser(
        "samples", help="List the bundled samples: real human texts and labeled model drafts."
    )
    results = sub.add_parser(
        "results",
        help="Run every bundled sample and print the results table (Markdown).",
    )
    results.add_argument("--json", action="store_true", help="Print the numbers as JSON.")

    serve = sub.add_parser("serve", help="Run the API and web demo (needs the api extra).")
    serve.add_argument(
        "--host", default="127.0.0.1", help="Address to listen on (default 127.0.0.1)."
    )
    serve.add_argument("--port", type=int, default=8000, help="Port (default 8000).")
    return parser


def print_samples(out: TextIO) -> None:
    out.write(
        "Human texts are public domain (US government works, or published before 1929).\n"
        "Model drafts are qwen3.5:9b output on the same topics, unedited; facts in them may\n"
        "be wrong. Sources and edits: SOURCES.md.\n\n"
    )
    for info in all_samples():
        label = "human" if info.kind == "human" else "MODEL"
        out.write(f"{info.name:<36} {label:<6} {info.title}\n")


def sample_banner(name: str) -> str:
    """The provenance line printed above a bundled sample's report."""
    info = sample_info(name)
    label = "HUMAN-WRITTEN" if info.kind == "human" else "MODEL OUTPUT"
    banner = f"Sample {info.name} ({label}). {info.source}"
    return textwrap.fill(banner, 100, break_long_words=False, break_on_hyphens=False)


def _read_input(args: argparse.Namespace) -> str:
    if args.sample:
        return load_sample(args.sample)
    if args.file == "-":
        return sys.stdin.read()
    with open(args.file, encoding="utf-8") as fh:
        return fh.read()


def _source_name(args: argparse.Namespace) -> str:
    return "Standard input" if args.file == "-" else (args.file or "The sample")


def _plain_error(exc: Exception) -> str:
    """Turn a file error into a short phrase a writer can act on."""
    if isinstance(exc, UnicodeDecodeError):
        return "it is not UTF-8 text. Save it as UTF-8 plain text and try again."
    if isinstance(exc, FileNotFoundError):
        return "file not found."
    if isinstance(exc, IsADirectoryError):
        return "that is a folder, not a file."
    if isinstance(exc, PermissionError):
        return "permission denied."
    return exc.strerror or str(exc)


def _port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "samples":
        print_samples(sys.stdout)
        return 0

    if args.command == "results":
        from .results import to_json, to_markdown

        if args.json:
            json.dump(to_json(), sys.stdout, indent=2)
            sys.stdout.write("\n")
        else:
            sys.stdout.write(to_markdown())
        return 0

    if args.command == "serve":
        try:
            import uvicorn
        except ImportError:
            print(
                "The web demo needs the api extra: pip install 'prose-signals[api]' "
                "(or uv sync --extra api in a clone).",
                file=sys.stderr,
            )
            return 1
        if not _port_free(args.host, args.port):
            print(
                f"Port {args.port} is already in use. Try: prose-signals serve --port "
                f"{args.port + 1}",
                file=sys.stderr,
            )
            return 1
        print(f"prose-signals demo on http://{args.host}:{args.port}", flush=True)
        uvicorn.run("prose_signals.api:app", host=args.host, port=args.port)
        return 0

    if args.sample:
        try:
            sample_info(args.sample)
        except KeyError:
            print(unknown_sample_message(args.sample), file=sys.stderr)
            return 1
    try:
        text = _read_input(args)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Could not read {_source_name(args)}: {_plain_error(exc)}", file=sys.stderr)
        return 1
    try:
        extra = load_phrase_file(args.phrases) if args.phrases else []
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"Could not read the phrase list {args.phrases}: {_plain_error(exc)}"
        print(msg, file=sys.stderr)
        return 1
    if not text.strip():
        print("Input is empty.", file=sys.stderr)
        return 1
    if len(text) > MAX_CHARS:
        print(too_long_message(len(text), _source_name(args)), file=sys.stderr)
        return 1

    skipped = ""
    try:
        report = analyze(text, use_perplexity=args.perplexity, extra_phrases=extra)
    except PerplexityUnavailableError as exc:
        # The four heuristic signals don't need a model: still show them.
        skipped = str(exc)
        report = analyze(text, extra_phrases=extra)

    if args.json:
        json.dump(report.to_dict(), sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        if args.sample:
            sys.stdout.write(sample_banner(args.sample) + "\n\n")
        # https://no-color.org: any non-empty NO_COLOR turns color off.
        color = sys.stdout.isatty() and not args.no_color and not os.environ.get("NO_COLOR")
        render_report(report, color=color, highlight=args.highlight, out=sys.stdout)
    if skipped:
        print(f"Perplexity skipped. {skipped}", file=sys.stderr)
    if args.fail_on and _trips(report, args.fail_on):
        return EXIT_FLAGGED
    return 1 if skipped else 0


def _trips(report: Report, threshold: str) -> bool:
    """True when a measured signal is at ``threshold`` or above (on a full-length text)."""
    if report.too_short:
        return False  # an early read is not a fair basis for failing a build
    wanted = {"medium": ("medium", "high"), "high": ("high",)}[threshold]
    return any(s.measured and s.level in wanted for s in report.signals)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
