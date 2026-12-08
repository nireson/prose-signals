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
    assert "Stock transitions" in out
    assert "[[Furthermore]]" in out


def test_missing_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", "does-not-exist.txt"]) == 1
    assert "Could not read" in capsys.readouterr().err


def test_samples_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["samples"]) == 0
    assert "field-notes" in capsys.readouterr().out
