"""Text-layer PDF parsing with PyMuPDF.

Uses the embedded outline when there is one; otherwise headings are detected from
font size and bold lines. Running headers, footers and page numbers are dropped,
lines are re-flowed into paragraphs and end-of-line hyphens are joined.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from bookdrill.core.parse.model import ParsedBook, ParsedSection, ParseError, finalize

_DIGITS = re.compile(r"^[\divxlcdmIVXLCDM\s.\-–]+$")
_NORM = re.compile(r"[^a-z0-9]+")

HEADING_SIZE_RATIO = 1.15  # a line this much larger than body text is a heading
BOLD_HEADING_MAX_CHARS = 80  # a whole-bold line up to this long can be a heading
REPEAT_FRACTION = 0.3  # a short line on this share of pages is a running header/footer
MAX_HEADING_CHARS = 120


def _norm(s: str) -> str:
    return _NORM.sub("", s.lower())


@dataclass
class _Line:
    page: int  # 1-based
    text: str
    size: float
    bold: bool
    block_end: bool  # last line of its block


def _read_lines(doc: pymupdf.Document) -> list[_Line]:
    lines: list[_Line] = []
    for index in range(doc.page_count):
        pno, page = index + 1, doc[index]
        data = page.get_text("dict", sort=True)
        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            block_lines = block.get("lines", [])
            for i, line in enumerate(block_lines):
                spans = [s for s in line.get("spans", []) if s.get("text", "").strip()]
                if not spans:
                    continue
                text = " ".join(" ".join(s["text"] for s in spans).split())
                chars = sum(len(s["text"]) for s in spans)
                size = sum(s["size"] * len(s["text"]) for s in spans) / max(chars, 1)
                bold = all((s.get("flags", 0) & 16) or "bold" in s.get("font", "").lower()
                           for s in spans)  # fmt: skip
                lines.append(_Line(pno, text, round(size, 1), bold, i == len(block_lines) - 1))
    return lines


def _drop_furniture(lines: list[_Line], pages: int) -> list[_Line]:
    counts = Counter(_norm(ln.text) for ln in lines if len(ln.text) < 80)
    threshold = max(3, int(pages * REPEAT_FRACTION))
    repeated = {k for k, n in counts.items() if n >= threshold and k}
    return [ln for ln in lines if not _DIGITS.match(ln.text) and _norm(ln.text) not in repeated]


def _body_size(lines: list[_Line]) -> float:
    weights: Counter[float] = Counter()
    for ln in lines:
        weights[ln.size] += len(ln.text)
    return weights.most_common(1)[0][0] if weights else 10.0


def _heading_levels(lines: list[_Line], body: float) -> dict[float, int]:
    sizes = sorted(
        {ln.size for ln in lines if ln.size >= body * HEADING_SIZE_RATIO and _is_heading_text(ln)},
        reverse=True,
    )
    return {size: min(i, 2) for i, size in enumerate(sizes[:3])}


def _is_heading_text(ln: _Line) -> bool:
    return 1 < len(ln.text) <= MAX_HEADING_CHARS and not ln.text.endswith((".", ",", ";"))


def parse_pdf(path: Path) -> ParsedBook:
    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:
        raise ParseError(f"Could not open this PDF ({exc.__class__.__name__}).") from exc
    if doc.needs_pass:
        raise ParseError("This PDF is password-protected. Remove the password and upload again.")

    raw = _read_lines(doc)
    if sum(len(ln.text) for ln in raw) < 200:
        raise ParseError("This PDF has no text layer (scanned?). OCR is not supported in v1.")
    lines = _drop_furniture(raw, len(doc))
    body = _body_size(lines)
    outline = [(lvl, title.strip(), page) for lvl, title, page, *_ in doc.get_toc() if title]
    levels = {} if outline else _heading_levels(lines, body)
    pending_outline = list(outline)

    text_parts: list[str] = []
    length = 0
    sections: list[ParsedSection] = []
    para: list[str] = []
    last_page = 0

    def flush() -> None:
        nonlocal length
        if not para:
            return
        joined = ""
        for piece in para:
            if joined.endswith("-") and piece[:1].islower():
                joined = joined[:-1] + piece  # re-join a hyphenated word
            else:
                joined = f"{joined} {piece}" if joined else piece
        if text_parts:
            text_parts.append("\n\n")
            length += 2
        text_parts.append(joined)
        length += len(joined)
        para.clear()

    for ln in lines:
        heading_level: int | None = None
        title = ln.text
        if outline:
            # Match the next outline entries whose page has been reached by title text.
            for entry in list(pending_outline[:4]):
                lvl, otitle, opage = entry
                if (
                    opage <= ln.page
                    and _norm(otitle)
                    and _norm(ln.text).startswith(_norm(otitle)[:40])
                ):
                    heading_level, title = lvl - 1, otitle
                    pending_outline.remove(entry)
                    break
        elif ln.size in levels and _is_heading_text(ln):
            heading_level = levels[ln.size]
        elif (
            ln.bold
            and ln.block_end
            and len(ln.text) <= BOLD_HEADING_MAX_CHARS
            and _is_heading_text(ln)
            and not para
        ):
            heading_level = min(len(levels), 2)

        if heading_level is not None:
            flush()
            if text_parts:
                text_parts.append("\n\n")
                length += 2
            sections.append(ParsedSection(title, min(heading_level, 2), length, ref=f"p{ln.page}"))
            text_parts.append(ln.text)
            length += len(ln.text)
            last_page = ln.page
            continue

        # A page break inside a paragraph: keep joining unless the last line ended a sentence.
        if ln.page != last_page and para and para[-1].endswith((".", "?", "!", ":")):
            flush()
        last_page = ln.page
        para.append(ln.text)
        if ln.block_end:
            flush()
    flush()
    full_text = "".join(text_parts)

    # Outline entries whose heading text was never found: place them at their page start.
    if pending_outline:
        page_starts: dict[int, int] = {}
        for sec in sections:
            page_starts.setdefault(int((sec.ref or "p0")[1:]), sec.char_start)
        for lvl, otitle, opage in pending_outline:
            sections.append(
                ParsedSection(otitle, min(lvl - 1, 2), page_starts.get(opage, 0), ref=f"p{opage}")
            )

    meta = doc.metadata or {}
    title = (meta.get("title") or "").strip() or (sections[0].title if sections else path.stem)
    if not sections:
        sections.append(ParsedSection(title, 0, 0, ref="p1"))
    parsed = ParsedBook(
        title=title,
        author=(meta.get("author") or "").strip() or None,
        format="pdf",
        text=full_text,
        sections=sections,
    )
    return finalize(parsed)
