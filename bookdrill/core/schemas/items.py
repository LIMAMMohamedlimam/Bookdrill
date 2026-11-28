"""Per-chunk generation and verification schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SOURCE_QUOTE_MAX_WORDS = 25  # PRD: one short quote per item
LESSON_MIN_WORDS = 150  # PRD asks for 300–500; validation is looser so retries stay rare
LESSON_MAX_WORDS = 800


class Sourced(BaseModel):
    source_quote: str = Field(
        description="Words copied exactly from the text that support the answer, at most 25 words."
    )

    @field_validator("source_quote")
    @classmethod
    def _short_quote(cls, v: str) -> str:
        v = v.strip().strip('"“”')
        if not v:
            raise ValueError("source_quote must not be empty")
        if len(v.split()) > SOURCE_QUOTE_MAX_WORDS:
            raise ValueError(f"source_quote must be at most {SOURCE_QUOTE_MAX_WORDS} words")
        return v


class Lesson(BaseModel):
    title: str = Field(description="Short title for the lesson.")
    body: str = Field(description="300–500 words of Markdown, in your own words.")

    @field_validator("body")
    @classmethod
    def _length(cls, v: str) -> str:
        words = len(v.split())
        if not LESSON_MIN_WORDS <= words <= LESSON_MAX_WORDS:
            raise ValueError(f"lesson body has {words} words; write 300–500")
        return v


class MCQ(Sourced):
    question: str
    options: list[str] = Field(min_length=3, max_length=5, description="Usually 4 options.")
    correct_index: int = Field(ge=0, description="0-based index of the one correct option.")
    explanation: str = Field(
        description="Why the answer is right and why each distractor is wrong."
    )

    @model_validator(mode="after")
    def _check(self) -> MCQ:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index is out of range")
        if len({o.strip().lower() for o in self.options}) != len(self.options):
            raise ValueError("options must be different")
        return self


class Flashcard(Sourced):
    front: str
    back: str


class OpenPrompt(Sourced):
    prompt: str = Field(description='An "explain why" question.')
    model_answer: str = Field(description="A good 2–4 sentence answer.")
    key_points: list[str] = Field(
        min_length=1, max_length=5, description="Points a correct answer must make."
    )


class GenerateOutput(BaseModel):
    insufficient: bool = Field(
        default=False,
        description="True if the text is too thin to teach from (then omit the rest).",
    )
    lesson: Lesson | None = None
    mcqs: list[MCQ] = Field(default_factory=list, description="3–5 questions.")
    flashcards: list[Flashcard] = Field(default_factory=list, description="3–6 cards.")
    open_question: OpenPrompt | None = None

    @model_validator(mode="after")
    def _complete(self) -> GenerateOutput:
        if self.insufficient:
            return self
        if self.lesson is None:
            raise ValueError("lesson is required")
        if not 3 <= len(self.mcqs) <= 5:
            raise ValueError("write 3 to 5 mcqs")
        if not 3 <= len(self.flashcards) <= 6:
            raise ValueError("write 3 to 6 flashcards")
        return self


class Verdict(BaseModel):
    id: str = Field(description="The item id as given, e.g. mcq-2.")
    verdict: Literal["pass", "fix", "reject"]
    reason: str = Field(default="", description="Why, in one sentence. Required for fix/reject.")


class VerifyOutput(BaseModel):
    verdicts: list[Verdict]


class FixedItem(BaseModel):
    id: str
    lesson: Lesson | None = None
    mcq: MCQ | None = None
    flashcard: Flashcard | None = None
    open_question: OpenPrompt | None = None


class FixedItems(BaseModel):
    items: list[FixedItem]
