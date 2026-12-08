from prose_signals.text import sentences, word_count, words


def test_offsets_round_trip() -> None:
    text = "First one here. Second one!  Third?\n\nNew paragraph without a stop\nNext line."
    for s in sentences(text):
        assert text[s.start : s.end] == s.text


def test_splits_on_terminal_punctuation_and_blank_lines() -> None:
    text = "One. Two! Three?\n\nA heading\n\nBody text."
    assert [s.text for s in sentences(text)] == [
        "One.",
        "Two!",
        "Three?",
        "A heading",
        "Body text.",
    ]


def test_abbreviations_and_initials_do_not_split() -> None:
    text = "Dr. Alvarez met J. Smith at 9 a.m. on Main St. downtown. They talked."
    got = [s.text for s in sentences(text)]
    assert got == ["Dr. Alvarez met J. Smith at 9 a.m. on Main St. downtown.", "They talked."]


def test_closing_quote_stays_with_sentence() -> None:
    text = '"We stayed," she said. "Nobody left."'
    assert [s.text for s in sentences(text)] == ['"We stayed," she said.', '"Nobody left."']


def test_words_handle_contractions() -> None:
    assert words("It's the county's 2nd flood.") == ["It's", "the", "county's", "2nd", "flood"]
    assert word_count("") == 0


def test_initials_before_a_name_do_not_split() -> None:
    got = [s.text for s in sentences("Analysts at J.P. Morgan were surprised. They sold.")]
    assert got == ["Analysts at J.P. Morgan were surprised.", "They sold."]
