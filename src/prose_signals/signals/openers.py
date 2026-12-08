"""Sentence-opener patterns.

Two things are checked:

1. Category dominance. Each sentence opening is sorted into a coarse bucket
   (subject-first, prepositional phrase, conjunction, connector such as
   "Moreover", -ly adverb, -ing participle, other). When one bucket covers
   most sentences, the prose reads templated. Subject-first is the default
   shape of an English sentence, so it gets a higher bar than the others.
2. Repeated first words. Three or more consecutive sentences opening with the
   same word ("The ... The ... The ...") are flagged wherever they occur.
"""

from __future__ import annotations

from collections import Counter

from ..models import Level, SignalResult, Span
from ..text import Sentence, words

KEY = "openers"
LABEL = "Sentence openers"

MIN_SENTENCES = 5
# (medium, high) share thresholds. Subject-first openers are normal in most prose.
THRESHOLDS: dict[str, tuple[float, float]] = {"subject-first": (0.80, 0.90)}
DEFAULT_THRESHOLDS = (0.50, 0.65)
RUN_LENGTH = 3

PREPOSITIONS = frozenset(
    "in on at for to from with without by of over under before after during through "
    "across between among around near into onto off within despite against".split()
)
CONJUNCTIONS = frozenset(
    "and but or so yet because although though while since if unless whereas when".split()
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

ADVICE = (
    "Recast a few openers so no single pattern dominates: lead with a clause, a place, "
    "a number, a name or a quote instead of the same subject-first construction."
)


def classify(first_word: str) -> str:
    w = first_word.lower()
    if w in CONNECTORS:
        return "connector"
    if w in CONJUNCTIONS:
        return "conjunction"
    if w in PREPOSITIONS:
        return "prepositional"
    if w in DETERMINERS_PRONOUNS:
        return "subject-first"
    if w.endswith("ly") and w not in NOT_ADVERBS:
        return "adverb"
    if w.endswith("ing") and len(w) > 4:
        return "participle"
    if first_word[:1].isupper():
        return "subject-first"  # most likely a proper-noun subject
    return "other"


def compute(sents: list[Sentence]) -> SignalResult:
    firsts = [(s, (words(s.text) or [""])[0]) for s in sents]
    firsts = [(s, w) for s, w in firsts if w]

    if len(firsts) < MIN_SENTENCES:
        return SignalResult(
            key=KEY,
            label=LABEL,
            value=0.0,
            level="low",
            explanation=f"Needs at least {MIN_SENTENCES} sentences to compare openers.",
            advice=ADVICE,
        )

    cats = [classify(w) for _, w in firsts]
    counts = Counter(cats)
    top_cat, top_n = counts.most_common(1)[0]
    share = top_n / len(cats)
    share_medium, share_high = THRESHOLDS.get(top_cat, DEFAULT_THRESHOLDS)

    spans: list[Span] = []
    if share > share_medium:
        spans.extend(
            Span(s.start, s.end, f"opens {top_cat}")
            for (s, _), c in zip(firsts, cats, strict=True)
            if c == top_cat
        )

    runs = _repeated_runs(firsts)
    for start_idx, end_idx, word in runs:
        spans.append(
            Span(
                firsts[start_idx][0].start,
                firsts[end_idx][0].end,
                f'{end_idx - start_idx + 1} sentences in a row open with "{word}"',
            )
        )

    level: Level
    if share > share_high or len(runs) >= 2:
        level = "high"
    elif share > share_medium or runs:
        level = "medium"
    else:
        level = "low"

    run_note = f" Found {len(runs)} run(s) of repeated first words." if runs else ""
    return SignalResult(
        key=KEY,
        label=LABEL,
        value=share,
        level=level,
        explanation=f"{share:.0%} of sentences open {top_cat}.{run_note}",
        advice=ADVICE,
        spans=spans,
        details={"categories": dict(counts), "repeated_runs": len(runs)},
    )


def _repeated_runs(firsts: list[tuple[Sentence, str]]) -> list[tuple[int, int, str]]:
    runs: list[tuple[int, int, str]] = []
    i = 0
    while i < len(firsts):
        j = i
        word = firsts[i][1].lower()
        while j + 1 < len(firsts) and firsts[j + 1][1].lower() == word:
            j += 1
        if j - i + 1 >= RUN_LENGTH:
            runs.append((i, j, firsts[i][1]))
        i = j + 1
    return runs
