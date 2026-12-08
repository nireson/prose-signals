"""Stock phrases: tired connectors, filler and AI-favored phrasing.

Editors and detector vendors both point to the same handful of connectors and
filler phrases that chat models reach for. This signal counts them (as whole
words, case-insensitive, with straight or curly apostrophes), reports how often
they turn up, and highlights each one.

Besides the fixed list there are a few pattern rules for constructions rather
than words: the "not just X, but Y" contrast, "simple yet profound" pairs, and
a closing ", proving that..." or "reminds us that..." clause. They are plain
regular expressions, listed in ``PATTERN_RULES`` below.

The list is intentionally short and editable, and callers can add their own
(a publication's house list, say) through ``extra_phrases``. Every phrase here
is common in human writing too; the signal is about density, not presence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from ..models import Level, SignalResult, Span

KEY = "transitions"
LABEL = "Stock phrases"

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
        "beacon of",
        "bustling",
        "nestled",
        "vibrant",
    ),
}

# Constructions rather than fixed phrases. Each is (label shown to the writer, regex).
_WORD = r"[\w'’-]+"
PATTERN_RULES: tuple[tuple[str, str], ...] = (
    (
        '"not just X, but Y"',
        r"\b(?:not|[a-z]+n['’]t) (?:just|merely|only|simply) "
        + rf"{_WORD}(?: {_WORD}){{0,7}}[,;]? (?:but|it['’]s|it is|they['’]re|they are)\b",
    ),
    (
        '"simple yet profound" pair',
        r"\b[a-z]+ yet (?:profound|powerful|meaningful|significant|elegant|effective|vital|"
        r"essential|enduring|transformative)\b",
    ),
    (
        '"proving that" closer',
        r"(?<=, )(?:proving|reminding us|underscoring|highlighting|signaling|demonstrating) that\b",
    ),
    ('"reminds us that"', r"\breminds? us(?: all)? that\b"),
)

RATE_MEDIUM = 3.0  # hits per 1,000 words
RATE_HIGH = 6.0
MIN_DENOMINATOR = 100  # one phrase in a 10-word snippet should not read as 100 per 1,000

ADVICE = (
    "Cut the stock connectors. Most paragraphs need no transition at all, and where one "
    "helps, plain 'and', 'but' or 'so' does the job. Swap inflated words for plain ones."
)


def _pattern(phrase: str) -> re.Pattern[str]:
    """Whole-phrase, case-insensitive; an apostrophe matches straight or curly quotes."""
    body = re.escape(phrase.replace("’", "'").replace("‘", "'")).replace("'", "['’‘]")
    return re.compile(r"(?<![\w-])" + body + r"(?![\w-])", re.I)


_PATTERNS = [(phrase, _pattern(phrase)) for phrases in PHRASES.values() for phrase in phrases]
_PATTERNS += [(label, re.compile(rx, re.I)) for label, rx in PATTERN_RULES]

# Trailing function words are part of a phrase ("navigate the") but not worth tinting.
_TRAILING = re.compile(r"(?:\s+(?:the|of|to|a|an|that))+$", re.I)


def _trimmed_end(text: str, start: int, end: int) -> int:
    m = _TRAILING.search(text, start, end)
    return m.start() if m and m.start() > start else end


def load_phrase_file(path: str) -> list[str]:
    """Read one phrase per line; blank lines and lines starting with # are skipped."""
    with open(path, encoding="utf-8") as fh:
        lines = (line.strip() for line in fh)
        return [line.lower() for line in lines if line and not line.startswith("#")]


def compute(text: str, total_words: int, extra_phrases: Iterable[str] = ()) -> SignalResult:
    known = {p for p, _ in _PATTERNS}
    extra = (p.strip().lower().replace("’", "'") for p in extra_phrases)
    patterns = _PATTERNS + [(p, _pattern(p)) for p in dict.fromkeys(extra) if p and p not in known]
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

    spans = [Span(a, _trimmed_end(text, a, b), _note(phrase)) for a, b, phrase in hits]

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
        listed = ", ".join(f"{_quoted(p)} x{c}" if c > 1 else _quoted(p) for p, c in shown)
        every = round(max(total_words, MIN_DENOMINATOR) / n)
        pace = f"about one every {every} words" if every > 1 else "nearly every word"
        summary = (
            f"{n} stock phrase{'s' if n != 1 else ''} in {total_words:,} "
            f"word{'s' if total_words != 1 else ''}, {pace}: {listed}{tail}. "
            f"This flags more than one every {round(1000 / RATE_MEDIUM)} words, "
            "or any phrase used twice."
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


def _quoted(phrase: str) -> str:
    """Fixed phrases get quotes; pattern-rule labels already carry their own."""
    return phrase if phrase.startswith('"') else f'"{phrase}"'


def _note(phrase: str) -> str:
    if phrase.startswith('"'):
        return f"stock construction {phrase}"
    return f'stock phrase "{phrase}"'
