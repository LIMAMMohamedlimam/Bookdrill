"""Diagram specs: a small graph the frontend lays out itself (no free-form Mermaid)."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from bookdrill.core.schemas.base import Sourced

MAX_NODES = 12  # PRD


class DiagramNode(BaseModel):
    id: str = Field(description="Short slug, unique in the diagram, e.g. 'leader'.")
    label: str = Field(max_length=60, description="2–5 words shown in the box.")
    explanation: str = Field(description="One or two sentences shown when the node is tapped.")


class DiagramEdge(BaseModel):
    source: str = Field(description="id of the node the arrow starts at.")
    target: str = Field(description="id of the node the arrow points to.")
    label: str = Field(default="", max_length=40, description="Optional 1–3 word arrow label.")


class DiagramQuiz(BaseModel):
    node_id: str = Field(description="A key node to hide in a 'what goes here?' question.")
    distractors: list[str] = Field(
        min_length=3, max_length=3, description="3 plausible but wrong labels for that box."
    )


class DiagramSpec(Sourced):
    title: str
    nodes: list[DiagramNode] = Field(min_length=3, max_length=MAX_NODES)
    edges: list[DiagramEdge] = Field(min_length=2)
    quiz: list[DiagramQuiz] = Field(
        min_length=1, max_length=2, description="1–2 nodes worth quizzing."
    )

    @model_validator(mode="after")
    def _graph(self) -> DiagramSpec:
        ids = [n.id for n in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("node ids must be unique")
        known = set(ids)
        for e in self.edges:
            if e.source not in known or e.target not in known:
                raise ValueError(f"edge {e.source}->{e.target} references an unknown node")
            if e.source == e.target:
                raise ValueError("an edge can't point at its own node")
        labels = {n.id: n.label.strip().lower() for n in self.nodes}
        for q in self.quiz:
            if q.node_id not in known:
                raise ValueError(f"quiz node {q.node_id} is not in the diagram")
            options = [labels[q.node_id], *(d.strip().lower() for d in q.distractors)]
            if len(set(options)) != len(options):
                raise ValueError("quiz distractors must differ from the answer and each other")
        return self
