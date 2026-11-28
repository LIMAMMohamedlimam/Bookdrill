"""Books and their table of contents: ingest, edit, re-chunk, delete."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from sqlmodel import Session, col, delete, func, select

from bookdrill.config import AppConfig
from bookdrill.core.chunking import chunk_text
from bookdrill.core.parse import ParsedBook, ParseError, parse_book
from bookdrill.db.models import Book, Card, Chunk, Item, Job, LLMCall, Review, Section


class TocEditError(Exception):
    """A TOC edit that can't be applied; the message says why."""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def store_parsed(
    session: Session, parsed: ParsedBook, file_path: Path, file_hash: str, config: AppConfig
) -> Book:
    book = Book(
        title=parsed.title,
        author=parsed.author,
        format=parsed.format,
        file_path=str(file_path),
        file_hash=file_hash,
    )
    session.add(book)
    session.flush()
    assert book.id is not None
    parents: list[Section] = []  # stack indexed by level
    for position, ps in enumerate(parsed.sections):
        while parents and parents[-1].level >= ps.level:
            parents.pop()
        section = Section(
            book_id=book.id,
            parent_id=parents[-1].id if parents else None,
            position=position,
            level=ps.level,
            title=ps.title,
            text=parsed.section_text(ps).strip(),
            char_start=ps.char_start,
            char_end=ps.char_end,
            ref=ps.ref,
            enabled=ps.enabled,
        )
        session.add(section)
        session.flush()
        parents.append(section)
        rechunk(session, section, config)
    session.commit()
    session.refresh(book)
    return book


def ingest_file(
    session: Session, books_dir: Path, upload: Path, filename: str, config: AppConfig
) -> tuple[Book, bool]:
    """Parse and store an uploaded file. Returns (book, created). Same file twice → same book."""
    file_hash = file_sha256(upload)
    existing = session.exec(select(Book).where(Book.file_hash == file_hash)).first()
    if existing:
        return existing, False
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".epub"}:
        raise ParseError("Unsupported file type. Upload a PDF or an EPUB.")
    parsed = parse_book(upload, filename)
    books_dir.mkdir(parents=True, exist_ok=True)
    dest = books_dir / f"{file_hash[:16]}{suffix}"
    shutil.copyfile(upload, dest)
    return store_parsed(session, parsed, dest, file_hash, config), True


def rechunk(session: Session, section: Section, config: AppConfig) -> list[Chunk]:
    assert section.id is not None
    session.exec(delete(Chunk).where(col(Chunk.section_id) == section.id))
    chunks = []
    for i, span in enumerate(chunk_text(section.text, config.chunking, config.llm.chars_per_token)):
        chunk = Chunk(
            section_id=section.id,
            position=i,
            text=span.text,
            char_start=span.char_start,
            char_end=span.char_end,
            token_count=span.token_count,
            chunk_hash=span.chunk_hash,
        )
        session.add(chunk)
        chunks.append(chunk)
    session.flush()
    return chunks


def ordered_sections(session: Session, book_id: int) -> list[Section]:
    return list(
        session.exec(
            select(Section).where(Section.book_id == book_id).order_by(col(Section.position))
        )
    )


def _has_items(session: Session, section_id: int) -> bool:
    n = session.exec(select(func.count()).select_from(Item).where(Item.section_id == section_id))
    return bool(n.one())


def _renumber(session: Session, book_id: int) -> None:
    for i, s in enumerate(ordered_sections(session, book_id)):
        s.position = i
        session.add(s)


def merge_with_next(session: Session, section: Section, config: AppConfig) -> Section:
    assert section.id is not None
    sections = ordered_sections(session, section.book_id)
    idx = next(i for i, s in enumerate(sections) if s.id == section.id)
    if idx + 1 >= len(sections):
        raise TocEditError("This is the last section; there is nothing after it to merge.")
    nxt = sections[idx + 1]
    assert nxt.id is not None
    if _has_items(session, section.id) or _has_items(session, nxt.id):
        raise TocEditError("One of these sections already has generated items. Flag them first.")
    section.text = f"{section.text}\n\n{nxt.text}".strip()
    section.char_end = nxt.char_end
    for child in session.exec(select(Section).where(Section.parent_id == nxt.id)):
        child.parent_id = section.id
        session.add(child)
    session.exec(delete(Chunk).where(col(Chunk.section_id) == nxt.id))
    session.delete(nxt)
    session.flush()
    rechunk(session, section, config)
    _renumber(session, section.book_id)
    session.commit()
    session.refresh(section)
    return section


def split_section(
    session: Session, section: Section, at: int, title: str | None, config: AppConfig
) -> Section:
    """Split at a character offset in the section text. Returns the new second section."""
    assert section.id is not None
    if not 0 < at < len(section.text):
        raise TocEditError("Pick a split point inside the section text.")
    if _has_items(session, section.id):
        raise TocEditError("This section already has generated items. Flag them first.")
    first, second = section.text[:at].strip(), section.text[at:].strip()
    if not first or not second:
        raise TocEditError("Both parts of a split need some text.")
    default_title = second.split("\n", 1)[0][:80]
    for s in ordered_sections(session, section.book_id):
        if s.position > section.position:
            s.position += 1
            session.add(s)
    new = Section(
        book_id=section.book_id,
        parent_id=section.parent_id,
        position=section.position + 1,
        level=section.level,
        title=(title or default_title).strip() or f"{section.title} (part 2)",
        text=second,
        char_start=section.char_start + at,
        char_end=section.char_end,
        ref=section.ref,
        enabled=section.enabled,
    )
    section.text = first
    section.char_end = section.char_start + at
    session.add_all([section, new])
    session.flush()
    rechunk(session, section, config)
    rechunk(session, new, config)
    session.commit()
    session.refresh(new)
    return new


def delete_book(session: Session, book: Book) -> None:
    assert book.id is not None
    section_ids = list(session.exec(select(Section.id).where(Section.book_id == book.id)))
    item_ids = list(session.exec(select(Item.id).where(col(Item.section_id).in_(section_ids))))
    card_ids = list(session.exec(select(Card.id).where(col(Card.item_id).in_(item_ids))))
    job_ids = list(session.exec(select(Job.id).where(Job.book_id == book.id)))
    session.exec(delete(Review).where(col(Review.card_id).in_(card_ids)))
    session.exec(delete(Card).where(col(Card.id).in_(card_ids)))
    session.exec(delete(Item).where(col(Item.parent_id).is_not(None), col(Item.id).in_(item_ids)))
    session.exec(delete(Item).where(col(Item.id).in_(item_ids)))
    session.exec(delete(Chunk).where(col(Chunk.section_id).in_(section_ids)))
    for section in session.exec(select(Section).where(Section.book_id == book.id)):
        section.parent_id = None
        session.add(section)
    session.flush()
    session.exec(delete(Section).where(col(Section.book_id) == book.id))
    for call in session.exec(select(LLMCall).where(col(LLMCall.job_id).in_(job_ids))):
        call.job_id = None
        session.add(call)
    session.exec(delete(Job).where(col(Job.id).in_(job_ids)))
    path = Path(book.file_path)
    session.delete(book)
    session.commit()
    path.unlink(missing_ok=True)
