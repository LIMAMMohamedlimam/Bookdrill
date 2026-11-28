"""Book parsing: EPUB and text-layer PDF → a flat, ordered list of sections."""

from __future__ import annotations

from pathlib import Path

from bookdrill.core.parse.model import ParsedBook, ParsedSection, ParseError

__all__ = ["ParseError", "ParsedBook", "ParsedSection", "parse_book"]


def parse_book(path: Path, filename: str | None = None) -> ParsedBook:
    name = (filename or path.name).lower()
    if name.endswith(".epub"):
        from bookdrill.core.parse.epub import parse_epub

        return parse_epub(path)
    if name.endswith(".pdf"):
        from bookdrill.core.parse.pdf import parse_pdf

        return parse_pdf(path)
    raise ParseError("Unsupported file type. Upload a PDF or an EPUB.")
