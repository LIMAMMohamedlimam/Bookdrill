"""Flag / regenerate, placement quiz, grading of explain-why answers, stats."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, col, select

from bookdrill.api.books import get_book_or_404
from bookdrill.api.generation import job_out
from bookdrill.api.learning import item_out, now_utc
from bookdrill.api.schemas import (
    FlagIn,
    FlagOut,
    GradeIn,
    GradeOut,
    PlacementChapter,
    PlacementIn,
    PlacementOut,
    PlacementQuiz,
    StatsOut,
)
from bookdrill.api.state import AppState, get_session, get_state
from bookdrill.core.flagging import FlagError, flag_item
from bookdrill.core.placement import apply_placement, placement_questions
from bookdrill.core.prompts import load_prompt
from bookdrill.core.schemas import VERDICT_RATING, GradeOutput
from bookdrill.core.stats import compute_stats
from bookdrill.db.models import Item, Job, Section

router = APIRouter()


@router.post("/items/{item_id}/flag", response_model=FlagOut)
def flag(
    item_id: int,
    body: FlagIn,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> FlagOut:
    item = session.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item not found.")
    try:
        flagged = flag_item(session, item, body.reason)
    except FlagError as exc:
        raise HTTPException(409, str(exc)) from exc
    job = None
    if body.regenerate:
        section = session.get(Section, item.section_id)
        assert section is not None
        job = Job(
            book_id=section.book_id,
            kind="regenerate",
            total=1,
            params={
                "item_id": item_id,
                "reason": body.reason or "",
                "cap_usd": state.config.jobs.spend_cap_usd,
            },
        )
        session.add(job)
        session.commit()
        session.refresh(job)
        state.runner.notify()
    return FlagOut(flagged=[i.id or 0 for i in flagged], job=job_out(job) if job else None)


@router.post("/items/{item_id}/grade", response_model=GradeOut)
async def grade(
    item_id: int,
    body: GradeIn,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> GradeOut:
    item = session.get(Item, item_id)
    if item is None or item.type != "open":
        raise HTTPException(404, "Explain-why question not found.")
    if state.router.missing_keys(["grade"]):
        raise HTTPException(503, "Grading isn't set up (no key for the grade role). Rate yourself.")
    p = item.payload
    messages = load_prompt("grade").render(
        question=str(p.get("prompt", "")),
        model_answer=str(p.get("model_answer", "")),
        key_points="\n".join(f"- {k}" for k in p.get("key_points", [])),
        answer=body.answer,
    )
    res = await state.router.structured(
        "grade", messages, GradeOutput, prompt_name="grade", recorder=state.pipeline_recorder()
    )
    if res.value is None:
        raise HTTPException(503, "Grading failed this time. Rate yourself.")
    g = res.value
    return GradeOut(
        verdict=g.verdict,
        feedback=g.feedback,
        missing=g.missing,
        suggested_rating=VERDICT_RATING[g.verdict],
    )


def _chapter_or_404(session: Session, chapter_id: int) -> Section:
    chapter = session.get(Section, chapter_id)
    if chapter is None:
        raise HTTPException(404, "Chapter not found.")
    return chapter


@router.get("/books/{book_id}/placement", response_model=list[PlacementChapter])
def placement_chapters(
    book_id: int, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> list[PlacementChapter]:
    get_book_or_404(session, book_id)
    out = []
    chapters = session.exec(
        select(Section)
        .where(Section.book_id == book_id, Section.level == 0)
        .order_by(col(Section.position))
    )
    for chapter in chapters:
        questions = placement_questions(session, chapter, state.config)
        if not questions:
            continue
        lessons = {q.parent_id for q in questions}
        out.append(
            PlacementChapter(
                chapter_id=chapter.id or 0,
                title=chapter.title,
                lessons_left=len(lessons),
                questions=len(questions),
            )
        )
    return out


@router.get("/chapters/{chapter_id}/placement", response_model=PlacementQuiz)
def placement_quiz(
    chapter_id: int, session: Session = Depends(get_session), state: AppState = Depends(get_state)
) -> PlacementQuiz:
    chapter = _chapter_or_404(session, chapter_id)
    questions = placement_questions(session, chapter, state.config)
    return PlacementQuiz(
        chapter_id=chapter_id,
        title=chapter.title,
        questions=[item_out(session, q, with_card=False) for q in questions],
    )


@router.post("/chapters/{chapter_id}/placement", response_model=PlacementOut)
def placement_submit(
    chapter_id: int,
    body: PlacementIn,
    session: Session = Depends(get_session),
    state: AppState = Depends(get_state),
) -> PlacementOut:
    chapter = _chapter_or_404(session, chapter_id)
    answers = {a.item_id: a.answer for a in body.answers}
    result = apply_placement(session, chapter, state.config, answers)
    return PlacementOut(
        correct=result.correct, total=result.total, skipped_lessons=result.skipped_lessons
    )


@router.post("/lessons/{lesson_id}/unskip", status_code=204)
def unskip(lesson_id: int, session: Session = Depends(get_session)) -> None:
    lesson = session.get(Item, lesson_id)
    if lesson is None or lesson.type != "lesson":
        raise HTTPException(404, "Lesson not found.")
    lesson.payload = {k: v for k, v in lesson.payload.items() if k != "skipped"}
    session.add(lesson)
    session.commit()


@router.get("/stats", response_model=StatsOut)
def stats(tz_offset_min: int = 0, session: Session = Depends(get_session)) -> StatsOut:
    return StatsOut(**compute_stats(session, now_utc(), tz_offset_min).__dict__)
