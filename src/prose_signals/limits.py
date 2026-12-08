"""Input limits shared by the CLI and the HTTP API."""

from __future__ import annotations

import os

# The longest text either front end will check. Set PROSE_SIGNALS_MAX_CHARS to change it.
MAX_CHARS = int(os.environ.get("PROSE_SIGNALS_MAX_CHARS", "50000"))


def round_words(n: int) -> int:
    """8,333 reads as false precision; say "about 8,000"."""
    return max(1000, round(n, -3)) if n >= 1000 else n


def approx_words(chars: int) -> int:
    return round_words(chars // 6)


def too_long_message(length: int, subject: str = "This text") -> str:
    return (
        f"{subject} is {length:,} characters, over the {MAX_CHARS:,}-character limit "
        f"(about {approx_words(MAX_CHARS):,} words). Check a shorter excerpt, or raise the "
        "limit with PROSE_SIGNALS_MAX_CHARS."
    )
