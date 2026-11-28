"""Parser output, independent of the database."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Titles disabled by default: front matter, index and references.
_SKIP_TITLES = re.compile(
    r"^\s*(cover|half[- ]?title|title page|copyright|dedication|epigraph|contents|"
    r"table of contents|preface|foreword|acknowledge?ments?|about (the )?authors?|"
    r"about this book|praise for|also by|index|references|bibliography|further reading|"
    r"glossary|colophon|notes)\b",
    re.IGNORECASE,
)


class ParseError(Exception):
    """The file can't be parsed; the message says what to do."""


@dataclass
class ParsedSection:
    title: str
    level: int  # 0 = chapter
    char_start: int  # span in ParsedBook.text: from this heading to the next heading
    char_end: int = 0
    ref: str | None = None  # "p12" (PDF page) or "ch3.xhtml#s2" (EPUB)
    enabled: bool = True


@dataclass
class ParsedBook:
    title: str
    author: str | None
    format: str
    text: str
    sections: list[ParsedSection] = field(default_factory=list)

    def section_text(self, section: ParsedSection) -> str:
        return self.text[section.char_start : section.char_end]


def finalize(book: ParsedBook) -> ParsedBook:
    """Sort sections, close their spans, drop empty duplicates, apply default skips."""
    sections = sorted(book.sections, key=lambda s: s.char_start)
    # Two TOC entries at the same offset: keep the shallower one's title only once.
    deduped: list[ParsedSection] = []
    for s in sections:
        if deduped and deduped[-1].char_start == s.char_start:
            prev = deduped[-1]
            if prev.title.strip().lower() == s.title.strip().lower():
                continue
        deduped.append(s)
    for i, s in enumerate(deduped):
        s.char_end = deduped[i + 1].char_start if i + 1 < len(deduped) else len(book.text)
        s.title = " ".join(s.title.split()) or "Untitled"
    # A child of a skipped section is skipped too (e.g. sub-entries of "Index").
    skip_level: int | None = None
    for s in deduped:
        if skip_level is not None and s.level > skip_level:
            s.enabled = False
            continue
        skip_level = None
        if _SKIP_TITLES.match(s.title):
            s.enabled = False
            skip_level = s.level
    if deduped and deduped[0].char_start > 0 and book.text[: deduped[0].char_start].strip():
        # Text before the first heading (title pages): keep it as disabled front matter.
        deduped.insert(0, ParsedSection("Front matter", 0, 0, deduped[0].char_start, None, False))
    book.sections = deduped
    return book
