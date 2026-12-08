"""Stock transitions and AI-favored phrasing.

Editors and detector vendors both point to the same handful of connectors and
filler phrases that chat models reach for. This signal counts them (as whole
words, case-insensitive), reports a rate per 1,000 words, and flags the
sentences that contain them.

The list is intentionally short and editable. Every phrase here is common in
human writing too; the signal is about density, not presence.
"""

from __future__ import annotations

import re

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
    ),
}

RATE_MEDIUM = 3.0  # hits per 1,000 words
RATE_HIGH = 6.0
MIN_DENOMINATOR = 100  # one phrase in a 10-word snippet should not read as 100 per 1,000

ADVICE = (
    "Cut the stock connectors. Most paragraphs need no transition at all, and where one "
    "helps, plain 'and', 'but' or 'so' does the job. Swap inflated words for plain ones."
)

_PATTERNS = [
    (phrase, group, re.compile(r"(?<![\w-])" + re.escape(phrase) + r"(?![\w-])", re.I))
    for group, phrases in PHRASES.items()
    for phrase in phrases
]


def compute(text: str, total_words: int) -> SignalResult:
    hits: list[tuple[int, int, str]] = []
    for phrase, _group, pat in _PATTERNS:
        hits.extend((m.start(), m.end(), phrase) for m in pat.finditer(text))
    hits.sort()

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

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    if repeat > 1:
        top = " Most frequent: " + ", ".join(f'"{p}" x{n}' for p, n in ranked) + "."
    elif ranked:
        top = " Found: " + ", ".join(f'"{p}"' for p, _ in ranked) + "."
    else:
        top = ""
    return SignalResult(
        key=KEY,
        label=LABEL,
        value=rate,
        level=level,
        explanation=(f"{len(hits)} stock phrase(s), {rate:.1f} per 1,000 words.{top}"),
        advice=ADVICE,
        spans=spans,
        details={"counts": counts},
    )
