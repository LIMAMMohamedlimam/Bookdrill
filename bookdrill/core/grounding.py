"""Find a source quote in the text it came from, tolerant of quotes, dashes and spacing."""

from __future__ import annotations

import re

_EQUIV = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "."})
_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> tuple[list[str], list[tuple[int, int]]]:
    normalized = text.translate(_EQUIV).lower()
    words, spans = [], []
    for m in _WORD.finditer(normalized):
        words.append(m.group())
        spans.append((m.start(), m.end()))
    return words, spans


def locate_quote(text: str, quote: str) -> tuple[int, int] | None:
    """Return (start, end) offsets of `quote` in `text`, matching word by word."""
    q_words, _ = _tokens(quote)
    if not q_words:
        return None
    t_words, t_spans = _tokens(text)
    n = len(q_words)
    first = q_words[0]
    for i, w in enumerate(t_words):
        if w == first and t_words[i : i + n] == q_words:
            return t_spans[i][0], t_spans[i + n - 1][1]
    return None
