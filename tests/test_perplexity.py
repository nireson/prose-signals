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


def _fake_server(monkeypatch, *, ollama: bool = False, echo: bool = True) -> list[dict]:
    """Patch urlopen with a tiny vLLM- or Ollama-like server; returns the request log."""
    seen: list[dict] = []

    def fake_urlopen(req, timeout):
        url = req if isinstance(req, str) else req.full_url
        if url.endswith("/api/version"):
            if ollama:
                return io.BytesIO(b'{"version": "0.40.0"}')
            raise perplexity.urllib.error.URLError(ConnectionRefusedError())
        body = json.loads(req.data)
        seen.append({"url": url, "body": body, "timeout": timeout})
        prompt = body["prompt"]
        n = len(prompt.split())
        offsets = [0, *range(1, n), len(prompt)]  # one token per word, then one generated
        payload = {
            "choices": [
                {
                    "text": (prompt if echo else "") + " x",
                    "logprobs": {
                        "token_logprobs": [None] + [-2.0] * (n - 1) + [-9.0],
                        "text_offset": offsets,
                    },
                }
            ]
        }
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(perplexity.urllib.request, "urlopen", fake_urlopen)
    return seen


def test_openai_compat_scorer_sends_echo_request(monkeypatch) -> None:
    seen = _fake_server(monkeypatch)
    scorer = perplexity.OpenAICompatScorer("http://localhost:9999/v1/", "tiny")
    # The generated token (-9.0) is not part of the text and is left out.
    assert round(scorer("A sentence to score here."), 3) == round(math.exp(2.0), 3)
    assert len(seen) == 2  # one short probe, then the sentence
    assert seen[0]["timeout"] < seen[1]["timeout"]
    assert seen[1]["url"] == "http://localhost:9999/v1/completions"
    assert seen[1]["body"]["echo"] is True and seen[1]["body"]["max_tokens"] == 1
    scorer("Another sentence to score.")
    assert len(seen) == 3  # the probe runs once


def test_openai_compat_scorer_refuses_ollama_before_sending_text(monkeypatch) -> None:
    seen = _fake_server(monkeypatch, ollama=True)
    scorer = perplexity.OpenAICompatScorer("http://localhost:11434/v1", "qwen")
    with pytest.raises(perplexity.PerplexityUnavailableError, match="is Ollama"):
        scorer("A sentence to score here.")
    assert seen == []


def test_openai_compat_scorer_refuses_servers_without_echo(monkeypatch) -> None:
    _fake_server(monkeypatch, echo=False)
    scorer = perplexity.OpenAICompatScorer("http://localhost:9999/v1", "tiny")
    with pytest.raises(perplexity.PerplexityUnavailableError, match="can't score existing text"):
        scorer("A sentence to score here.")


def test_openai_compat_scorer_config_errors_are_plain(monkeypatch) -> None:
    with pytest.raises(perplexity.PerplexityUnavailableError, match="web address"):
        perplexity.OpenAICompatScorer("notaurl", "x")
    monkeypatch.delenv("PROSE_SIGNALS_PPL_MODEL", raising=False)
    with pytest.raises(perplexity.PerplexityUnavailableError, match="PROSE_SIGNALS_PPL_MODEL"):
        perplexity.OpenAICompatScorer("http://localhost:9999/v1")

    def refused(req, timeout):
        raise perplexity.urllib.error.URLError(ConnectionRefusedError(61, "Connection refused"))

    monkeypatch.setattr(perplexity.urllib.request, "urlopen", refused)
    scorer = perplexity.OpenAICompatScorer("http://localhost:9999/v1", "tiny")
    with pytest.raises(perplexity.PerplexityUnavailableError) as info:
        scorer("A sentence to score here.")
    assert "nothing is listening at that address" in str(info.value)
    assert "Errno" not in str(info.value)
