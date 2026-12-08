"""Run every signal over a text and collect the results into a Report."""

from __future__ import annotations

import os
from collections.abc import Iterable

from .models import MIN_SENTENCES, MIN_WORDS, Report
from .signals import burstiness, openers, passive, perplexity, transitions
from .text import prose, sentences, word_count

_default_scorer: perplexity.Scorer | None = None


def analyze(
    text: str,
    *,
    use_perplexity: bool = False,
    scorer: perplexity.Scorer | None = None,
    extra_phrases: Iterable[str] = (),
) -> Report:
    """Measure every heuristic signal in ``text``.

    Set ``use_perplexity=True`` to add the GPT-2 perplexity signal (requires the
    ``perplexity`` extra), or pass your own ``scorer`` callable to use any other
    model (see ``perplexity.OpenAICompatScorer`` for a local server). Passing a
    scorer implies ``use_perplexity``. ``extra_phrases`` adds your own entries to
    the stock-phrase list, such as a publication's house list of tired phrases.
    """
    every = sentences(text)
    # Headings are titles, not sentences. List items count as sentences for passive
    # voice and perplexity but stay out of the rhythm and opener statistics.
    sents = [s for s in every if s.kind != "heading"]
    if not sents:
        # A lone line with no closing punctuation ("hi") looks like a title, but
        # as the whole input it is a sentence fragment: count it, so the report
        # doesn't say "1 word, 0 sentences".
        sents = every = [s._replace(kind="prose") for s in every]
    running = prose(every)
    total_words = word_count(text)

    results = [
        burstiness.compute(running),
        openers.compute(running),
        transitions.compute(text, total_words, extra_phrases),
        passive.compute(sents),
    ]

    if scorer is not None or use_perplexity:
        results.append(perplexity.compute(sents, scorer or _shared_scorer()))

    report = Report(
        text=text,
        word_count=total_words,
        sentence_count=len(sents),
        signals=results,
        prose_sentence_count=len(running),
    )
    if report.too_short:
        # On a short text, "nothing found" says little. Show it as not measured rather
        # than a reassuring low; anything that did fire is kept as an early read.
        for sig in results:
            if sig.level == "low":
                sig.measured = False
                sig.explanation = (
                    "No sentence breaks found, so this could not be measured. It needs at "
                    f"least {MIN_SENTENCES} sentences."
                    if report.no_breaks
                    else f"Not enough text to measure this fairly. It needs at least "
                    f"{MIN_SENTENCES} sentences and {MIN_WORDS} words."
                )
    return report


def _shared_scorer() -> perplexity.Scorer:
    """GPT-2 in-process, or a model server when ``PROSE_SIGNALS_PPL_URL`` is set."""
    global _default_scorer
    if _default_scorer is None:
        if os.environ.get("PROSE_SIGNALS_PPL_URL"):
            _default_scorer = perplexity.OpenAICompatScorer()
        else:
            perplexity.require_dependencies()
            _default_scorer = perplexity.GPT2Scorer()
    return _default_scorer


def perplexity_available() -> bool:
    """Whether ``use_perplexity=True`` can run without installing anything."""
    return bool(os.environ.get("PROSE_SIGNALS_PPL_URL")) or perplexity.dependencies_installed()
