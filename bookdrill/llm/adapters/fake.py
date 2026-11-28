"""A deterministic provider for tests, e2e and trying the app without keys.

With no script it writes plausible items from the text between <text> tags.
A script (list of str | Exception | callable) is consumed one entry per call.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from bookdrill.llm.base import (
    Capabilities,
    CompletionRequest,
    CompletionResult,
    StructuredResult,
)
from bookdrill.llm.structured import structured_call

ScriptEntry = str | Exception | Callable[[CompletionRequest], str]
_TEXT = re.compile(r"<text>\s*(.*?)\s*</text>", re.S)
_ITEMS = re.compile(r"<items>\s*(.*?)\s*</items>", re.S)
_SENT = re.compile(r"(?<=[.!?])\s+")


def _sentences(text: str) -> list[str]:
    paras = [p for p in text.split("\n\n") if len(p.split()) > 6]
    out = []
    for p in paras:
        out += [s.strip() for s in _SENT.split(p) if len(s.split()) >= 6]
    return out or [text.strip() or "The text is short."]


def _quote(sentence: str) -> str:
    return " ".join(sentence.split()[:12])


def fake_generate(text: str) -> dict[str, Any]:
    sents = _sentences(text)
    pick = [sents[i % len(sents)] for i in range(6)]
    body_words = " ".join(" ".join(sents) for _ in range(3)).split()[:320]
    filler = ["The text does not say this.", "The opposite of what the text says.",
              "Something unrelated to the text."]  # fmt: skip
    mcqs = [
        {
            "question": f"Which statement does the text support? ({i + 1})",
            "options": [pick[i], *(f"{f} ({i + 1})" for f in filler)],
            "correct_index": 0,
            "explanation": "The first option restates the text; the others contradict it.",
            "source_quote": _quote(pick[i]),
        }
        for i in range(3)
    ]
    cards = [
        {"front": f"Complete: {' '.join(s.split()[:5])}…", "back": s, "source_quote": _quote(s)}
        for s in pick[:3]
    ]
    return {
        "insufficient": False,
        "lesson": {"title": " ".join(pick[0].split()[:6]), "body": " ".join(body_words)},
        "mcqs": mcqs,
        "flashcards": cards,
        "open_question": {
            "prompt": "Explain why the main idea of this passage matters.",
            "model_answer": pick[0],
            "key_points": [pick[0]],
            "source_quote": _quote(pick[0]),
        },
    }


def fake_verify(items_json: str) -> dict[str, Any]:
    try:
        items = json.loads(items_json)
    except ValueError:
        items = []
    return {"verdicts": [{"id": i["id"], "verdict": "pass", "reason": ""} for i in items]}


class FakeProvider:
    capabilities = Capabilities(json_schema=True)

    def __init__(self, name: str = "fake", script: list[ScriptEntry] | None = None) -> None:
        self.name = name
        self.script = list(script or [])
        self.calls: list[CompletionRequest] = []

    def auto(self, req: CompletionRequest) -> str:
        prompt = "\n".join(m.content for m in req.messages)
        texts = _TEXT.findall(prompt)
        text = texts[-1] if texts else prompt
        name = req.schema_name
        if name == "GenerateOutput":
            return json.dumps(fake_generate(text))
        if name == "VerifyOutput":
            items = _ITEMS.findall(prompt)
            return json.dumps(fake_verify(items[-1] if items else "[]"))
        if name == "FixedItems":
            return json.dumps({"items": []})
        return "OK"

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        self.calls.append(req)
        entry: ScriptEntry | None = self.script.pop(0) if self.script else None
        if isinstance(entry, Exception):
            raise entry
        if callable(entry):
            text = entry(req)
        elif isinstance(entry, str):
            text = entry
        else:
            text = self.auto(req)
        prompt_chars = sum(len(m.content) for m in req.messages)
        return CompletionResult(
            text=text,
            input_tokens=math.ceil(prompt_chars / 4),
            output_tokens=math.ceil(len(text) / 4),
            model=req.model,
            latency_ms=1,
        )

    async def structured[T: BaseModel](
        self, req: CompletionRequest, schema: type[T]
    ) -> StructuredResult[T]:
        return await structured_call(self, self.complete, req, schema)

    def count_tokens(self, text: str) -> int:
        return math.ceil(len(text) / 4) if text else 0

    async def health(self) -> None:
        return None

    async def aclose(self) -> None:
        return None
