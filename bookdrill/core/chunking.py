"""Split a section's text into generation chunks.

Target 1,500–4,000 tokens per chunk (config). Longer sections split before
sub-heading-like paragraphs when possible, then on paragraphs, then sentences,
with a fractional overlap. Every chunk keeps offsets into the section text.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass

from bookdrill.config import ChunkingConfig

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class ChunkSpan:
    text: str
    char_start: int
    char_end: int
    token_count: int
    chunk_hash: str


def estimate_tokens(text: str, chars_per_token: float) -> int:
    return max(1, math.ceil(len(text) / chars_per_token)) if text else 0


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _paragraph_spans(text: str) -> list[tuple[int, int]]:
    spans = []
    for m in re.finditer(r"[^\n](?:.|\n(?!\n))*", text):
        if m.group().strip():
            spans.append((m.start(), m.end()))
    return spans


def _looks_like_heading(text: str) -> bool:
    t = text.strip()
    return 0 < len(t) <= 80 and "\n" not in t and not t.endswith((".", ",", ";", ":", "?", "!"))


def _split_long(text: str, start: int, end: int, max_chars: int) -> list[tuple[int, int]]:
    """Split one oversized paragraph on sentence ends, then hard on whitespace."""
    pieces: list[tuple[int, int]] = []
    cur = start
    boundaries = [start + m.end() for m in _SENTENCE_END.finditer(text[start:end])] + [end]
    last_ok = start
    for b in boundaries:
        if b - cur <= max_chars:
            last_ok = b
            continue
        if last_ok > cur:
            pieces.append((cur, last_ok))
            cur = last_ok
        while b - cur > max_chars:  # a single huge "sentence"
            cut = text.rfind(" ", cur, cur + max_chars)
            cut = cut if cut > cur else cur + max_chars
            pieces.append((cur, cut))
            cur = cut
        last_ok = b
    if cur < end:
        pieces.append((cur, end))
    return pieces


def _snap_forward(text: str, pos: int, limit: int) -> int:
    """Move an overlap start forward to the next sentence or word start (never past limit)."""
    m = _SENTENCE_END.search(text, pos, limit)
    if m:
        return m.end()
    space = text.find(" ", pos, limit)
    return space + 1 if space != -1 else pos


def chunk_text(text: str, cfg: ChunkingConfig, chars_per_token: float) -> list[ChunkSpan]:
    text = text.rstrip()
    if not text.strip():
        return []
    total = estimate_tokens(text, chars_per_token)
    if total <= cfg.max_tokens:
        return [ChunkSpan(text, 0, len(text), total, text_hash(text))]

    # Aim for equal-sized chunks; leave room for the overlap so none exceeds max_tokens.
    max_chars = int(cfg.max_tokens * chars_per_token / (1 + cfg.overlap))
    n = math.ceil(len(text) / max_chars)
    target_chars = min(int(len(text) / n), max_chars)
    min_chars = int(cfg.min_tokens * chars_per_token)

    units: list[tuple[int, int, bool]] = []  # start, end, is_heading
    for s, e in _paragraph_spans(text):
        heading = _looks_like_heading(text[s:e])
        if e - s > max_chars:
            units += [(a, b, False) for a, b in _split_long(text, s, e, max_chars)]
        else:
            units.append((s, e, heading))

    groups: list[tuple[int, int]] = []
    g_start, g_end = units[0][0], units[0][1]
    for s, e, heading in units[1:]:
        size = g_end - g_start
        prefer_break = heading and size >= min_chars
        if prefer_break or e - g_start > min(target_chars * 1.15, max_chars):
            groups.append((g_start, g_end))
            g_start = s
        g_end = e
    groups.append((g_start, g_end))

    # A tiny trailing group joins the previous one if it fits.
    if len(groups) > 1 and groups[-1][1] - groups[-1][0] < min_chars // 2:
        last = groups.pop()
        prev = groups.pop()
        if last[1] - prev[0] <= max_chars:
            groups.append((prev[0], last[1]))
        else:
            groups += [prev, last]

    chunks: list[ChunkSpan] = []
    for i, (s, e) in enumerate(groups):
        start = s
        if i > 0 and cfg.overlap > 0:
            want = int((e - s) * cfg.overlap)
            start = _snap_forward(text, max(groups[i - 1][0], s - want), s)
        body = text[start:e]
        chunks.append(
            ChunkSpan(body, start, e, estimate_tokens(body, chars_per_token), text_hash(body))
        )
    return chunks
