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
