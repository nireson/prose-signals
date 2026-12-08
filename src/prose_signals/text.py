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
    if _INITIALS.fullmatch(token):  # "J.P." or "F.D.R." before a name
        return _next_is_capitalized_word(text, dot_pos + 1)
    return token in ABBREVIATIONS


_INITIALS = re.compile(r"(?:[a-z]\.)+[a-z]")


def _next_is_capitalized_word(text: str, pos: int) -> bool:
    """True when the next token after ``pos`` is a capitalized word that does not end a sentence.

    "Analysts at J.P. Morgan were..." keeps going; "...moved to the U.S. The next..."
    is ambiguous, so a capitalized word that is a common sentence opener ends it.
    """
    m = re.match(r"\s+([A-Z][a-z]+)", text[pos:])
    if m is None:
        return False
    return m.group(1).lower() not in _COMMON_OPENERS


_COMMON_OPENERS = frozenset(
    "the a an this that these those it he she they we i you there but and so then "
    "however in on at after before when if".split()
)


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
