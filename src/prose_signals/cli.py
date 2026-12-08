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
import sys
from collections.abc import Sequence
from typing import TextIO

from .analyzer import analyze
from .models import Report
from .samples import list_samples, load_sample
from .signals.perplexity import PerplexityUnavailableError

_LEVEL_STYLE = {"low": "32", "medium": "33", "high": "31"}  # green / yellow / red
_HIGHLIGHT_STYLE = "4;33"  # underlined yellow


def _style(text: str, code: str, enabled: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if enabled else text


def render_report(report: Report, *, color: bool, highlight: bool, out: TextIO) -> None:
    w = out.write
    w(f"{report.word_count} words, {report.sentence_count} sentences\n")
    w(f"{len(report.elevated)} of {len(report.signals)} signals elevated\n\n")

    for sig in report.signals:
        tag = _style(f"[{sig.level.upper():^6}]", _LEVEL_STYLE[sig.level], color)
        w(f"{tag} {sig.label}\n")
        w(f"         {sig.explanation}\n")
        if sig.level != "low" and sig.advice:
            w(f"         Try: {sig.advice}\n")
        for sp in sig.spans[:8]:
            excerpt = " ".join(report.text[sp.start : sp.end].split())
            if len(excerpt) > 90:
                excerpt = excerpt[:87] + "..."
            w(f"           - {sp.note}: {excerpt}\n")
        if len(sig.spans) > 8:
            w(f"           ... and {len(sig.spans) - 8} more\n")
        w("\n")

    if highlight:
        marker = "underlined" if color else "wrapped in [[ ]]"
        w(f"Highlighted text (flagged passages {marker}):\n\n")
        w(highlight_text(report, color=color))
        w("\n")


def highlight_text(report: Report, *, color: bool) -> str:
    """Return the text with flagged runs underlined (color) or wrapped in [[ ]] (plain)."""
    parts: list[str] = []
    run: list[str] = []

    def flush() -> None:
        if run:
            joined = "".join(run)
            parts.append(_style(joined, _HIGHLIGHT_STYLE, True) if color else f"[[{joined}]]")
            run.clear()

    for seg in report.segments():
        if seg.signals:
            run.append(seg.text)
        else:
            flush()
            parts.append(seg.text)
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
        print(f"prose-signals demo on http://{args.host}:{args.port}")
        uvicorn.run("prose_signals.api:app", host=args.host, port=args.port)
        return 0

    try:
        text = _read_input(args)
    except OSError as exc:
        print(f"Could not read input: {exc}", file=sys.stderr)
        return 1
    if not text.strip():
        print("Input is empty.", file=sys.stderr)
        return 1

    try:
        report = analyze(text, use_perplexity=args.perplexity)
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
