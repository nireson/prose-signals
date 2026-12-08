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
import shutil
import socket
import sys
import textwrap
from collections.abc import Sequence
from typing import TextIO

from .analyzer import analyze
from .models import Report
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
    w(f"{report.word_count} words, {report.sentence_count} sentences\n")
    if report.too_short:
        w("Too short to judge: most signals need at least 5 sentences and 80 words.\n\n")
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
            excerpt = " ".join(report.text[sp.start : sp.end].split())
            if len(excerpt) < 25:  # a word or phrase: show it in context
                context = " ".join(report.text[sp.start : sp.start + 60].split())
                excerpt = f"{context}..."
            if len(excerpt) > 70:
                excerpt = excerpt[:67] + "..."
            w(f"{INDENT}  - {sp.note}: {excerpt}\n")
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
            w(f"Highlighted text, flagged passages wrapped in [[ ]] and tagged ({legend}):\n\n")
        w(highlight_text(report, color=color))
        w("\n")


def highlight_text(report: Report, *, color: bool) -> str:
    """Return the text with flagged passages styled per signal (color) or tagged (plain).

    In color, each passage takes the style of its narrowest signal (a stock phrase
    inside a flat-rhythm stretch shows as a stock phrase). In plain mode, runs of
    flagged text are wrapped in [[ ]] with the signal tags that cover them.
    """
    order = list(_SIGNAL_STYLE)
    parts: list[str] = []
    run: list[str] = []
    run_keys: list[str] = []

    def flush() -> None:
        if run:
            tags = "".join(_SIGNAL_TAG.get(k, "?") for k in order if k in run_keys)
            parts.append(f"[[{''.join(run)}]]{{{tags}}}")
            run.clear()
            run_keys.clear()

    for seg in report.segments():
        if not seg.signals:
            flush()
            parts.append(seg.text)
        elif color:
            key = min(seg.signals, key=lambda k: order.index(k) if k in order else 99)
            parts.append(_style(seg.text, _SIGNAL_STYLE.get(key, "4"), True))
        else:
            run.append(seg.text)
            run_keys.extend(k for k in seg.signals if k not in run_keys)
    flush()
    return "".join(parts)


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
        extra = load_phrase_file(args.phrases) if args.phrases else []
    except UnicodeDecodeError:
        print(
            "Could not read input: the file is not UTF-8 text. Save it as UTF-8 plain text "
            "and try again.",
            file=sys.stderr,
        )
        return 1
    except OSError as exc:
        print(f"Could not read input: {exc}", file=sys.stderr)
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
        color = sys.stdout.isatty() and not args.no_color
        render_report(report, color=color, highlight=args.highlight, out=sys.stdout)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
