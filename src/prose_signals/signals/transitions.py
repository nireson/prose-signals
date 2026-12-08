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
Two guards keep it from flagging human prose on thin evidence: a single hit
never raises the level, and plain descriptive words ("vibrant", "bustling",
"landscape") are highlighted but only counted when a stronger stock phrase is
also present.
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
        "first and foremost",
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
        "in a world where",
        "in a world that",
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
        "ever-evolving",
        "rapidly evolving",
        "pivotal",
        "multifaceted",
        "a testament to",
        "game-changer",
        "game changer",
        "future-proof",
        "future-proofing",
        "peace of mind",
        "take the leap",
        "robust",
        "seamless",
        "seamlessly",
        "transformative",
        "paramount",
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
        "a unique opportunity",
        "pays dividends",
        "pay dividends",
        "tirelessly",
        "palpable",
    ),
    # Ordinary descriptive words that chat models overuse in scene-setting. A travel
    # writer uses them literally, so on their own they never raise the level; they
    # count only when the text also has a stronger stock phrase.
    "scenery": (
        "landscape",
        "navigate the",
        "navigating the",
        "bustling",
        "nestled",
        "vibrant",
    ),
}
WEAK = frozenset(PHRASES["scenery"])

# Constructions rather than fixed phrases. Each is (description shown to the writer,
# regex). The writer sees the words that matched plus this description.
_WORD = r"[\w'’-]+"
_RESTART = (
    r"(?:but|(?:it|this|that|they|you|we)['’](?:s|re)|(?:it|this|that|he|she) is|"
    r"(?:they|you|we) are)"
)
PATTERN_RULES: tuple[tuple[str, str], ...] = (
    (
        'a "not just X, but Y" contrast',
        r"\b(?:not|[a-z]+n['’]t) (?:just|merely|only|simply) "
        + rf"{_WORD}(?: {_WORD}){{0,7}}[,;]? {_RESTART}\b",
    ),
    (
        'a "simple yet profound" pair',
        r"\b[a-z]+ yet (?:profound|powerful|meaningful|significant|elegant|effective|vital|"
        r"essential|enduring|transformative)\b",
    ),
    (
        'a tacked-on ", ...ing" clause',
        r"(?<=, )(?:(?:proving|reminding us|underscoring|highlighting|signaling|demonstrating|"
        r"ensuring) that|ensuring (?:you|your|every|everyone|our)|making it (?:easier|"
        r"harder|possible|simple|essential|a\b))\b",
    ),
    ('a "reminds us that" line', r"\breminds? us(?: all)? that\b"),
)
RULE_LABELS = frozenset(label for label, _ in PATTERN_RULES)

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
    # Trim trailing function words so the highlight, the note and the summary all
    # name the same words the writer sees marked.
    hits = [
        (a, b if phrase in RULE_LABELS else _trimmed_end(text, a, b), phrase)
        for a, b, phrase in kept
    ]

    strong = [h for h in hits if h[2] not in WEAK]
    weak = [h for h in hits if h[2] in WEAK]
    counted = hits if strong else []

    counts: dict[str, int] = {}
    shown_as: dict[str, str] = {}
    for a, b, phrase in counted:
        counts[phrase] = counts.get(phrase, 0) + 1
        shown_as.setdefault(phrase, _display(text[a:b], phrase))

    rate = len(counted) / max(total_words, MIN_DENOMINATOR) * 1000
    spans = [Span(a, b, _note(text[a:b], phrase, counted=bool(strong))) for a, b, phrase in hits]

    level: Level
    repeat = max(counts.values(), default=0)
    if len(counted) < 2:
        level = "low"  # one stray phrase says nothing, however short the text
    elif rate > RATE_HIGH or repeat >= 3:
        level = "high"
    elif rate > RATE_MEDIUM or repeat >= 2:
        level = "medium"
    else:
        level = "low"

    rule = (
        f"This flags more than one every {round(1000 / RATE_MEDIUM)} words, "
        "or any phrase used twice."
    )
    if not counted:
        summary = "No stock phrases found."
        if weak:
            names = ", ".join(dict.fromkeys(_display(text[a:b], p) for a, b, p in weak))
            summary = (
                f"No stock phrases found. Also marked: {names}. Words like these are "
                "common in ordinary description, so they only count alongside other "
                "stock phrases."
            )
    else:
        ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        shown = ranked[:6]
        more = len(ranked) - len(shown)
        tail = f", and {more} more" if more else ""
        n = len(counted)
        listed = ", ".join(_listed(shown_as[p], p, c) for p, c in shown)
        if total_words < MIN_DENOMINATOR:
            pace = "too short to give a fair rate"
        else:
            every = round(total_words / n)
            pace = f"about one every {every} words" if every > 1 else "nearly every word"
        summary = (
            f"{n} stock phrase{'s' if n != 1 else ''} in {total_words:,} "
            f"word{'s' if total_words != 1 else ''}, {pace}: {listed}{tail}. {rule}"
        )
        if n == 1:
            summary += " One phrase on its own does not raise the level."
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


def _listed(shown: str, phrase: str, count: int) -> str:
    if count == 1:
        return shown
    # Two different "not just" sentences are the same construction, not the same words.
    return f"{phrase} x{count}" if phrase in RULE_LABELS else f"{shown} x{count}"


def _display(matched: str, phrase: str) -> str:
    """The words as they appear in the text, quoted; long pattern matches are shortened."""
    words = " ".join(matched.split())
    if phrase in RULE_LABELS:
        parts = words.split()
        if len(parts) > 8:
            words = " ".join(parts[:4]) + " ... " + " ".join(parts[-2:])
    return f'"{words}"'


def _note(matched: str, phrase: str, counted: bool = True) -> str:
    if phrase in RULE_LABELS:
        return f"{_display(matched, phrase)}, {phrase}"
    if phrase in WEAK and not counted:
        return (
            f"{_display(matched, phrase)}, a descriptive word that only counts "
            "alongside other stock phrases"
        )
    return f"stock phrase {_display(matched, phrase)}"
