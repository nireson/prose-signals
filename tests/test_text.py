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


def test_headings_and_list_items_are_tagged() -> None:
    text = (
        "## Security\n\nThe data is encrypted. Backups run nightly.\n\n"
        "Access anywhere\n\n"
        "- Log in from a phone\n- Share files with your accountant\n"
        "1. Pick a plan.\n2. Move your records.\n\n"
        "**Bottom line**\n\nIt works."
    )
    got = [(s.text, s.kind) for s in sentences(text)]
    assert got == [
        ("Security", "heading"),
        ("The data is encrypted.", "prose"),
        ("Backups run nightly.", "prose"),
        ("Access anywhere", "heading"),
        ("Log in from a phone", "item"),
        ("Share files with your accountant", "item"),
        ("Pick a plan.", "item"),
        ("Move your records.", "item"),
        ("**Bottom line**", "heading"),
        ("It works.", "prose"),
    ]
    for s in sentences(text):
        assert text[s.start : s.end] == s.text


def test_headings_do_not_hide_flat_rhythm() -> None:
    from prose_signals import analyze
    from prose_signals.samples import load_sample

    plain = load_sample("stock-explainer")
    paragraphs = plain.split("\n\n")
    titles = ["## Why it matters", "The bigger picture", "**Looking ahead**", "What comes next"]
    headed = "\n\n".join(f"{t}\n\n{p}" for t, p in zip(titles, paragraphs, strict=False))
    base, with_heads = analyze(plain), analyze(headed)
    assert with_heads.sentence_count == base.sentence_count
    assert with_heads.signals[0].value == base.signals[0].value < 0.40
    assert with_heads.signals[0].level == base.signals[0].level != "low"


def test_accented_words_stay_whole() -> None:
    assert words("José Núñez said the café in Zürich was naïve.") == [
        "José", "Núñez", "said", "the", "café", "in", "Zürich", "was", "naïve",
    ]  # fmt: skip


def test_sentences_can_start_with_accents_brands_and_currency() -> None:
    text = (
        "Prices rose 5%. iPhone sales fell. $40 was the price. Ángela left. "
        "¿Qué pasa? Then it ended. It rained and. then it stopped."
    )
    got = [s.text for s in sentences(text)]
    assert got == [
        "Prices rose 5%.",
        "iPhone sales fell.",
        "$40 was the price.",
        "Ángela left.",
        "¿Qué pasa?",
        "Then it ended.",
        "It rained and. then it stopped.",  # a plain lowercase word doesn't start one
    ]


def test_long_bold_headline_is_a_heading() -> None:
    text = (
        "**Oakhaven Approves Funding for Historic 'Sunset Point' Library Branch**\n\n"
        "The council voted on Tuesday."
    )
    kinds = [s.kind for s in sentences(text)]
    assert kinds == ["heading", "prose"]
