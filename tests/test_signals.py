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


def test_openers_one_short_run_of_the_is_highlighted_but_stays_low() -> None:
    text = (
        "Officials met on Monday. The rover landed in a crater. The team cheered. "
        "The data arrived an hour later. Engineers checked the wheels. Nobody slept much. "
        "By Friday the first images were out."
    )
    r = openers.compute(sentences(text))
    assert r.level == "low"
    assert len(r.spans) == 3  # still marked so the writer can see it
    assert "doesn't raise the level" in r.explanation
    # A rarer word, or four of a common one, still counts.
    rare = text.replace("The rover", "Mars rover").replace("The team", "Mars team")
    rare = rare.replace("The data", "Mars data")
    assert openers.compute(sentences(rare)).level == "medium"


def test_openers_short_first_person_text_is_not_flagged() -> None:
    text = (
        "I've worked as an editor for years. The tools sold as the fix rewrite your prose. "
        "I wanted something else. This repo is a simple version. It keeps the heuristics."
    )
    assert openers.compute(sentences(text)).level == "low"


def test_openers_subject_first_alone_does_not_raise_the_level() -> None:
    text = " ".join(f"{w} said the plan was fine." for w in "She He They We It I".split() * 2)
    r = openers.compute(sentences(text))
    assert r.value == 1.0
    assert r.level == "low"
    assert r.spans == []
    assert "usual shape" in r.explanation


def test_openers_news_brief_with_quotes_names_and_numbers_stays_low() -> None:
    text = (
        "The county board voted 4-1 on Tuesday to close the Elm Street branch library. "
        "It was not a surprise. Thirty-one people spoke. Most of them wanted it kept open. "
        '"My kids learned to read in that building," said Dana Ruiz. '
        "She held up a library card from 1994. "
        '"You can\u2019t move that to a website." Board chair Tom Haley said the county '
        "could not justify the cost. The money will go to longer weekend hours downtown. "
        "Haley called it a hard choice. Commissioner Lena Ortiz called it a cut. "
        "The building is owned by the county."
    )
    sents = sentences(text)
    r = openers.compute(sents)
    assert r.level == "low"
    assert r.details["categories"]["quote"] == 2
    assert r.details["categories"]["number"] == 1
    assert "a name" not in r.advice  # names count as subjects, so the advice must not suggest them


def test_openers_keep_hyphenated_words_and_quote_marks() -> None:
    text = (
        "Thirty-one people spoke. Thirty-one more wrote in. Thirty-one is a lot. "
        '"Nobody expected that," she said. Then it ended.'
    )
    r = openers.compute(sentences(text))
    marked = [text[sp.start : sp.end] for sp in r.spans]
    assert marked == ["Thirty-one", "Thirty-one", "Thirty-one"]
    ops = openers._openers(sentences(text))
    assert text[ops[3].start : ops[3].end] == '"Nobody'
    assert ops[3].category == "quote"


def test_openers_fronted_phrases_are_not_subject_first() -> None:
    assert openers.classify("Inside", followed_by_comma=True) == "fronted phrase"
    assert openers.classify("Now") == "fronted phrase"
    assert openers.classify("As") == "conjunction"
    assert openers.classify("Still", followed_by_comma=True) == "connector"
    assert openers.classify("1932") == "number"
    assert openers.classify("Thirty-one") == "number"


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


def test_passive_wording_near_the_line_and_singular() -> None:
    sents = ["The vote was delayed."] + ["Nobody knew why." for _ in range(4)]
    one = sentences(" ".join(sents + ["Staff stayed late."] * 20))
    r = passive.compute(one)
    assert "1 of 25 sentences (4%) uses the passive" in r.explanation
    # 3 of 16 is 19%: just over the 18% line, and the explanation says so.
    close = sentences(" ".join(["The vote was delayed."] * 3 + ["Nobody knew."] * 13))
    r = passive.compute(close)
    assert r.level == "medium"
    assert "just over the 18% line" in r.explanation


def test_transitions_explanation_is_plain() -> None:
    once = "Furthermore, the plan works. Additionally, it is cheap."
    r = transitions.compute(once, word_count(once))
    # Under 100 words a rate would contradict the word count, so none is given.
    assert r.explanation.startswith("2 stock phrases in 8 words, too short to give a fair rate")
    assert "every 50 words" not in r.explanation
    assert "per 1,000" not in r.explanation
    assert "x2" not in r.explanation

    twice = "Furthermore, the plan works. Furthermore, it is cheap."
    r = transitions.compute(twice, word_count(twice))
    assert '"Furthermore" x2' in r.explanation

    long = once + " The rest of the piece is plain." * 25
    r = transitions.compute(long, word_count(long))
    assert "about one every 92 words" in r.explanation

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


def test_transitions_match_curly_apostrophes() -> None:
    straight = "It's important to note that the council met. In today's climate, that matters."
    curly = straight.replace("'", "\u2019")
    r_straight = transitions.compute(straight, word_count(straight))
    r_curly = transitions.compute(curly, word_count(curly))
    assert r_curly.details["counts"] == r_straight.details["counts"]
    assert len(r_curly.spans) == 2
    assert curly[r_curly.spans[0].start : r_curly.spans[0].end] == "It\u2019s important to note"


def test_extra_phrases_accept_curly_apostrophes() -> None:
    text = "We\u2019re thrilled to share this. We're thrilled to share that."
    r = transitions.compute(text, word_count(text), ["we\u2019re thrilled"])
    assert r.details["counts"] == {"we're thrilled": 2}


def test_transitions_pattern_rules() -> None:
    text = (
        "The library is not merely a building or a garden, but a bridge. "
        "Its design is simple yet profound. The town grew, proving that small places matter. "
        "The story reminds us that people care."
    )
    r = transitions.compute(text, word_count(text))
    assert set(r.details["counts"]) == set(transitions.RULE_LABELS)
    proving = next(s for s in r.spans if "ing that" in s.note)
    assert text[proving.start : proving.end] == "proving that"
    assert proving.note.startswith('"proving that"')  # the note quotes the words matched

    semicolon = "This lease isn\u2019t just about fixing a roof; it is about the town."
    r = transitions.compute(semicolon, word_count(semicolon))
    assert semicolon[r.spans[0].start : r.spans[0].end].startswith("isn\u2019t just")

    pronoun = "You are not just upgrading software; you are future-planning."
    r = transitions.compute(pronoun, word_count(pronoun))
    assert 'a "not just X, but Y" contrast' in r.details["counts"]


def test_transitions_trim_function_words_from_highlight() -> None:
    text = "Newsrooms navigate the new rules."
    r = transitions.compute(text, word_count(text))
    assert text[r.spans[0].start : r.spans[0].end] == "navigate"
    assert r.spans[0].note.startswith('"navigate"')  # the note names what is marked

    text = "It is a testament to the staff. Furthermore, it works."
    r = transitions.compute(text, word_count(text))
    assert '"a testament"' in r.explanation
    assert any(sp.note == 'stock phrase "a testament"' for sp in r.spans)


def test_transitions_one_stray_phrase_stays_low() -> None:
    from prose_signals.samples import load_sample

    text = load_sample("field-notes").replace("hardware store", "vibrant hardware store", 1)
    assert "vibrant" in text
    r = transitions.compute(text, word_count(text))
    assert r.level == "low"

    short = "Furthermore, the river rose."
    assert transitions.compute(short, word_count(short)).level == "low"


def test_transitions_descriptive_words_count_only_with_stronger_ones() -> None:
    travel = (
        "The pilot knows how to navigate the channel. A landscape painter works on deck. "
        "The town was a bustling mill stop. Her palette was vibrant."
    )
    r = transitions.compute(travel, word_count(travel))
    assert r.level == "low"
    assert len(r.spans) == 4  # still marked, so the writer can see them
    assert "only count alongside" in r.explanation

    model = travel + " Furthermore, the future is bright. Moreover, it matters."
    r = transitions.compute(model, word_count(model))
    assert sum(r.details["counts"].values()) == 6
    assert r.level == "high"


def test_rhythm_flagged_without_flat_window_still_points_somewhere() -> None:
    # Even lengths overall (variation under 0.40) but no 5-sentence window within 20%.
    lengths = [14, 20, 17, 23, 15, 21, 18, 24, 16, 19]
    text = " ".join(" ".join(["Word"] + ["word"] * (n - 1)) + "." for n in lengths)
    r = burstiness.compute(sentences(text))
    assert r.level != "low"
    # No run of three in the typical range, so the longest run of two is marked:
    # an elevated rhythm always has something to click.
    assert [sp.note for sp in r.spans] == ["2 sentences in a row, all 16 to 21 words long"]
    assert "vary less than" in r.explanation or "about the same length" in r.explanation


def test_rhythm_names_both_cutoffs_and_says_when_stretches_raise_it() -> None:
    text = '"Where are you going?" she asked. "Out," he said. ' + (
        "He walked to the store and bought some bread for the week. " * 10
    )
    r = burstiness.compute(sentences(text))
    assert r.level == "high"
    assert r.value >= burstiness.CV_HIGH  # high because of the stretches, not the score
    assert "Two stretches of 5 same-length sentences raise this to high." in r.explanation
    assert "about 12 words" in r.explanation and "12 to 12" not in r.explanation
    assert "Under 0.40" in r.explanation and "under 0.25" in r.explanation


def test_rhythm_flagged_by_score_highlights_the_longest_mid_length_run() -> None:
    lengths = [10, 18, 19, 17, 28, 12, 26, 11, 24, 18]
    text = " ".join(" ".join(["Word"] + ["word"] * (n - 1)) + "." for n in lengths)
    sents = sentences(text)
    r = burstiness.compute(sents)
    assert r.level != "low"
    assert len(r.spans) == 1
    assert (r.spans[0].start, r.spans[0].end) == (sents[1].start, sents[3].end)
    assert "highlighted" in r.explanation


def test_rhythm_one_flat_stretch_in_varied_text_stays_low() -> None:
    lengths = [12, 12, 12, 12, 12, 3, 30, 5, 28, 4, 25, 6]
    text = " ".join(" ".join(["Word"] + ["word"] * (n - 1)) + "." for n in lengths)
    r = burstiness.compute(sentences(text))
    assert r.value >= burstiness.CV_MEDIUM
    assert r.level == "low"
    assert len(r.spans) == 1


def test_tacked_on_ensuring_and_new_phrases() -> None:
    from prose_signals.signals import transitions

    text = (
        "We fixed the furnace, ensuring that you stay warm. We sealed the vents, making it "
        "easier to heat. It was a unique opportunity that pays dividends. Staff worked "
        "tirelessly. The bridge reopened, ensuring traffic could flow."
    )
    r = transitions.compute(text, 120)
    marked = [text[sp.start : sp.end] for sp in r.spans]
    assert marked == [
        "ensuring that",
        "making it easier",
        "a unique opportunity",
        "pays dividends",
        "tirelessly",
    ]  # ", ensuring traffic" is ordinary news syntax and is left alone


def test_essay_style_phrases_are_on_the_list() -> None:
    text = "In a world that prizes speed, the tension was palpable. We kept going."
    r = transitions.compute(text, word_count(text))
    assert set(r.details["counts"]) == {"in a world that", "palpable"}
