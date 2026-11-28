"""Incident scenarios: a branching on-call exercise built from one chapter."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from bookdrill.core.schemas.base import Sourced

MAX_DEPTH = 4  # PRD: depth ≤ 4
MAX_STEPS = 8


class IncidentChoice(BaseModel):
    id: str = Field(description="Unique within the scenario, e.g. 's1-a'.")
    text: str = Field(description="What the on-call engineer does.")
    outcome: str = Field(description="What happens next, as the system would show it.")
    explanation: str = Field(description="Why, tied to a concept from the chapter.")
    best: bool = Field(description="True for exactly one choice per step: the best action.")
    next: str | None = Field(
        default=None, description="id of the next step, or null if this choice ends the incident."
    )


class IncidentStep(BaseModel):
    id: str
    prompt: str = Field(description="The situation and the question at this point.")
    choices: list[IncidentChoice] = Field(min_length=2, max_length=4)


class IncidentScenario(Sourced):
    title: str
    alert: str = Field(description='The page that wakes you, e.g. "reads return stale data".')
    symptoms: list[str] = Field(min_length=1, max_length=5)
    start: str = Field(description="id of the first step.")
    steps: list[IncidentStep] = Field(min_length=2, max_length=MAX_STEPS)
    resolution: str = Field(description="How the best path resolves the incident.")
    concepts: list[str] = Field(min_length=1, max_length=5, description="Chapter concepts used.")

    @model_validator(mode="after")
    def _tree(self) -> IncidentScenario:
        steps = {s.id: s for s in self.steps}
        if len(steps) != len(self.steps):
            raise ValueError("step ids must be unique")
        if self.start not in steps:
            raise ValueError("start must be a step id")
        choice_ids = [c.id for s in self.steps for c in s.choices]
        if len(set(choice_ids)) != len(choice_ids):
            raise ValueError("choice ids must be unique")
        for s in self.steps:
            if sum(c.best for c in s.choices) != 1:
                raise ValueError(f"step {s.id} must have exactly one best choice")
            for c in s.choices:
                if c.next is not None and c.next not in steps:
                    raise ValueError(f"choice {c.id} points at unknown step {c.next}")

        def depth(step_id: str, path: tuple[str, ...]) -> int:
            if step_id in path:
                raise ValueError("the scenario has a loop; every path must end")
            step = steps[step_id]
            return 1 + max(
                (depth(c.next, (*path, step_id)) for c in step.choices if c.next), default=0
            )

        if depth(self.start, ()) > MAX_DEPTH:
            raise ValueError(f"paths can be at most {MAX_DEPTH} decisions deep")
        reachable: set[str] = set()
        todo = [self.start]
        while todo:
            sid = todo.pop()
            if sid in reachable:
                continue
            reachable.add(sid)
            todo += [c.next for c in steps[sid].choices if c.next]
        if reachable != set(steps):
            raise ValueError("every step must be reachable from start")
        if len(self.best_path()) < 2:
            raise ValueError("the best path needs at least 2 decisions")
        return self

    def best_path(self) -> list[str]:
        """Choice ids along the best path, start to resolution."""
        steps = {s.id: s for s in self.steps}
        out: list[str] = []
        sid: str | None = self.start
        while sid is not None and len(out) <= MAX_STEPS:
            best = next(c for c in steps[sid].choices if c.best)
            out.append(best.id)
            sid = best.next
        return out


class IncidentOutput(BaseModel):
    insufficient: bool = Field(
        default=False, description="True if the chapter can't support a realistic incident."
    )
    scenarios: list[IncidentScenario] = Field(default_factory=list, description="1 or 2.")

    @model_validator(mode="after")
    def _count(self) -> IncidentOutput:
        if not self.insufficient and not 1 <= len(self.scenarios) <= 2:
            raise ValueError("write 1 or 2 scenarios")
        return self
