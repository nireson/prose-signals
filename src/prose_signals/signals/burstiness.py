"""Sentence-length variation ("burstiness").

People write in uneven rhythms: a long winding sentence, then a short one.
Language models tend to settle into a steady cadence where most sentences land
near the same length. This signal measures that with the coefficient of
variation (standard deviation / mean) of sentence word counts, and flags any
window of consecutive sentences whose lengths sit inside a narrow band.
"""

from __future__ import annotations

import statistics

from ..models import Level, SignalResult, Span
from ..text import Sentence, words

KEY = "burstiness"
LABEL = "Sentence rhythm"

MIN_SENTENCES = 5  # same floor as the report's too-short check
WINDOW = 5
BAND = 0.20  # a window is "flat" if every sentence is within +/-20% of the window mean
CV_HIGH = 0.25  # below this the whole text reads as metronomic
CV_MEDIUM = 0.40

ADVICE = (
    "Vary sentence length on purpose. Read the highlighted stretch aloud; where the "
    "rhythm settles into a steady beat, join two sentences or cut one short."
)
MIN_RUN = 3  # shortest run of mid-length sentences worth pointing at when no window is flat


def _whole_text_advice(lo: int, hi: int) -> str:
    return (
        f"Vary sentence length on purpose. Across the piece most sentences run {lo} to {hi} "
        "words; break up a long one in each paragraph, or add a short one."
    )


def compute(sents: list[Sentence]) -> SignalResult:
    if len(sents) < MIN_SENTENCES:
        return SignalResult(
            key=KEY,
            label=LABEL,
            value=0.0,
            level="low",
            explanation=f"Needs at least {MIN_SENTENCES} sentences to measure rhythm.",
            advice=ADVICE,
            measured=False,
        )

    lengths = [len(words(s.text)) for s in sents]
    mean = statistics.fmean(lengths)
    cv = statistics.pstdev(lengths) / mean if mean else 0.0

    spans: list[Span] = []
    i = 0
    while i <= len(lengths) - WINDOW:
        window = lengths[i : i + WINDOW]
        w_mean = statistics.fmean(window)
        if w_mean and all(abs(n - w_mean) <= BAND * w_mean for n in window):
            spans.append(
                Span(
                    sents[i].start,
                    sents[i + WINDOW - 1].end,
                    f"{WINDOW} sentences in a row, all about {w_mean:.0f} words long",
                )
            )
            i += WINDOW
        else:
            i += 1

    # The level follows the whole-text score. Flat windows raise it, but one flat
    # stretch in otherwise varied prose is common in human writing, so on its own it
    # is highlighted without raising the level.
    level: Level
    if cv < CV_HIGH or (cv < CV_MEDIUM and len(spans) >= 2):
        level = "high"
    elif cv < CV_MEDIUM or len(spans) >= 2:
        level = "medium"
    else:
        level = "low"

    lo, hi = _middle_range(lengths)
    n = len(spans)
    advice = ADVICE
    if level != "low" and not spans:
        # Elevated on the whole-text score alone: point at the longest run of
        # mid-length sentences so there is still something to look at.
        run = _longest_run(lengths, lo, hi)
        if run is not None:
            a, b = run
            spans.append(
                Span(
                    sents[a].start,
                    sents[b].end,
                    f"{b - a + 1} sentences in a row, all {lo} to {hi} words long",
                )
            )
        else:
            advice = _whole_text_advice(lo, hi)

    if level == "low" and spans:
        verdict = "Sentence lengths are well mixed overall; one stretch settles into a steady beat."
    elif level == "low":
        verdict = "Sentence lengths are nicely mixed, which is how most human prose reads."
    elif cv < CV_HIGH:
        verdict = "Most sentences are about the same length. Varied writing mixes short and long."
    elif cv < CV_MEDIUM:
        verdict = "Sentence lengths vary less than in most human prose."
    else:
        verdict = "Overall the lengths vary, but some stretches settle into a steady beat."
    if n:
        flat = f" {n} stretch{'es' if n != 1 else ''} of {WINDOW} same-length sentences."
    elif spans:
        flat = " The longest run of sentences in that range is highlighted."
    else:
        flat = ""
    return SignalResult(
        key=KEY,
        label=LABEL,
        value=cv,
        level=level,
        explanation=(
            f"{verdict} Typical sentence: {lo} to {hi} words.{flat} "
            f"(Variation score {cv:.2f}; under {CV_MEDIUM:.1f} reads as even, higher is fine.)"
        ),
        advice=advice,
        spans=spans,
        details={"mean_length": round(mean, 2), "lengths": lengths},
    )


def _middle_range(lengths: list[int]) -> tuple[int, int]:
    """The 25th to 75th percentile of sentence lengths, as whole words."""
    if len(lengths) < 2:
        return (lengths[0], lengths[0]) if lengths else (0, 0)
    q = statistics.quantiles(lengths, n=4, method="inclusive")
    return round(q[0]), round(q[2])


def _longest_run(lengths: list[int], lo: int, hi: int) -> tuple[int, int] | None:
    """Index range of the longest run of sentences whose lengths sit inside ``lo..hi``."""
    best: tuple[int, int] | None = None
    start = None
    for i, n in enumerate([*lengths, -1]):
        if lo <= n <= hi:
            start = i if start is None else start
            continue
        if start is not None:
            if i - start >= MIN_RUN and (best is None or i - start > best[1] - best[0] + 1):
                best = (start, i - 1)
            start = None
    return best
