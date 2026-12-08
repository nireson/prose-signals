import io
import json
import math

import pytest

from prose_signals import analyze
from prose_signals.signals import perplexity
from prose_signals.text import sentences

TEXT = (
    "The city council approved the new budget on Tuesday night after a long debate. "
    "The plan includes more money for roads and parks across the whole county. "
    "My neighbor's goat ate the agenda before anyone could read the third page. "
    "Officials said the changes would take effect at the start of next year."
)


def fake_scorer(sentence: str) -> float:
    """Pretend the goat sentence is surprising and everything else is predictable."""
    return 120.0 if "goat" in sentence else 12.0


def test_low_perplexity_sentences_are_flagged() -> None:
    r = perplexity.compute(sentences(TEXT), fake_scorer)
    assert r.key == "perplexity"
    assert r.level == "high"  # 3 of 4 sentences below the threshold
    flagged = [TEXT[s.start : s.end] for s in r.spans]
    assert len(flagged) == 3
    assert not any("goat" in f for f in flagged)
    assert r.value == pytest.approx(12.0)


def test_nan_scores_and_short_sentences_are_skipped() -> None:
    r = perplexity.compute(sentences("Too short. Also short. Tiny."), lambda _: math.nan)
    assert r.level == "low"
    assert "at least 3" in r.explanation


def test_analyze_accepts_custom_scorer() -> None:
    report = analyze(TEXT, scorer=fake_scorer)
    assert [s.key for s in report.signals][-1] == "perplexity"


def test_analyze_skips_perplexity_by_default() -> None:
    assert "perplexity" not in [s.key for s in analyze(TEXT).signals]


def test_missing_extra_raises_before_scoring(monkeypatch: pytest.MonkeyPatch) -> None:
    from prose_signals import PerplexityUnavailableError, analyzer

    monkeypatch.setattr(perplexity, "dependencies_installed", lambda: False)
    monkeypatch.setattr(analyzer, "_default_scorer", None)
    with pytest.raises(PerplexityUnavailableError):
        analyze("Short text.", use_perplexity=True)


def test_openai_compat_response_parsing() -> None:
    data = {"choices": [{"logprobs": {"token_logprobs": [None, -1.0, -3.0]}}]}
    assert perplexity.perplexity_from_completion(data) == pytest.approx(math.exp(2.0))
    # Ollama-style response: no prompt logprobs at all.
    with pytest.raises(perplexity.PerplexityUnavailableError, match="echo"):
        perplexity.perplexity_from_completion({"choices": [{"text": ""}]})


def test_openai_compat_scorer_sends_echo_request(monkeypatch) -> None:
    seen = {}

    def fake_urlopen(req, timeout):
        seen["url"] = req.full_url
        seen["body"] = json.loads(req.data)
        payload = {"choices": [{"logprobs": {"token_logprobs": [None, -2.0, -2.0]}}]}
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(perplexity.urllib.request, "urlopen", fake_urlopen)
    scorer = perplexity.OpenAICompatScorer("http://localhost:9999/v1/", "tiny")
    assert round(scorer("A sentence to score."), 3) == round(2.718281828**2, 3)
    assert seen["url"] == "http://localhost:9999/v1/completions"
    assert seen["body"]["echo"] is True and seen["body"]["max_tokens"] == 0
