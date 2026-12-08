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

MIN_SENTENCES = 4
WINDOW = 5
BAND = 0.20  # a window is "flat" if every sentence is within +/-20% of the window mean
CV_HIGH = 0.25  # below this the whole text reads as metronomic
CV_MEDIUM = 0.40

ADVICE = (
    "Vary sentence length on purpose. Read the highlighted stretch aloud; where the "
    "rhythm settles into a steady beat, join two sentences or cut one short."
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

    level: Level
    if cv < CV_HIGH or len(spans) >= 2:
        level = "high"
    elif cv < CV_MEDIUM or spans:
        level = "medium"
    else:
        level = "low"

    return SignalResult(
        key=KEY,
        label=LABEL,
        value=cv,
        level=level,
        explanation=(
            f"Sentence lengths vary by a coefficient of {cv:.2f} "
            f"(mean {mean:.1f} words). Varied human prose usually lands around 0.4 to 0.7."
        ),
        advice=ADVICE,
        spans=spans,
        details={"mean_length": round(mean, 2), "lengths": lengths},
    )
