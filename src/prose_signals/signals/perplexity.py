"""Optional per-sentence perplexity from a small public language model.

Perplexity measures how surprised a language model is by a piece of text.
Machine-generated prose tends to pick high-probability words, so a model like
GPT-2 finds it unsurprising (low perplexity). Human prose wanders more.

This signal is optional because it needs PyTorch and a ~500 MB model download.
Install with ``uv sync --extra perplexity``. Any callable that maps a string to a
perplexity value can be passed as the scorer, which is how the tests run
without the model.

Caveat: GPT-2 is old. Modern models write text it finds only moderately
predictable, and plain, formulaic human writing (press releases, recipes) can
score low. Treat this as one more signal, never a verdict.
"""

from __future__ import annotations

import importlib.util
import math
import os
import statistics
from collections.abc import Callable
from typing import Any

from ..models import Level, SignalResult, Span
from ..text import Sentence, words

KEY = "perplexity"
LABEL = "Predictability (perplexity)"

DEFAULT_MODEL = "gpt2"
MIN_WORDS = 6  # very short sentences give noisy perplexity
LOW_PERPLEXITY = 25.0  # rough GPT-2 cut-off for "very predictable" sentences
SHARE_MEDIUM = 0.30
SHARE_HIGH = 0.50

Scorer = Callable[[str], float]

ADVICE = (
    "The highlighted sentences are the most predictable ones in the piece. Replace the "
    "expected word or claim with the specific one only you know: a name, a number, a "
    "detail you saw."
)


class PerplexityUnavailableError(RuntimeError):
    """Raised when the optional perplexity dependencies are not installed."""


def dependencies_installed() -> bool:
    return all(importlib.util.find_spec(m) is not None for m in ("torch", "transformers"))


def require_dependencies() -> None:
    if not dependencies_installed():
        raise PerplexityUnavailableError(
            "Perplexity needs the optional extra: uv sync --extra perplexity"
        )


class GPT2Scorer:
    """Perplexity from a Hugging Face causal language model (GPT-2 by default).

    The model loads on first use and stays in memory.
    """

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or os.environ.get("PROSE_SIGNALS_PPL_MODEL", DEFAULT_MODEL)
        self._model: Any = None
        self._tokenizer: Any = None

    def _load(self) -> None:
        require_dependencies()
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self._model = AutoModelForCausalLM.from_pretrained(self.model_name)
        self._model.eval()

    def __call__(self, text: str) -> float:  # pragma: no cover - needs the model
        import torch

        if self._model is None:
            self._load()
        enc = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        if enc["input_ids"].shape[1] < 2:
            return float("nan")
        with torch.no_grad():
            out = self._model(**enc, labels=enc["input_ids"])
        return math.exp(out.loss.item())


def compute(sents: list[Sentence], scorer: Scorer) -> SignalResult:
    scored: list[tuple[Sentence, float]] = []
    for s in sents:
        if len(words(s.text)) < MIN_WORDS:
            continue
        ppl = scorer(s.text)
        if not math.isnan(ppl):
            scored.append((s, ppl))

    if len(scored) < 3:
        return SignalResult(
            key=KEY,
            label=LABEL,
            value=0.0,
            level="low",
            explanation=f"Needs at least 3 sentences of {MIN_WORDS}+ words to score perplexity.",
            advice=ADVICE,
        )

    values = [p for _, p in scored]
    median = statistics.median(values)
    low = [(s, p) for s, p in scored if p < LOW_PERPLEXITY]
    share = len(low) / len(scored)

    level: Level
    if share > SHARE_HIGH:
        level = "high"
    elif share > SHARE_MEDIUM:
        level = "medium"
    else:
        level = "low"

    return SignalResult(
        key=KEY,
        label=LABEL,
        value=median,
        level=level,
        explanation=(
            f"Median sentence perplexity is {median:.1f}. {len(low)} of {len(scored)} "
            f"scored sentences fall below {LOW_PERPLEXITY:.0f}, which the model finds "
            "highly predictable."
        ),
        advice=ADVICE,
        spans=[Span(s.start, s.end, f"perplexity {p:.1f}") for s, p in low],
        details={
            "scores": [round(p, 2) for p in values],
            "stdev": round(statistics.pstdev(values), 2),
        },
    )
