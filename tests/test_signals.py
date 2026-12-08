from prose_signals.signals import burstiness, openers, passive, transitions
from prose_signals.text import sentences, word_count

FLAT = " ".join(
    [
        "The data showed a clear trend in user behavior over time.",
        "The chart revealed steady growth in monthly active subscribers.",
        "The report flagged several concerns about platform reliability.",
        "The team scheduled a meeting to review the quarterly metrics.",
        "The board approved the budget for the upcoming product launch.",
        "The launch unveiled a new tier for premium subscribers globally.",
    ]
)

VARIED = (
    "She paused. Then everything moved at once: phones rang, an editor was shouting "
    "from across the room, and somebody had spilled coffee on the wire copy. It was a "
    "Thursday. The kind of Thursday where you skip lunch and call it research. Nobody "
    "complained."
)


def test_burstiness_flags_flat_rhythm() -> None:
    r = burstiness.compute(sentences(FLAT))
    assert r.level == "high"
    assert r.value < 0.25
    assert r.spans, "expected a flagged window"


def test_burstiness_passes_varied_rhythm() -> None:
    r = burstiness.compute(sentences(VARIED))
    assert r.level == "low"
    assert r.value > 0.6


def test_burstiness_needs_enough_sentences() -> None:
    r = burstiness.compute(sentences("Short. Text."))
    assert r.level == "low"
    assert "at least" in r.explanation


def test_openers_flags_repeated_first_word() -> None:
    r = openers.compute(sentences(FLAT))
    assert r.level == "medium"  # a six-sentence run of "The"; too few sentences for shares
    assert r.details["repeated_runs"] == 1
    # Only the repeated first words are highlighted, not whole sentences.
    assert {FLAT[s.start : s.end] for s in r.spans} == {"The"}


def test_openers_two_runs_is_high() -> None:
    r = openers.compute(sentences(FLAT + " A dog barked. " + FLAT))
    assert r.details["repeated_runs"] == 2
    assert r.level == "high"


def test_openers_short_first_person_text_is_not_flagged() -> None:
    text = (
        "I've worked as an editor for years. The tools sold as the fix rewrite your prose. "
        "I wanted something else. This repo is a simple version. It keeps the heuristics."
    )
    assert openers.compute(sentences(text)).level == "low"


def test_openers_subject_first_alone_caps_at_medium() -> None:
    text = " ".join(f"{w} said the plan was fine." for w in "She He They We It I".split() * 2)
    r = openers.compute(sentences(text))
    assert r.value == 1.0
    assert r.level == "medium"
    assert "templated" in r.explanation


def test_openers_fronted_phrases_are_not_subject_first() -> None:
    assert openers.classify("Inside", followed_by_comma=True) == "fronted phrase"
    assert openers.classify("Now") == "fronted phrase"
    assert openers.classify("As") == "conjunction"
    assert openers.classify("Still", followed_by_comma=True) == "connector"
    assert openers.classify("1932") == "other"


def test_openers_classifies_buckets() -> None:
    assert openers.classify("Moreover") == "connector"
    assert openers.classify("Quietly") == "adverb"
    assert openers.classify("Only") != "adverb"
    assert openers.classify("Across") == "prepositional"
    assert openers.classify("Walking") == "participle"
    assert openers.classify("Because") == "conjunction"
    assert openers.classify("Maria") == "subject-first"


def test_openers_varied_text_is_low() -> None:
    text = (
        "At dawn the boats went out. Because the tide was wrong, two came back. "
        "Slowly the rest followed. Nobody spoke on the dock. Under the gulls, a man "
        "sorted nets. And then the rain started."
    )
    assert openers.compute(sentences(text)).level == "low"


def test_transitions_counts_whole_phrases_only() -> None:
    text = (
        "Furthermore, the plan works. Moreover, it is cheap. We will delve into it. "
        "The robustness tests passed."  # "robustness" must not match "robust"
    )
    r = transitions.compute(text, word_count(text))
    assert r.details["counts"] == {"furthermore": 1, "moreover": 1, "delve": 1}
    assert r.level == "high"
    assert [text[s.start : s.end] for s in r.spans] == ["Furthermore", "Moreover", "delve"]


def test_transitions_clean_text_is_low() -> None:
    text = "The council voted 5-2 on Tuesday. Two members walked out."
    r = transitions.compute(text, word_count(text))
    assert r.level == "low"
    assert r.spans == []


def test_passive_detection() -> None:
    assert passive.is_passive("The budget was cut by the council.")
    assert passive.is_passive("The report was quietly released on Friday.")
    assert passive.is_passive("Stories are often overlooked.")
    assert not passive.is_passive("The council cut the budget.")
    assert not passive.is_passive("She is often late.")
    assert not passive.is_passive("The doors were open all night.")
    assert not passive.is_passive("They were children then.")


def test_passive_density_levels() -> None:
    heavy = "The vote was delayed. The memo was leaked. The staff were told. Nobody knew."
    r = passive.compute(sentences(heavy))
    assert r.level == "high"
    assert len(r.spans) == 3
    assert passive.compute([]).level == "low"


def test_transitions_explanation_is_plain() -> None:
    once = "Furthermore, the plan works. Additionally, it is cheap."
    r = transitions.compute(once, word_count(once))
    assert r.explanation.startswith("2 stock phrases (")
    assert "x2" not in r.explanation

    twice = "Furthermore, the plan works. Furthermore, it is cheap."
    r = transitions.compute(twice, word_count(twice))
    assert '"furthermore" x2' in r.explanation

    none = "The council voted on Tuesday."
    assert transitions.compute(none, word_count(none)).explanation == "No stock phrases found."


def test_transitions_lists_overflow_count() -> None:
    text = " ".join(
        f"{p.capitalize()} matters."
        for p in [
            "delve",
            "tapestry",
            "pivotal",
            "robust",
            "seamless",
            "paramount",
            "transformative",
            "multifaceted",
        ]
    )
    r = transitions.compute(text, word_count(text))
    assert "and 2 more" in r.explanation


def test_passive_skips_states_and_feelings() -> None:
    for s in [
        "She was tired after the shift.",
        "He was interested in the job.",
        "The store is closed on Sundays.",
        "We were excited to go.",
    ]:
        assert not passive.is_passive(s), s
    assert passive.is_passive("The bridge was built in 1932.")
