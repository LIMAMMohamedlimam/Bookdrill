"""Turn a verified diagram into "what goes here?" cards."""

from __future__ import annotations

import hashlib
import random
from typing import Any

from bookdrill.core.schemas import DiagramSpec

QUESTION = "What goes in the highlighted box?"


def diagram_questions(spec: DiagramSpec, seed: str) -> list[dict[str, Any]]:
    """One payload per quiz node. Options are shuffled deterministically from `seed`."""
    nodes = {n.id: n for n in spec.nodes}
    out = []
    for q in spec.quiz:
        node = nodes[q.node_id]
        options = [node.label, *q.distractors]
        digest = hashlib.sha256(f"{seed}:{node.id}".encode()).hexdigest()
        random.Random(int(digest[:16], 16)).shuffle(options)
        out.append(
            {
                "question": QUESTION,
                "options": options,
                "correct_index": options.index(node.label),
                "explanation": node.explanation,
                "hidden": node.id,
                "diagram": spec.model_dump(exclude={"quiz", "source_quote"}),
            }
        )
    return out
