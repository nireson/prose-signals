import json

import pytest

from conftest import fixture_path, hand_written
from prose_signals.cli import main


def test_check_sample_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(fixture_path("stock-explainer")), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["elevated_count"] >= 2


def test_check_file_with_highlight(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    f = tmp_path / "draft.txt"
    f.write_text("Furthermore, it works. Moreover, it is cheap. Additionally, it is fast.")
    assert main(["check", str(f), "--highlight", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Stock phrases" in out
    assert "[[Furthermore]]{T}" in out
    assert "T = Stock phrases" in out


def test_missing_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", "does-not-exist.txt"]) == 1
    assert "Could not read" in capsys.readouterr().err


def test_samples_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["samples"]) == 0
    out = capsys.readouterr().out
    assert "evening-star-1900-galveston " in out
    model_line = next(
        ln for ln in out.splitlines() if ln.startswith("evening-star-1900-galveston-q")
    )
    assert model_line.split()[1] == "MODEL"
    assert "field-notes" not in out  # the hand-written fixtures are not samples


def test_non_utf8_file_gives_a_plain_message(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    f = tmp_path / "latin1.txt"
    f.write_bytes(b"Caf\xe9 is good. The caf\xe9 was closed.\n")
    assert main(["check", str(f)]) == 1
    assert "not UTF-8" in capsys.readouterr().err


def test_phrases_file(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    phrases = tmp_path / "house.txt"
    phrases.write_text("# house list\nthrilled to share\n")
    draft = tmp_path / "draft.txt"
    draft.write_text("We are thrilled to share this. It ships today.")
    assert main(["check", str(draft), "--json", "--phrases", str(phrases)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["signals"][2]["details"]["counts"] == {"thrilled to share": 1}


def test_short_text_says_so(capsys: pytest.CaptureFixture[str], tmp_path) -> None:
    f = tmp_path / "hi.txt"
    f.write_text("Hi.")
    assert main(["check", str(f), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Too short for a fair read" in out
    assert "[ N/A  ]" in out
    assert "1 word, 1 sentence\n" in out
    assert "LOW" not in out  # nothing reassuring on a one-word text


def test_serve_reports_busy_port(capsys: pytest.CaptureFixture[str]) -> None:
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        port = sock.getsockname()[1]
        assert main(["serve", "--port", str(port)]) == 1
    assert "already in use" in capsys.readouterr().err


def test_missing_phrase_file_names_the_phrase_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(fixture_path("field-notes")), "--phrases", "nope.txt"]) == 1
    err = capsys.readouterr().err
    assert "phrase list nope.txt: file not found" in err
    assert "Errno" not in err


def test_folder_as_input_is_plain(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "folder, not a file" in err
    assert "Errno" not in err


def test_plain_highlight_keeps_phrases_inside_long_passages(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(fixture_path("stock-explainer")), "--highlight", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "<<[[In today's]]{T}" in out
    assert "[[Moreover]]{T}" in out
    assert ">>{R}" in out
    assert ">>{P}" in out


def test_span_lines_fit_the_width(capsys: pytest.CaptureFixture[str], monkeypatch) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    assert main(["check", str(fixture_path("stock-explainer")), "--no-color"]) == 0
    for line in capsys.readouterr().out.splitlines():
        assert len(line) <= 80, line


def test_color_highlight_wraps_to_width() -> None:
    import io
    import re

    from prose_signals import analyze
    from prose_signals.cli import render_report

    buf = io.StringIO()
    render_report(
        analyze(hand_written("stock-explainer")), color=True, highlight=True, out=buf, width=72
    )
    plain = re.sub(r"\033\[[0-9;]*m", "", buf.getvalue())
    assert max(len(line) for line in plain.splitlines()) <= 72
    # Every styled run is closed on its own line, so a wrap never leaks color.
    for line in buf.getvalue().splitlines():
        assert line.count("\033[0m") == len(re.findall(r"\033\[[0-9;]*[1-9][0-9;]*m", line))


def test_short_text_fired_signal_is_an_early_read(tmp_path, capsys) -> None:
    f = tmp_path / "short.txt"
    f.write_text("Short text. It was done.")
    assert main(["check", str(f), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "[EARLY ] Passive voice" in out
    assert "HIGH" not in out
    assert "It was done." in out and "It was done...." not in out  # no ellipsis when nothing is cut


def test_plain_tags_sit_tight_against_the_words() -> None:
    from prose_signals import analyze
    from prose_signals.cli import highlight_text

    tagged = highlight_text(analyze(hand_written("stock-explainer")), color=False)
    assert " >>{" not in tagged and "<< " not in tagged


def test_help_has_examples(capsys) -> None:
    with pytest.raises(SystemExit):
        main(["--help"])
    assert "examples:" in capsys.readouterr().out


def test_fail_on_sets_exit_status(capsys) -> None:
    assert main(["check", str(fixture_path("stock-explainer")), "--fail-on", "high"]) == 3
    assert main(["check", str(fixture_path("field-notes")), "--fail-on", "medium"]) == 0
    assert "No signal stands out" in capsys.readouterr().out


def test_fail_on_ignores_too_short_text(tmp_path) -> None:
    f = tmp_path / "short.txt"
    f.write_text("Furthermore, moreover, additionally. In conclusion, delve.")
    assert main(["check", str(f), "--fail-on", "medium"]) == 0


def test_version(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.startswith("prose-signals ")


def test_missing_perplexity_still_prints_the_report(capsys, monkeypatch) -> None:
    from prose_signals import analyzer
    from prose_signals.signals.perplexity import PerplexityUnavailableError

    def boom() -> None:
        raise PerplexityUnavailableError("Perplexity needs the optional extra.")

    monkeypatch.setattr(analyzer, "_shared_scorer", boom)
    assert main(["check", str(fixture_path("field-notes")), "--perplexity", "--no-color"]) == 1
    captured = capsys.readouterr()
    assert "Sentence rhythm" in captured.out
    assert "Perplexity skipped. Perplexity needs the optional extra." in captured.err


def test_counts_explain_left_out_headings(tmp_path, capsys) -> None:
    f = tmp_path / "d.txt"
    f.write_text("## Plan\n\nWe met. We talked.\n\n- First item here.\n- Second item here.\n")
    main(["check", str(f), "--no-color"])
    assert "4 sentences (2 in running prose;" in capsys.readouterr().out


def test_blocks_sorted_by_level_and_verdict_names_them(capsys) -> None:
    assert main(["check", str(fixture_path("agency-memo")), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "1 of 4 signals stands out: Passive voice" in out
    # The only signal that fired prints first, as on the web page.
    assert out.index("[ HIGH ] Passive voice") < out.index("Sentence rhythm")


def test_plain_legend_keeps_tag_pairs_together(capsys, monkeypatch) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    main(["check", str(fixture_path("stock-explainer")), "--no-color", "--highlight"])
    out = capsys.readouterr().out
    assert "<< >>" in out and "[[ ]]" in out
    assert " " not in out
