"""Sentence-opener patterns.

Two things are checked:

1. Category dominance. Each sentence opening is sorted into a coarse bucket
   (subject-first, prepositional phrase, conjunction, connector such as
   "Moreover", -ly adverb, -ing participle, fronted phrase such as "Inside," or
   "Now", quotation, number, other). When one bucket covers most sentences, the
   prose reads templated. Subject-first is the default shape of an English
   sentence: news copy and encyclopedia prose open that way most of the time,
   and in testing it fired on human text more often than on model drafts. So a
   subject-first majority is reported but never raises the level. Shares are
   only compared once a text has enough sentences for a percentage to mean
   something.
2. Repeated first words. Three or more consecutive sentences opening with the
   same word ("The ... The ... The ...") are flagged wherever they occur. For
   common words such as "The" or "It", one run of three is highlighted but
   takes four in a row, or two separate runs, to raise the level.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

from ..models import Level, SignalResult, Span
from ..text import Sentence

KEY = "openers"
LABEL = "Sentence openers"

MIN_SENTENCES = 5  # below this, nothing is measured
MIN_SHARE_SENTENCES = 10  # below this, only repeated first words are checked
# (medium, high) share thresholds. Subject-first openers are normal in most prose.
THRESHOLDS: dict[str, tuple[float, float]] = {"subject-first": (0.80, 0.90)}
DEFAULT_THRESHOLDS = (0.50, 0.65)
RUN_LENGTH = 3
# Three sentences in a row opening with "The" or "It" are routine in news and
# reports (a NASA release did it once in 55 sentences). A run of one of these
# words is highlighted at three, but only raises the level at four, or when the
# text has two or more such runs.
COMMON_RUN_WORDS = frozenset("the a an it he she they i we you this there".split())
COMMON_RUN_LENGTH = 4

PREPOSITIONS = frozenset(
    "in on at for to from with without by of over under before after during through "
    "across between among around near into onto off within despite against".split()
)
CONJUNCTIONS = frozenset(
    "and but or so yet because although though while since if unless whereas when as "
    "once until whether".split()
)
# Place and time words that open a sentence as a fronted adverbial ("Inside, ...",
# "Now the town ..."). Fronting one of these is exactly the variety the advice asks for.
FRONTED = frozenset(
    "inside outside now today tonight yesterday tomorrow here later earlier soon "
    "afterward afterwards downstairs upstairs nearby elsewhere sometimes often".split()
)
DETERMINERS_PRONOUNS = frozenset(
    "the a an this that these those my your our their his her its i we you he she they it "
    "there".split()
)
CONNECTORS = frozenset(
    "however furthermore moreover additionally therefore thus consequently meanwhile "
    "ultimately instead still also then hence nevertheless nonetheless overall".split()
)
NOT_ADVERBS = frozenset({"only", "early", "family", "italy", "july", "reply", "supply"})
NUMBER_WORDS = frozenset(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy "
    "eighty ninety hundred thousand million billion dozens hundreds thousands millions "
    "half".split()
)
QUOTES = "\"“‘'"
# Buckets that never raise the level on their own (see the module docstring).
NEUTRAL = frozenset({"subject-first"})

ADVICE = (
    "Recast a few openers so no single pattern dominates: lead with a clause, a place or "
    "time, a number or a quote, or join two sentences that start the same way."
)


def classify(first_word: str, followed_by_comma: bool = False) -> str:
    """Sort a sentence's first word into a coarse opener bucket.

    ``followed_by_comma`` marks a fronted element ("Inside, the lights...",
    "Still, nobody..."): a word set off by a comma is not the subject.
    """
    w = first_word.lower()
    if w[:1] in QUOTES:
        return "quote"
    if w[:1].isdigit() or w.split("-")[0] in NUMBER_WORDS:
        return "number"
    if w in CONNECTORS:
        return "connector"
    if w in CONJUNCTIONS:
        return "conjunction"
    if w in PREPOSITIONS:
        return "prepositional"
    if w in FRONTED:
        return "fronted phrase"
    if followed_by_comma:
        return "fronted phrase"
    if w in DETERMINERS_PRONOUNS:
        return "subject-first"
    if w.endswith("ly") and w not in NOT_ADVERBS:
        return "adverb"
    if w.endswith("ing") and len(w) > 4:
        return "participle"
    if first_word[:1].isupper():
        return "subject-first"  # most likely a proper-noun subject
    return "other"


class _Opener(NamedTuple):
    sentence: Sentence
    word: str
    start: int  # character offset of the first word in the full text
    end: int
    category: str


_FIRST_WORD = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")


def _openers(sents: list[Sentence]) -> list[_Opener]:
    out: list[_Opener] = []
    for s in sents:
        m = _FIRST_WORD.search(s.text)
        if m is None:
            continue
        comma = s.text[m.end() : m.end() + 1] == ","
        quoted = s.text[:1] in QUOTES
        start = s.start if quoted else s.start + m.start()  # keep the opening quote mark
        category = "quote" if quoted else classify(m.group(), comma)
        out.append(_Opener(s, m.group(), start, s.start + m.end(), category))
    return out


def compute(sents: list[Sentence]) -> SignalResult:
    ops = _openers(sents)

    if len(ops) < MIN_SENTENCES:
        return SignalResult(
            key=KEY,
            label=LABEL,
            value=0.0,
            level="low",
            explanation=f"Needs at least {MIN_SENTENCES} sentences to compare openers.",
            advice=ADVICE,
            measured=False,
        )

    counts = Counter(op.category for op in ops)
    top_cat, top_n = counts.most_common(1)[0]
    share = top_n / len(ops)
    share_medium, share_high = THRESHOLDS.get(top_cat, DEFAULT_THRESHOLDS)
    share_tested = len(ops) >= MIN_SHARE_SENTENCES

    runs = _repeated_runs(ops)
    in_run = {k for a, b, _ in runs for k in range(a, b + 1)}

    spans: list[Span] = []
    dominant = share_tested and share > share_medium
    neutral = top_cat in NEUTRAL
    if neutral:
        dominant = False  # reported, but not highlighted or counted (see docstring)
    for k, op in enumerate(ops):
        if k in in_run:
            continue
        if dominant and op.category == top_cat:
            spans.append(Span(op.start, op.end, f"opens {top_cat}"))
    for a, b, word in runs:
        n = b - a + 1
        spans.extend(
            Span(
                ops[k].start,
                ops[k].end,
                f'{k - a + 1} of {n} sentences in a row opening with "{word}"',
            )
            for k in range(a, b + 1)
        )
    spans.sort(key=lambda sp: sp.start)

    share_level: Level = "low"
    if dominant and share > share_high:
        share_level = "high"
    elif dominant:
        share_level = "medium"

    strong = [r for r in runs if not _routine(r)]
    routine = [r for r in runs if _routine(r)]
    if len(strong) >= 2:
        run_level: Level = "high"
    elif strong or len(routine) >= 2:
        run_level = "medium"
    else:
        run_level = "low"
    order = {"low": 0, "medium": 1, "high": 2}
    level: Level = max(share_level, run_level, key=order.__getitem__)

    if not share_tested:
        share_text = (
            f"Too few sentences ({len(ops)}) to judge the mix of openers; "
            f"that needs {MIN_SHARE_SENTENCES}."
        )
    elif neutral and share <= share_medium:
        share_text = f"{share:.0%} of sentences open {_describe(top_cat)}, a normal mix."
    elif neutral:
        share_text = (
            f"{share:.0%} of sentences open {_describe(top_cat)}. That is the usual shape "
            "of an English sentence, so on its own it does not raise the level."
        )
    else:
        share_text = (
            f"{share:.0%} of sentences open {_describe(top_cat)}. "
            f"Above {share_medium:.0%} reads as templated."
        )
    if runs:
        described = "; ".join(
            f'{_count_word(b - a + 1)} sentences in a row start with "{w}"' for a, b, w in runs
        )
        run_text = described[0].upper() + described[1:] + "."
        if run_level == "low":
            run_text += (
                f' A short run of "{routine[0][2]}" is common in news and reports, so on '
                "its own it doesn't raise the level."
            )
    elif share_level == "low":
        run_text = "No word opens three sentences in a row."
    else:
        run_text = ""
    # Lead with whatever set the level, so the first sentence explains the badge.
    if runs and order[run_level] >= order[share_level]:
        parts = [run_text, share_text]
    else:
        parts = [share_text, run_text]
    parts = [p for p in parts if p]

    return SignalResult(
        key=KEY,
        label=LABEL,
        value=share,
        level=level,
        explanation=" ".join(parts),
        advice=ADVICE,
        spans=spans,
        details={"categories": dict(counts), "repeated_runs": len(runs)},
    )


def _describe(cat: str) -> str:
    return {
        "subject-first": 'with the subject, as in "The report..." or "She..."',
        "prepositional": "with a prepositional phrase",
        "connector": 'with a connector such as "However"',
        "conjunction": "with a conjunction",
        "adverb": "with an -ly adverb",
        "participle": "with an -ing word",
        "fronted phrase": 'with a fronted phrase such as "Inside,"',
        "quote": "with a quotation",
        "number": "with a number",
    }.get(cat, "the same way")


def _repeated_runs(ops: list[_Opener]) -> list[tuple[int, int, str]]:
    runs: list[tuple[int, int, str]] = []
    i = 0
    while i < len(ops):
        j = i
        word = ops[i].word.lower()
        while j + 1 < len(ops) and ops[j + 1].word.lower() == word:
            j += 1
        if j - i + 1 >= RUN_LENGTH:
            runs.append((i, j, ops[i].word))
        i = j + 1
    return runs


def _routine(run: tuple[int, int, str]) -> bool:
    """A three-sentence run of a common word such as "The" (see COMMON_RUN_WORDS)."""
    a, b, word = run
    return word.lower() in COMMON_RUN_WORDS and b - a + 1 < COMMON_RUN_LENGTH


def _count_word(n: int) -> str:
    words = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
    return words.get(n, str(n))
