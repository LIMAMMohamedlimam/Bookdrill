"""Pydantic schemas shared by prompts and parsing, for every provider."""

from bookdrill.core.schemas.diagrams import DiagramEdge, DiagramNode, DiagramQuiz, DiagramSpec
from bookdrill.core.schemas.grading import VERDICT_RATING, GradeOutput
from bookdrill.core.schemas.incidents import (
    IncidentChoice,
    IncidentOutput,
    IncidentScenario,
    IncidentStep,
)
from bookdrill.core.schemas.items import (
    MCQ,
    FixedItem,
    FixedItems,
    Flashcard,
    GenerateOutput,
    Lesson,
    OpenPrompt,
    Verdict,
    VerifyOutput,
)

__all__ = [
    "MCQ",
    "VERDICT_RATING",
    "DiagramEdge",
    "DiagramNode",
    "DiagramQuiz",
    "DiagramSpec",
    "FixedItem",
    "FixedItems",
    "Flashcard",
    "GenerateOutput",
    "GradeOutput",
    "IncidentChoice",
    "IncidentOutput",
    "IncidentScenario",
    "IncidentStep",
    "Lesson",
    "OpenPrompt",
    "Verdict",
    "VerifyOutput",
]
