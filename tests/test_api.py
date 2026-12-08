import pytest
from fastapi.testclient import TestClient

from prose_signals import api
from prose_signals.signals.perplexity import PerplexityUnavailableError

client = TestClient(api.app)


def test_index_serves_demo_page() -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "prose-signals" in r.text


def test_health() -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["max_chars"] == api.MAX_CHARS
    assert isinstance(body["perplexity_available"], bool)


def test_too_long_gives_plain_message_without_echo() -> None:
    text = "word " * (api.MAX_CHARS // 5 + 10)
    r = client.post("/api/analyze", json={"text": text})
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert isinstance(detail, str) and "characters" in detail
    assert "word word" not in r.text


def test_samples() -> None:
    samples = client.get("/api/samples").json()
    assert "stock-explainer" in [s["name"] for s in samples]
    assert all(s["title"] for s in samples)


def test_analyze() -> None:
    r = client.post("/api/analyze", json={"text": "Moreover, it works. Furthermore, it is cheap."})
    assert r.status_code == 200
    body = r.json()
    assert body["word_count"] == 7
    assert any(seg["signals"] for seg in body["segments"])


def test_analyze_rejects_empty() -> None:
    assert client.post("/api/analyze", json={"text": ""}).status_code == 422
    assert client.post("/api/analyze", json={"text": "   "}).status_code == 422


def test_perplexity_unavailable_returns_501(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_args: object, **_kwargs: object) -> None:
        raise PerplexityUnavailableError("not installed")

    monkeypatch.setattr(api, "analyze", boom)
    r = client.post("/api/analyze", json={"text": "Hello there.", "perplexity": True})
    assert r.status_code == 501


def test_extra_phrases_are_flagged() -> None:
    text = "Our cash flow is fine this year. The cash flow report is out. " * 3
    r = client.post("/api/analyze", json={"text": text, "extra_phrases": ["cash flow"]})
    assert r.status_code == 200
    stock = next(s for s in r.json()["signals"] if s["key"] == "transitions")
    assert stock["details"]["counts"] == {"cash flow": 6}


def test_unknown_field_is_refused_plainly() -> None:
    r = client.post("/api/analyze", json={"text": "Hello there.", "extra_phrase": ["x"]})
    assert r.status_code == 422
    assert r.json()["detail"].startswith("Unknown field 'extra_phrase'")


def test_too_many_or_too_long_phrases() -> None:
    long = client.post("/api/analyze", json={"text": "Hi.", "extra_phrases": ["x" * 81]})
    many = client.post("/api/analyze", json={"text": "Hi.", "extra_phrases": ["x"] * 201})
    for r in (long, many):
        assert r.status_code == 422
        assert "extra_phrases" in r.json()["detail"]


def test_length_message_rounds_the_word_count() -> None:
    r = client.post("/api/analyze", json={"text": "x" * (api.MAX_CHARS + 1)})
    if api.MAX_CHARS == 50000:
        assert "about 8,000 words" in r.json()["detail"]


def test_bakery_sample_ships_its_phrase_list_and_it_changes_the_result() -> None:
    from pathlib import Path

    samples = {s["name"]: s for s in client.get("/api/samples").json()}
    bakery = samples["bakery-newsletter"]
    assert "thrilled to share" in bakery["phrases"]
    assert samples["field-notes"]["phrases"] == []
    # The packaged list is a copy of the one in examples/.
    example = Path(__file__).parent.parent / "examples" / "brand-voice-phrases.txt"
    packaged = Path(__file__).parent.parent / "src/prose_signals/samples/brand-voice-phrases.txt"
    assert example.read_text(encoding="utf-8") == packaged.read_text(encoding="utf-8")

    def stock(extra: list[str]) -> str:
        body = {"text": bakery["text"], "extra_phrases": extra}
        data = client.post("/api/analyze", json=body).json()
        return next(s["level"] for s in data["signals"] if s["key"] == "transitions")

    assert stock([]) == "low"
    assert stock(bakery["phrases"]) == "high"
