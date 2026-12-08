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
# What may start the next sentence: any capital letter (accented ones included), a
# digit, a currency sign, Spanish opening marks, or a lowercase brand name with a
# capital inside it ("iPhone", "eBay"), optionally behind an opening quote or bracket.
_NEXT_START = re.compile(r"\s+[\"'“‘(\[¿¡]?([^\W_]+|[$£€¥])")


def _starts_sentence(token: str) -> bool:
    """True for "The", "Ángela", "5", "$", "iPhone"; false for "and" or "é"."""
    first = token[0]
    return first.isupper() or first.isdigit() or first in "$£€¥" or not token.islower()


_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")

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
    # "prose" for running text, "heading" for a title line, "item" for a list item.
    # Rhythm and opener statistics use prose only: a two-word heading is not a short
    # sentence, and a bullet is not part of a paragraph's rhythm.
    kind: str = "prose"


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
    m = re.match(r"\s+([^\W\d_]+)", text[pos:])
    if m is None or not m.group(1)[0].isupper():
        return False
    return m.group(1).lower() not in _COMMON_OPENERS


_COMMON_OPENERS = frozenset(
    "the a an this that these those it he she they we i you there but and so then "
    "however in on at after before when if".split()
)


_HEADING_MARK = re.compile(r"#{1,6}\s+")
_LIST_MARK = re.compile(r"(?:[-*\u2022]|\d{1,3}[.)])\s+")
_CLOSING = tuple(".!?:;\"'\u201d\u2019)")
HEADING_MAX_WORDS = 8
# A line wrapped whole in **bold** or __bold__ is a headline even when it runs longer:
# "**Oakhaven Approves Funding for Historic 'Sunset Point' Library Branch**".
BOLD_HEADING_MAX_WORDS = 17  # fewer than this, like HEADING_MAX_WORDS
_BOLD_LINE = re.compile(r"(\*\*|__)(?!\s)[^\n]+?(?<!\s)\1")


def sentences(text: str) -> list[Sentence]:
    """Split ``text`` into sentences with exact character offsets.

    Paragraph breaks (blank lines) always end a sentence. Markdown headings
    ("## Security"), list items ("- ...", "1. ...") and short title lines that
    stand alone without closing punctuation (as pasted from a chat window) get
    their own entries, tagged with ``kind`` so the rhythm and opener checks can
    leave them out. Their offsets skip the marker, so highlights still line up.
    """
    out: list[Sentence] = []
    for para in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", text):
        for start, end, kind in _runs(text, para.start(), para.end()):
            if kind == "heading":
                _emit(text, start, end, out, "heading")
            else:
                _split_block(text, start, end, out, kind)
    return out


def _runs(text: str, start: int, end: int) -> list[tuple[int, int, str]]:
    """Cut a paragraph into prose, heading and list-item runs (offsets past any marker)."""
    runs: list[tuple[int, int, str]] = []
    for line in re.finditer(r"[^\n]+", text[start:end]):
        a, b = start + line.start(), start + line.end()
        body = line.group()
        stripped = body.lstrip()
        lead = len(body) - len(stripped)
        if m := _HEADING_MARK.match(stripped):
            runs.append((a + lead + m.end(), b, "heading"))
        elif m := _LIST_MARK.match(stripped):
            runs.append((a + lead + m.end(), b, "item"))
        elif runs and runs[-1][2] == "item" and lead:
            runs[-1] = (runs[-1][0], b, "item")  # indented continuation of a list item
        elif runs and runs[-1][2] == "prose":
            runs[-1] = (runs[-1][0], b, "prose")
        else:
            runs.append((a, b, "prose"))
    if len(runs) == 1 and runs[0][2] == "prose":
        a, b, _ = runs[0]
        if _looks_like_title(text[a:b]):
            runs[0] = (a, b, "heading")
    return runs


def _looks_like_title(block: str) -> bool:
    """A short line with no closing punctuation, alone in its paragraph: "Access anywhere"."""
    raw = block.strip()
    limit = BOLD_HEADING_MAX_WORDS if _BOLD_LINE.fullmatch(raw) else HEADING_MAX_WORDS
    line = raw.strip("*_").strip()
    return "\n" not in line and 0 < len(words(line)) < limit and not line.endswith(_CLOSING)


def _split_block(text: str, start: int, end: int, out: list[Sentence], kind: str = "prose") -> None:
    cursor = start
    block = text[start:end]
    for m in _BOUNDARY.finditer(block):
        stop = start + m.end()
        if m.group() == "." and _is_abbreviation(text, start + m.start()):
            continue
        nxt = _NEXT_START.match(text, stop, end)
        if nxt is None or not _starts_sentence(nxt.group(1)):
            continue
        _emit(text, cursor, stop, out, kind)
        cursor = stop
    _emit(text, cursor, end, out, kind)


def _emit(text: str, a: int, b: int, out: list[Sentence], kind: str = "prose") -> None:
    while a < b and text[a].isspace():
        a += 1
    while b > a and text[b - 1].isspace():
        b -= 1
    if a < b:
        out.append(Sentence(a, b, text[a:b], kind))


def prose(sents: list[Sentence]) -> list[Sentence]:
    """Only the running-text sentences: no headings or list items."""
    return [s for s in sents if s.kind == "prose"]


def words(text: str) -> list[str]:
    return _WORD.findall(text)


def word_count(text: str) -> int:
    return len(words(text))
