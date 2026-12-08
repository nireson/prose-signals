from prose_signals import analyze, list_samples, load_sample
from prose_signals.models import SignalResult, Span, build_segments


def test_segments_tile_text_without_gaps() -> None:
    text = "abcdefghij"
    sigs = [
        SignalResult("a", "A", 0, "high", "", spans=[Span(2, 6)]),
        SignalResult("b", "B", 0, "high", "", spans=[Span(4, 8)]),
    ]
    segs = build_segments(text, sigs)
    assert "".join(s.text for s in segs) == text
    assert [(s.text, s.signals) for s in segs] == [
        ("ab", ()),
        ("cd", ("a",)),
        ("ef", ("a", "b")),
        ("gh", ("b",)),
        ("ij", ()),
    ]


def test_report_serializes() -> None:
    d = analyze(load_sample("stock-explainer")).to_dict()
    assert set(d) == {
        "word_count",
        "sentence_count",
        "elevated_count",
        "too_short",
        "signals",
        "segments",
    }
    assert [s["key"] for s in d["signals"]] == ["burstiness", "openers", "transitions", "passive"]


def test_samples_land_where_expected() -> None:
    levels = {
        name: {s.key: s.level for s in analyze(load_sample(name)).signals}
        for name in list_samples()
    }
    # Human field notes: nothing elevated.
    assert set(levels["field-notes"].values()) == {"low"}
    # Formulaic explainer: rhythm and stock phrases both high.
    assert levels["stock-explainer"]["burstiness"] == "high"
    assert levels["stock-explainer"]["transitions"] == "high"
    # Dry human memo: passive voice high, no stock phrases.
    assert levels["agency-memo"]["passive"] == "high"
    assert levels["agency-memo"]["transitions"] == "low"


def test_empty_text() -> None:
    report = analyze("")
    assert report.word_count == 0
    assert report.elevated == []


def test_too_short_is_reported_not_scored() -> None:
    report = analyze("Hi.")
    assert report.too_short
    assert report.to_dict()["too_short"] is True
    measured = {s.key: s.measured for s in report.signals}
    assert measured["burstiness"] is False and measured["openers"] is False


def test_extra_phrases_extend_the_list() -> None:
    text = "We are thrilled to share this update. The update ships today."
    counts = analyze(text, extra_phrases=["thrilled to share"]).signals[2].details["counts"]
    assert counts == {"thrilled to share": 1}


def test_short_text_never_reports_a_reassuring_low() -> None:
    r = analyze("I went home. It was late. The dog barked.")
    assert r.too_short
    assert all(not s.measured for s in r.signals if s.level == "low")
    d = r.to_dict()
    assert all(s["measured"] is False for s in d["signals"])


def test_short_text_keeps_what_did_fire() -> None:
    r = analyze("Furthermore, it works. Moreover, it is cheap.")
    stock = next(s for s in r.signals if s.key == "transitions")
    assert r.too_short and stock.measured and stock.level != "low"
