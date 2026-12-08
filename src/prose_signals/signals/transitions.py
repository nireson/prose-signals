"""Stock transitions and AI-favored phrasing.

Editors and detector vendors both point to the same handful of connectors and
filler phrases that chat models reach for. This signal counts them (as whole
words, case-insensitive), reports a rate per 1,000 words, and flags the
sentences that contain them.

The list is intentionally short and editable, and callers can add their own
(a publication's house list, say) through ``extra_phrases``. Every phrase here
is common in human writing too; the signal is about density, not presence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from ..models import Level, SignalResult, Span

KEY = "transitions"
LABEL = "Stock transitions"

PHRASES: dict[str, tuple[str, ...]] = {
    "connector": (
        "furthermore",
        "moreover",
        "additionally",
        "consequently",
        "in addition",
        "in conclusion",
        "in summary",
        "ultimately",
        "that said",
    ),
    "throat-clearing": (
        "it's important to note",
        "it is important to note",
        "it's worth noting",
        "it is worth noting",
        "it's crucial to",
        "it is crucial to",
        "in today's",
        "in the realm of",
        "when it comes to",
        "at the end of the day",
        "let's explore",
        "let's dive",
    ),
    "inflated vocabulary": (
        "delve",
        "delves",
        "delving",
        "tapestry",
        "underscore",
        "underscores",
        "leverage",
        "leveraging",
        "navigate the",
        "navigating the",
        "ever-evolving",
        "rapidly evolving",
        "pivotal",
        "multifaceted",
        "a testament to",
        "game-changer",
        "robust",
        "seamless",
        "seamlessly",
        "transformative",
        "paramount",
        "landscape",
        "fabric of",
        "ripple effect",
        "ripple effects",
        "existential",
        "crucial role",
        "vital role",
        "a vital step",
        "paving the way",
        "pave the way",
        "signaling a shift",
        "signals a shift",
        "serves as a reminder",
        "in an era of",
    ),
}

RATE_MEDIUM = 3.0  # hits per 1,000 words
RATE_HIGH = 6.0
MIN_DENOMINATOR = 100  # one phrase in a 10-word snippet should not read as 100 per 1,000

ADVICE = (
    "Cut the stock connectors. Most paragraphs need no transition at all, and where one "
    "helps, plain 'and', 'but' or 'so' does the job. Swap inflated words for plain ones."
)


def _pattern(phrase: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w-])" + re.escape(phrase) + r"(?![\w-])", re.I)


_PATTERNS = [(phrase, _pattern(phrase)) for phrases in PHRASES.values() for phrase in phrases]


def load_phrase_file(path: str) -> list[str]:
    """Read one phrase per line; blank lines and lines starting with # are skipped."""
    with open(path, encoding="utf-8") as fh:
        lines = (line.strip() for line in fh)
        return [line.lower() for line in lines if line and not line.startswith("#")]


def compute(text: str, total_words: int, extra_phrases: Iterable[str] = ()) -> SignalResult:
    known = {p for p, _ in _PATTERNS}
    patterns = _PATTERNS + [
        (p.lower(), _pattern(p)) for p in dict.fromkeys(extra_phrases) if p.lower() not in known
    ]
    hits: list[tuple[int, int, str]] = []
    for phrase, pat in patterns:
        hits.extend((m.start(), m.end(), phrase) for m in pat.finditer(text))
    # Where two phrases overlap ("vital role" inside "plays a vital role"), keep the first,
    # longest match so one passage is not counted twice.
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    kept: list[tuple[int, int, str]] = []
    for h in hits:
        if not kept or h[0] >= kept[-1][1]:
            kept.append(h)
    hits = kept

    counts: dict[str, int] = {}
    for _, _, phrase in hits:
        counts[phrase] = counts.get(phrase, 0) + 1

    rate = len(hits) / max(total_words, MIN_DENOMINATOR) * 1000

    spans = [Span(a, b, f'stock phrase "{phrase}"') for a, b, phrase in hits]

    level: Level
    repeat = max(counts.values(), default=0)
    if rate > RATE_HIGH or repeat >= 3:
        level = "high"
    elif rate > RATE_MEDIUM or repeat >= 2:
        level = "medium"
    else:
        level = "low"

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    shown = ranked[:6]
    more = len(ranked) - len(shown)
    tail = f", and {more} more" if more else ""
    if not hits:
        summary = "No stock phrases found."
    else:
        n = len(hits)
        listed = ", ".join(f'"{p}" x{c}' if c > 1 else f'"{p}"' for p, c in shown)
        summary = (
            f"{n} stock phrase{'s' if n != 1 else ''} ({rate:.1f} per 1,000 words; "
            f"this flags above {RATE_MEDIUM:.0f}, or any phrase used twice): {listed}{tail}."
        )
    return SignalResult(
        key=KEY,
        label=LABEL,
        value=rate,
        level=level,
        explanation=summary,
        advice=ADVICE,
        spans=spans,
        details={"counts": counts},
    )
