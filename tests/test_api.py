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
    assert client.get("/api/health").json()["status"] == "ok"


def test_samples() -> None:
    names = [s["name"] for s in client.get("/api/samples").json()]
    assert "stock-explainer" in names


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
