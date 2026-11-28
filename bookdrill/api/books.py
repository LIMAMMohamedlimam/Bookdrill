"""Books and table-of-contents routes."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlmodel import Session, col, func, select

from bookdrill.api.schemas import (
    BookOut,
    BookSummary,
    SectionDetail,
    SectionOut,
    SectionPatch,
    UploadOut,
)
from bookdrill.api.state import AppState, get_session, get_state
from bookdrill.core.books import (
    TocEditError,
    delete_book,
    ingest_file,
    merge_with_next,
    ordered_sections,
    split_section,
)
from bookdrill.core.parse import ParseError
from bookdrill.db.models import Book, Chunk, Item, Job, Section

router = APIRouter()


def _section_stats(session: Session, book_id: int) -> dict[int, tuple[int, int, int, int]]:
    """section id → (token_count, chunk_count, item_count, lesson_count)."""
    stats: dict[int, list[int]] = {}
    rows = session.exec(
        select(Chunk.section_id, func.sum(Chunk.token_count), func.count())
        .join(Section, col(Section.id) == Chunk.section_id)
        .where(Section.book_id == book_id)
        .group_by(col(Chunk.section_id))
    )
    for sid, tokens, n in rows:
        stats.setdefault(sid, [0, 0, 0, 0])[:2] = [int(tokens or 0), int(n)]
    rows2 = session.exec(
        select(Item.section_id, Item.type, func.count())
        .join(Section, col(Section.id) == Item.section_id)
        .where(Section.book_id == book_id, Item.status == "active")
        .group_by(col(Item.section_id), col(Item.type))
    )
    for sid, typ, n in rows2:
        entry = stats.setdefault(sid, [0, 0, 0, 0])
        entry[2] += int(n)
        if typ == "lesson":
            entry[3] += int(n)
    return {k: (v[0], v[1], v[2], v[3]) for k, v in stats.items()}


def section_out(s: Section, stats: tuple[int, int, int, int], min_tokens: int) -> SectionOut:
    assert s.id is not None
    tokens, chunks, items, lessons = stats
    return SectionOut(
        id=s.id,
        parent_id=s.parent_id,
        position=s.position,
        level=s.level,
        title=s.title,
        enabled=s.enabled,
        ref=s.ref,
        token_count=tokens,
        chunk_count=chunks,
        item_count=items,
        lesson_count=lessons,
        too_short=tokens < min_tokens,
    )


def book_out(session: Session, book: Book, state: AppState) -> BookOut:
    assert book.id is not None
    stats = _section_stats(session, book.id)
    min_tokens = state.config.chunking.min_section_tokens
    sections = [
        section_out(s, stats.get(s.id or 0, (0, 0, 0, 0)), min_tokens)
        for s in ordered_sections(session, book.id)
    ]
    active = session.exec(
        select(Job.id).where(Job.book_id == book.id, col(Job.status).in_(["pending", "running"]))
    ).first()
    return BookOut(
        id=book.id,
        title=book.title,
        author=book.author,
        format=book.format,
        created_at=book.created_at,
        section_count=len(sections),
        enabled_count=sum(s.enabled for s in sections),
        generated_count=sum(s.lesson_count > 0 for s in sections),
        sections=sections,
        active_job_id=active,
    )


def get_book_or_404(session: Session, book_id: int) -> Book:
    book = session.get(Book, book_id)
    if book is None:
        raise HTTPException(404, "Book not found.")
    return book


@router.post("/books", response_model=UploadOut)
def upload_book(
    file: UploadFile,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> UploadOut:
    filename = file.filename or "upload"
    with tempfile.NamedTemporaryFile(delete=False, dir=state.data_dir, suffix=".upload") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)
    try:
        book, created = ingest_file(session, state.books_dir, tmp_path, filename, state.config)
    except ParseError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)
    return UploadOut(book=book_out(session, book, state), created=created)


@router.get("/books", response_model=list[BookSummary])
def list_books(
    session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> list[BookSummary]:
    books = session.exec(select(Book).order_by(col(Book.created_at).desc()))
    return [BookSummary(**book_out(session, b, state).model_dump()) for b in books]


@router.get("/books/{book_id}", response_model=BookOut)
def get_book(
    book_id: int, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> BookOut:
    return book_out(session, get_book_or_404(session, book_id), state)


@router.delete("/books/{book_id}", status_code=204)
def remove_book(book_id: int, session: Session = Depends(get_session)) -> None:
    delete_book(session, get_book_or_404(session, book_id))


def _section_or_404(session: Session, section_id: int) -> Section:
    section = session.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found.")
    return section


def _detail(session: Session, section: Section, state: AppState) -> SectionDetail:
    stats = _section_stats(session, section.book_id).get(section.id or 0, (0, 0, 0, 0))
    out = section_out(section, stats, state.config.chunking.min_section_tokens)
    return SectionDetail(**out.model_dump(), text=section.text)


@router.get("/sections/{section_id}", response_model=SectionDetail)
def get_section(
    section_id: int, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> SectionDetail:
    return _detail(session, _section_or_404(session, section_id), state)


@router.patch("/sections/{section_id}", response_model=BookOut)
def patch_section(
    section_id: int,
    patch: SectionPatch,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> BookOut:
    section = _section_or_404(session, section_id)
    if patch.title is not None:
        section.title = patch.title.strip()
    if patch.enabled is not None:
        section.enabled = patch.enabled
    session.add(section)
    session.commit()
    try:
        if patch.action == "merge_next":
            merge_with_next(session, section, state.config)
        elif patch.action == "split":
            if patch.split_at is None:
                raise TocEditError("A split needs split_at (a character offset).")
            split_section(session, section, patch.split_at, patch.split_title, state.config)
    except TocEditError as exc:
        session.rollback()
        raise HTTPException(409, str(exc)) from exc
    return book_out(session, get_book_or_404(session, section.book_id), state)
