"""EPUB parsing with ebooklib + BeautifulSoup, driven by the book's own TOC."""

from __future__ import annotations

import posixpath
import warnings
from pathlib import Path
from typing import Any

import ebooklib
from ebooklib import epub

from bookdrill.core.parse.model import ParsedBook, ParsedSection, ParseError, finalize
from bookdrill.core.parse.text import html_to_text


def _meta(book: epub.EpubBook, name: str) -> str | None:
    values = book.get_metadata("DC", name)
    if values and values[0] and values[0][0]:
        return str(values[0][0]).strip() or None
    return None


def _toc_entries(toc: Any, level: int = 0) -> list[tuple[int, str, str]]:
    """Flatten ebooklib's nested TOC into (level, title, href)."""
    out: list[tuple[int, str, str]] = []
    for entry in toc:
        if isinstance(entry, tuple) and len(entry) == 2:
            head, children = entry
            href = getattr(head, "href", None) or ""
            if not href and children:  # a section without its own page: use its first child
                first = _toc_entries(children, level + 1)
                href = first[0][2] if first else ""
            out.append((level, getattr(head, "title", "") or "", href))
            out += _toc_entries(children, level + 1)
        elif isinstance(entry, epub.Link):
            out.append((level, entry.title or "", entry.href or ""))
        elif isinstance(entry, list):
            out += _toc_entries(entry, level)
    return out


def parse_epub(path: Path) -> ParsedBook:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            book = epub.read_epub(str(path), {"ignore_ncx": False})
    except Exception as exc:  # ebooklib raises many types on bad files
        raise ParseError(f"Could not read this EPUB ({exc.__class__.__name__}).") from exc

    parts: list[str] = []
    length = 0
    doc_offset: dict[str, int] = {}
    anchor_offset: dict[str, int] = {}
    doc_headings: list[tuple[int, str, str, str]] = []  # offset, tag, text, doc

    for idref, _linear in book.spine:
        item = book.get_item_with_id(idref)
        if item is None or item.get_type() != ebooklib.ITEM_DOCUMENT:
            continue
        if isinstance(item, epub.EpubNav):
            continue
        name = item.get_name()
        text, anchors, headings = html_to_text(item.get_content())
        if not text.strip():
            doc_offset[name] = length
            continue
        if parts:
            parts.append("\n\n")
            length += 2
        doc_offset[name] = length
        for anchor, off in anchors.items():
            anchor_offset[f"{name}#{anchor}"] = length + off
        for off, tag, htext, *_ in headings:
            doc_headings.append((length + off, tag, htext, name))
        parts.append(text)
        length += len(text)

    full_text = "".join(parts)
    if not full_text.strip():
        raise ParseError("This EPUB has no readable text.")

    sections: list[ParsedSection] = []
    for level, title, href in _toc_entries(book.toc):
        href = posixpath.normpath(href) if href else ""
        doc, _, anchor = href.partition("#")
        offset = anchor_offset.get(href) if anchor else None
        if offset is None:
            offset = doc_offset.get(doc)
        if offset is None:  # TOC hrefs can be relative to a different folder
            matches = [k for k in doc_offset if k.endswith(doc)]
            offset = doc_offset[matches[0]] if matches and doc else None
        if offset is None:
            continue
        sections.append(
            ParsedSection(title=title, level=min(level, 2), char_start=offset, ref=href)
        )

    if not sections:  # no usable TOC: one chapter per h1/h2 heading
        for off, tag, htext, doc in doc_headings:
            if tag in {"h1", "h2"}:
                level = 0 if tag == "h1" else 1
                sections.append(ParsedSection(htext, level, off, ref=doc))

    if not sections:
        sections.append(ParsedSection(_meta(book, "title") or path.stem, 0, 0))

    parsed = ParsedBook(
        title=_meta(book, "title") or path.stem,
        author=_meta(book, "creator"),
        format="epub",
        text=full_text,
        sections=sections,
    )
    return finalize(parsed)
