"""Shared test helpers.

tests/fixtures/hand-written/ holds four short texts written by hand for this repo's
early unit tests. They are test fixtures only: they are not bundled with the
package, not offered as samples and not used as evidence anywhere. The bundled
samples are real texts (see SOURCES.md).
"""

from __future__ import annotations

from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "hand-written"


def fixture_path(name: str) -> Path:
    return FIXTURES / f"{name}.txt"


def hand_written(name: str) -> str:
    return fixture_path(name).read_text(encoding="utf-8")
