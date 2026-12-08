from conftest import hand_written
from prose_signals import analyze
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
    d = analyze(hand_written("stock-explainer")).to_dict()
    assert set(d) == {
        "word_count",
        "sentence_count",
        "elevated_count",
        "too_short",
        "no_sentence_breaks",
        "short_reason",
        "prose_sentence_count",
        "signals",
        "segments",
    }
    assert [s["key"] for s in d["signals"]] == ["burstiness", "openers", "transitions", "passive"]


def test_hand_written_fixtures_land_where_expected() -> None:
    levels = {
        name: {s.key: s.level for s in analyze(hand_written(name)).signals}
        for name in ("field-notes", "stock-explainer", "agency-memo")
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


def test_text_without_sentence_breaks_says_so() -> None:
    report = analyze("word " * 300)
    assert report.too_short and report.no_breaks
    assert report.short_reason.startswith("Couldn't find sentence breaks")
    assert "sentence breaks" in report.signals[0].explanation
    # A genuinely short text keeps the "too short" wording.
    short = analyze("One line. Two lines.")
    assert short.too_short and not short.no_breaks
    assert short.short_reason.startswith("Too short")


def test_repeated_accented_opener_is_caught() -> None:
    text = (
        "Ángela walked to the market on a cold morning in early spring. Ángela bought bread, "
        "cheese and a small jar of honey there. Ángela carried everything home in a canvas bag "
        "her mother made. Then the rain started, heavy and sudden, over the whole valley. "
        "Ángela did not mind at all. The bread stayed dry under her coat the whole way home, "
        "which surprised her. Later that evening the neighbors came over to eat with her family. "
        "Nobody stayed past ten, because everyone had work in the morning."
    )
    report = analyze(text)
    assert report.sentence_count == 8
    openers = next(s for s in report.signals if s.key == "openers")
    assert 'start with "Ángela"' in openers.explanation
    notes = [sp.note for sp in openers.spans]
    assert notes[:3] == [f'{k} of 3 sentences in a row opening with "Ángela"' for k in (1, 2, 3)]


def test_prose_sentence_count_leaves_out_headings_and_items() -> None:
    text = "## Plan\n\nWe met. We talked.\n\n- First item here.\n- Second item here.\n"
    d = analyze(text).to_dict()
    assert d["sentence_count"] == 4
    assert d["prose_sentence_count"] == 2


def test_lowercase_sentence_starts_get_their_own_reason() -> None:
    para = (
        "the council met on tuesday to talk about the budget for the coming year and "
        "the long list of road repairs. "
    )
    report = analyze(para * 8)
    assert report.no_breaks
    assert "start with a lowercase letter" in report.short_reason


def test_a_lone_fragment_counts_as_one_sentence() -> None:
    report = analyze("hi")
    assert report.word_count == 1
    assert report.sentence_count == 1
