"""Small, dependency-free sentence and word tokenizers.

They are deliberately simple. Every signal in this package works on sentence
boundaries and word counts, and a regex splitter with an abbreviation guard is
accurate enough for that while keeping the core install free of NLP libraries.
Each sentence keeps its character offsets so flagged passages map straight back
onto the original text.
"""

from __future__ import annotations

import re
from typing import NamedTuple

# Candidate boundary: terminal punctuation, optional closing quote/bracket, whitespace.
_BOUNDARY = re.compile(r"[.!?]+[\"'”’)\]]*(?=\s)")
_NEXT_START = re.compile(r"\s+([\"'“‘(\[]?[A-Z0-9])")
_WORD = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)*")

ABBREVIATIONS = frozenset(
    {
        "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "mt", "vs", "etc", "inc",
        "ltd", "co", "corp", "gov", "sen", "rep", "gen", "col", "lt", "sgt", "capt",
        "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov",
        "dec", "no", "fig", "approx", "dept", "est", "e.g", "i.e", "u.s", "u.k",
    }
)  # fmt: skip


class Sentence(NamedTuple):
    start: int
    end: int
    text: str


def _is_abbreviation(text: str, dot_pos: int) -> bool:
    """True when the period at ``dot_pos`` ends a known abbreviation or an initial."""
    i = dot_pos
    while i > 0 and (text[i - 1].isalpha() or text[i - 1] == "."):
        i -= 1
    token = text[i:dot_pos].lower()
    if not token:
        return False
    if len(token) == 1 and token.isalpha():  # single initial such as "J."
        return True
    return token in ABBREVIATIONS


def sentences(text: str) -> list[Sentence]:
    """Split ``text`` into sentences with exact character offsets.

    Paragraph breaks (blank lines) always end a sentence, so headings and list
    items without terminal punctuation do not run into the next line.
    """
    out: list[Sentence] = []
    for para in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", text):
        _split_block(text, para.start(), para.end(), out)
    return out


def _split_block(text: str, start: int, end: int, out: list[Sentence]) -> None:
    cursor = start
    block = text[start:end]
    for m in _BOUNDARY.finditer(block):
        stop = start + m.end()
        if m.group() == "." and _is_abbreviation(text, start + m.start()):
            continue
        nxt = _NEXT_START.match(text, stop, end)
        if nxt is None:
            continue
        _emit(text, cursor, stop, out)
        cursor = stop
    _emit(text, cursor, end, out)


def _emit(text: str, a: int, b: int, out: list[Sentence]) -> None:
    while a < b and text[a].isspace():
        a += 1
    while b > a and text[b - 1].isspace():
        b -= 1
    if a < b:
        out.append(Sentence(a, b, text[a:b]))


def words(text: str) -> list[str]:
    return _WORD.findall(text)


def word_count(text: str) -> int:
    return len(words(text))
