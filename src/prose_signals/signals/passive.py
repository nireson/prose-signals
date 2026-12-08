"""Passive-voice density.

A regex heuristic: a form of "to be" followed (optionally after an adverb or
"not") by a past participle. Participles are guessed from -ed/-en endings plus a
list of common irregulars, with a stoplist for frequent -en words that are not
participles ("often", "even", "children"). It will miss some passives and catch
some adjectives ("was tired"); the signal is about density across a text.
"""

from __future__ import annotations

import re

from ..models import Level, SignalResult, Span
from ..text import Sentence

KEY = "passive"
LABEL = "Passive voice"

DENSITY_MEDIUM = 0.18
DENSITY_HIGH = 0.30
NEAR = 0.02  # within two points of a line, the explanation says so

_IRREGULAR = (
    "done gone known seen made taken given written broken stolen chosen driven hidden "
    "shown grown thrown drawn found held kept built sent spent bought brought caught "
    "fought taught thought paid said told sold left lost meant met run won hit set cut "
    "put read spread shut hurt led fed"
).split()
_NOT_PARTICIPLE = frozenset(
    "often even open seven eleven garden children women men kitchen listen happen citizen "
    "heaven oxygen token screen between need speed feed seed indeed bed red shed been "
    # Participles that usually describe a state or feeling rather than an action
    # done to the subject ("she was tired", "the store is closed").
    "tired interested excited worried pleased married closed located supposed "
    "concerned bored scared frightened surprised amazed annoyed confused delighted "
    "disappointed embarrassed exhausted relieved satisfied shocked stunned thrilled "
    "upset engaged retired dressed crowded packed gone".split()
)

_BE = r"\b(?:am|is|are|was|were|be|been|being)\b"
_MIDDLE = r"(?:\s+(?:not|never|also|already|still|just|often|always|even|being|\w+ly))?"
_CANDIDATE = r"\s+([A-Za-z]+(?:ed|en)|" + "|".join(_IRREGULAR) + r")\b"
_PASSIVE = re.compile(_BE + _MIDDLE + _CANDIDATE, re.IGNORECASE)

ADVICE = (
    "Recast the highlighted passives so the actor leads: 'the council cut the budget', "
    "not 'the budget was cut'. Keep a passive where the actor is unknown or beside the point."
)


def is_passive(sentence: str) -> bool:
    return any(m.group(1).lower() not in _NOT_PARTICIPLE for m in _PASSIVE.finditer(sentence))


def compute(sents: list[Sentence]) -> SignalResult:
    if not sents:
        return SignalResult(
            key=KEY,
            label=LABEL,
            value=0.0,
            level="low",
            explanation="No sentences found.",
            measured=False,
        )

    spans = [Span(s.start, s.end, "passive construction") for s in sents if is_passive(s.text)]
    density = len(spans) / len(sents)

    level: Level
    if density > DENSITY_HIGH:
        level = "high"
    elif density > DENSITY_MEDIUM:
        level = "medium"
    else:
        level = "low"

    n = len(spans)
    cut = DENSITY_HIGH if level == "high" else DENSITY_MEDIUM
    # Right next to a line, say so: 19% against an 18% line is a close call.
    near = ""
    if level != "low" and density - cut < NEAR:
        near = f", just over the {cut:.0%} line" + (" for high" if level == "high" else "")
    elif level == "low" and DENSITY_MEDIUM - density < NEAR and n:
        near = f", just under the {DENSITY_MEDIUM:.0%} line"
    return SignalResult(
        key=KEY,
        label=LABEL,
        value=density,
        level=level,
        explanation=(
            f"{n} of {len(sents)} sentence{'s' if len(sents) != 1 else ''} "
            f"({density:.0%}{near}) use{'s' if n == 1 else ''} the passive voice "
            f'("was cut" rather than "cut"). This flags above {DENSITY_MEDIUM:.0%}; '
            "news and feature writing usually stays below that."
        ),
        advice=ADVICE,
        spans=spans,
    )
