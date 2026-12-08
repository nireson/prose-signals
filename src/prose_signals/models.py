"""Data types shared by every signal and by the analyzer."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import pairwise
from typing import Any, Literal

Level = Literal["low", "medium", "high"]

# Below these, the report says the text is too short to judge.
MIN_SENTENCES = 5
MIN_WORDS = 80


@dataclass(frozen=True)
class Span:
    """A character range in the original text that a signal wants the writer to look at."""

    start: int
    end: int
    note: str = ""


@dataclass
class SignalResult:
    """The outcome of one signal measured over a whole text.

    ``value`` is the signal's headline number (its meaning differs per signal and is
    described in ``explanation``). ``level`` is a coarse read of how strongly the
    signal fired. ``spans`` point at the passages that caused it.
    """

    key: str
    label: str
    value: float
    level: Level
    explanation: str
    advice: str = ""
    spans: list[Span] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    # False when the text was too short to measure this signal at all. A front end
    # should show "not enough text" rather than a reassuring "low".
    measured: bool = True

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["value"] = round(self.value, 4)
        return data


@dataclass(frozen=True)
class Segment:
    """A contiguous slice of text plus the signal keys that flagged it (possibly none).

    Segments tile the full text with no gaps, so a front end can render them in order
    and wrap the flagged ones in highlight markup.
    """

    start: int
    end: int
    text: str
    signals: tuple[str, ...] = ()


@dataclass
class Report:
    text: str
    word_count: int
    sentence_count: int
    signals: list[SignalResult]

    @property
    def too_short(self) -> bool:
        """True when the text is too short for the signals to say much."""
        return self.sentence_count < MIN_SENTENCES or self.word_count < MIN_WORDS

    @property
    def elevated(self) -> list[SignalResult]:
        """Signals at medium or high."""
        return [s for s in self.signals if s.level != "low"]

    def segments(self) -> list[Segment]:
        return build_segments(self.text, self.signals)

    def to_dict(self) -> dict[str, Any]:
        return {
            "word_count": self.word_count,
            "sentence_count": self.sentence_count,
            "elevated_count": len(self.elevated),
            "too_short": self.too_short,
            "signals": [s.to_dict() for s in self.signals],
            "segments": [asdict(seg) for seg in self.segments()],
        }


def build_segments(text: str, signals: list[SignalResult]) -> list[Segment]:
    """Split ``text`` at every span boundary and record which signals cover each piece."""
    bounds = {0, len(text)}
    for sig in signals:
        for sp in sig.spans:
            bounds.add(max(0, min(sp.start, len(text))))
            bounds.add(max(0, min(sp.end, len(text))))
    edges = sorted(bounds)

    segments: list[Segment] = []
    for a, b in pairwise(edges):
        if a == b:
            continue
        keys = tuple(
            sig.key for sig in signals if any(sp.start <= a and b <= sp.end for sp in sig.spans)
        )
        segments.append(Segment(start=a, end=b, text=text[a:b], signals=keys))
    return segments
