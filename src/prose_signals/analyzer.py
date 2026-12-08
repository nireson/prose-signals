"""Run every signal over a text and collect the results into a Report."""

from __future__ import annotations

from .models import Report
from .signals import burstiness, openers, passive, perplexity, transitions
from .text import sentences, word_count

_default_scorer: perplexity.GPT2Scorer | None = None


def analyze(
    text: str,
    *,
    use_perplexity: bool = False,
    scorer: perplexity.Scorer | None = None,
) -> Report:
    """Measure every heuristic signal in ``text``.

    Set ``use_perplexity=True`` to add the GPT-2 perplexity signal (requires the
    ``perplexity`` extra), or pass your own ``scorer`` callable to use any other
    model. Passing a scorer implies ``use_perplexity``.
    """
    sents = sentences(text)
    total_words = word_count(text)

    results = [
        burstiness.compute(sents),
        openers.compute(sents),
        transitions.compute(text, total_words),
        passive.compute(sents),
    ]

    if scorer is not None or use_perplexity:
        results.append(perplexity.compute(sents, scorer or _shared_scorer()))

    return Report(
        text=text,
        word_count=total_words,
        sentence_count=len(sents),
        signals=results,
    )


def _shared_scorer() -> perplexity.GPT2Scorer:
    global _default_scorer
    if _default_scorer is None:
        perplexity.require_dependencies()
        _default_scorer = perplexity.GPT2Scorer()
    return _default_scorer
