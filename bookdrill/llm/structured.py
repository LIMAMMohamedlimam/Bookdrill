"""Structured output, the same for every provider (docs/03-llm-layer.md).

1. Native JSON schema if the adapter supports it, else the schema goes in the prompt.
2. Parse with Pydantic; on failure, a lenient repair (fences, trailing commas, prose).
3. Still invalid: one retry that includes the validation error.
4. Still invalid: return an error; callers mark the item failed and move on.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import Any

from pydantic import BaseModel, ValidationError

from bookdrill.llm.base import (
    CompletionRequest,
    CompletionResult,
    LLMProvider,
    Message,
    StructuredResult,
)

_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)
_TRAILING_COMMA = re.compile(r",(\s*[}\]])")


def json_schema_for(schema: type[BaseModel]) -> dict[str, Any]:
    return schema.model_json_schema()


def schema_instructions(schema: type[BaseModel]) -> str:
    return (
        "Reply with a single JSON object and nothing else: no prose, no Markdown fences. "
        "It must match this JSON schema:\n" + json.dumps(json_schema_for(schema), indent=None)
    )


def repair_json(text: str) -> str:
    """Best-effort cleanup of almost-JSON from small models."""
    s = _FENCE.sub("", text.strip())
    start, end = s.find("{"), s.rfind("}")
    if start != -1 and end > start:
        s = s[start : end + 1]
    s = _TRAILING_COMMA.sub(r"\1", s)
    return s


def parse_into[T: BaseModel](text: str, schema: type[T]) -> T:
    try:
        return schema.model_validate_json(text)
    except ValidationError as first:
        repaired = repair_json(text)
        if repaired == text:
            raise first from None
        return schema.model_validate_json(repaired)


def _short_error(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors()[:8]:
        loc = ".".join(str(p) for p in err["loc"]) or "(root)"
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)


async def structured_call[T: BaseModel](
    provider: LLMProvider,
    complete_fn: Any,
    req: CompletionRequest,
    schema: type[T],
) -> StructuredResult[T]:
    """Run the strategy above. `complete_fn` is the adapter's raw complete()."""
    caps = provider.capabilities
    if caps.json_schema:
        first_req = replace(
            req, json_schema=json_schema_for(schema), schema_name=schema.__name__, want_json=True
        )
        if not any(m.role == "system" for m in req.messages):
            first_req = first_req.with_messages(
                [Message("system", "Reply in JSON."), *req.messages]
            )
    else:
        messages = list(req.messages)
        instructions = schema_instructions(schema)
        if messages and messages[0].role == "system":
            messages[0] = Message("system", f"{messages[0].content}\n\n{instructions}")
        else:
            messages.insert(0, Message("system", instructions))
        first_req = replace(req, messages=messages, want_json=True)

    results: list[CompletionResult] = []
    res: CompletionResult = await complete_fn(first_req)
    results.append(res)
    try:
        return StructuredResult(parse_into(res.text, schema), results)
    except ValidationError as exc:
        error = _short_error(exc)
    if res.truncated:
        return StructuredResult(
            None, results, f"Output hit max_tokens before the JSON ended. {error}"
        )

    retry_req = first_req.with_messages(
        [
            *first_req.messages,
            Message("assistant", res.text),
            Message(
                "user",
                f"That JSON was invalid: {error}. Reply with the corrected JSON object only.",
            ),
        ]
    )
    res = await complete_fn(retry_req)
    results.append(res)
    try:
        return StructuredResult(parse_into(res.text, schema), results)
    except ValidationError as exc:
        return StructuredResult(None, results, f"Invalid JSON after one retry: {_short_error(exc)}")
