import json

import pytest

from prose_signals.cli import main


def test_check_sample_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", "--sample", "stock-explainer", "--json"]) == 0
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
    assert "field-notes" in capsys.readouterr().out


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
    assert main(["check", "--sample", "field-notes", "--phrases", "nope.txt"]) == 1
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
    assert main(["check", "--sample", "stock-explainer", "--highlight", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "<<[[In today's]]{T}" in out
    assert "[[Moreover]]{T}" in out
    assert ">>{R}" in out
    assert ">>{P}" in out


def test_span_lines_fit_the_width(capsys: pytest.CaptureFixture[str], monkeypatch) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    assert main(["check", "--sample", "stock-explainer", "--no-color"]) == 0
    for line in capsys.readouterr().out.splitlines():
        assert len(line) <= 80, line
