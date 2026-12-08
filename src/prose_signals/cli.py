"""Command-line interface.

prose-signals check draft.txt          # human-readable report
prose-signals check - < draft.txt      # read from stdin
prose-signals check --sample stock-explainer --highlight
prose-signals check draft.txt --json   # machine-readable
prose-signals samples                  # list bundled sample texts
prose-signals serve                    # web demo on http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
import textwrap
from collections.abc import Sequence
from typing import TextIO

from .analyzer import analyze
from .models import MIN_SENTENCES, MIN_WORDS, Report
from .samples import list_samples, load_sample
from .signals.perplexity import PerplexityUnavailableError
from .signals.transitions import load_phrase_file

_LEVEL_STYLE = {"low": "32", "medium": "33", "high": "31", "n/a": "2"}
# One style per signal, matching the web page's palette as closely as ANSI allows.
# Narrow signals come first so they win where passages overlap.
_SIGNAL_STYLE = {
    "transitions": "1;38;5;166",  # bold orange
    "openers": "1;38;5;97",  # bold purple
    "passive": "4;38;5;28",  # underlined green
    "perplexity": "4;38;5;124",  # underlined red
    "burstiness": "38;5;25",  # blue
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
    w(f"{_plural(report.word_count, 'word')}, " f"{_plural(report.sentence_count, 'sentence')}\n")
    if report.too_short:
        w(
            _wrap(
                f"Too short for a fair read: most signals need at least {MIN_SENTENCES} "
                f"sentences and {MIN_WORDS} words. Anything flagged below is an early read, "
                "and N/A means nothing showed up yet.",
                width,
                indent="",
            )
            + "\n"
        )
    else:
        w(f"{len(report.elevated)} of {len(report.signals)} signals elevated\n\n")

    for sig in report.signals:
        level = sig.level if sig.measured else "n/a"
        tag = _style(f"[{level.upper():^6}]", _LEVEL_STYLE[level], color)
        w(f"{tag} {sig.label}\n")
        w(_wrap(sig.explanation, width))
        if sig.level != "low" and sig.advice:
            w(_wrap(sig.advice, width, first=INDENT + "Try: ", indent=INDENT + "     "))
        for sp in sig.spans[:8]:
            prefix = f"{INDENT}  - {sp.note}: "
            if width - len(prefix) < 30:  # long note: excerpt on its own line
                w(prefix.rstrip() + "\n")
                prefix = INDENT + "    "
            w(prefix + _excerpt(report.text, sp.start, sp.end, width - len(prefix)) + "\n")
        if len(sig.spans) > 8:
            w(f"{INDENT}  ... and {len(sig.spans) - 8} more\n")
        w("\n")

    if highlight:
        present = [s for s in report.signals if s.spans]
        if color:
            legend = "  ".join(_style(s.label, _SIGNAL_STYLE[s.key], True) for s in present)
            w(f"Highlighted text. Key: {legend}\n\n")
        else:
            legend = ", ".join(f"{_SIGNAL_TAG[s.key]} = {s.label}" for s in present)
            w(
                _wrap(
                    "Highlighted text. Words and phrases are wrapped in [[ ]], longer passages "
                    f"in << >>, each followed by its signal letters ({legend}):",
                    width,
                    indent="",
                )
                + "\n"
            )
        w(highlight_text(report, color=color))
        w("\n")


def highlight_text(report: Report, *, color: bool) -> str:
    """Return the text with flagged passages styled per signal (color) or tagged (plain).

    In color, each passage takes the style of its narrowest signal (a stock phrase
    inside a flat-rhythm stretch shows as a stock phrase). In plain mode, words and
    phrases are wrapped in [[ ]] and longer passages in << >>, so a stock phrase
    inside a flat stretch keeps its own mark: <<... [[Furthermore]]{T}, ...>>{R}.
    """
    order = list(_SIGNAL_STYLE)
    if color:
        parts = []
        for seg in report.segments():
            if not seg.signals:
                parts.append(seg.text)
                continue
            key = min(seg.signals, key=lambda k: order.index(k) if k in order else 99)
            parts.append(_style(seg.text, _SIGNAL_STYLE.get(key, "4"), True))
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
    return "".join(out)


def _plural(n: int, noun: str) -> str:
    return f"{n:,} {noun}{'' if n == 1 else 's'}"


def _excerpt(text: str, start: int, end: int, room: int) -> str:
    """A one-line excerpt of a span that fits in ``room`` characters."""
    room = max(room, 20)
    excerpt = " ".join(text[start:end].split())
    if len(excerpt) < 25:  # a word or phrase: show it in context
        excerpt = " ".join(text[start : start + room + 10].split()) + "..."
    if len(excerpt) > room:
        excerpt = excerpt[: room - 3].rstrip() + "..."
    return excerpt


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prose-signals",
        description="Measure the signals AI-text detectors use and show which passages trip them.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Analyze a text file, stdin, or a bundled sample.")
    src = check.add_mutually_exclusive_group(required=True)
    src.add_argument("file", nargs="?", help="Path to a text file, or - for stdin.")
    src.add_argument("--sample", choices=sorted(list_samples()), help="Use a bundled sample.")
    check.add_argument("--json", action="store_true", help="Print the full report as JSON.")
    check.add_argument("--highlight", action="store_true", help="Print the text with flags.")
    check.add_argument(
        "--perplexity", action="store_true", help="Add GPT-2 perplexity (needs the extra)."
    )
    check.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")
    check.add_argument(
        "--phrases",
        metavar="FILE",
        help="Extra stock phrases to flag, one per line (lines starting with # are ignored).",
    )

    sub.add_parser("samples", help="List bundled sample texts.")

    serve = sub.add_parser("serve", help="Run the API and web demo (needs the api extra).")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    return parser


def _read_input(args: argparse.Namespace) -> str:
    if args.sample:
        return load_sample(args.sample)
    if args.file == "-":
        return sys.stdin.read()
    with open(args.file, encoding="utf-8") as fh:
        return fh.read()


def _source_name(args: argparse.Namespace) -> str:
    return "standard input" if args.file == "-" else (args.file or "the sample")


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
        for name, desc in list_samples().items():
            print(f"{name:<18} {desc}")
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

    try:
        report = analyze(text, use_perplexity=args.perplexity, extra_phrases=extra)
    except PerplexityUnavailableError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        json.dump(report.to_dict(), sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        # https://no-color.org: any non-empty NO_COLOR turns color off.
        color = sys.stdout.isatty() and not args.no_color and not os.environ.get("NO_COLOR")
        render_report(report, color=color, highlight=args.highlight, out=sys.stdout)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
