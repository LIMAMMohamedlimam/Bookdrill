"""Anthropic Messages API. Structured output is a forced tool call."""

from __future__ import annotations

import json
from typing import Any

from bookdrill.llm.adapters.http import HttpAdapter
from bookdrill.llm.base import Capabilities, CompletionRequest, CompletionResult, ProviderError

ANTHROPIC_VERSION = "2023-06-01"


class AnthropicAdapter(HttpAdapter):
    default_base_url = "https://api.anthropic.com/v1"
    capabilities = Capabilities(json_schema=True, tools=True, max_context=200_000)

    def _headers(self) -> dict[str, str]:
        key = self._require_key() or ""
        return {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}

    def build_body(self, req: CompletionRequest) -> dict[str, Any]:
        turns = req.turns
        messages = [{"role": m.role, "content": m.content} for m in turns]
        if not messages or messages[0]["role"] != "user":
            messages.insert(0, {"role": "user", "content": "Go."})
        body: dict[str, Any] = {
            "model": req.model,
            "max_tokens": req.max_tokens,
            "messages": messages,
        }
        if req.system:
            body["system"] = req.system
        if req.temperature is not None:
            body["temperature"] = req.temperature
        if req.json_schema is not None:
            body["tools"] = [
                {
                    "name": req.schema_name,
                    "description": "Return the answer as this structure.",
                    "input_schema": req.json_schema,
                }
            ]
            body["tool_choice"] = {"type": "tool", "name": req.schema_name}
        return body

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        start = self._now()
        data = await self._post(f"{self.base_url}/messages", self.build_body(req), req.timeout)
        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise ProviderError(f"{self.name}: unexpected response shape", retryable=True)
        tool = next((b for b in blocks if b.get("type") == "tool_use"), None)
        if tool is not None:
            text = json.dumps(tool.get("input", {}))
        else:
            text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        usage = data.get("usage") or {}
        return CompletionResult(
            text=text,
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            model=data.get("model") or req.model,
            latency_ms=self._elapsed_ms(start),
            raw=data,
            truncated=data.get("stop_reason") == "max_tokens",
        )

    async def health(self) -> None:
        await self._get(f"{self.base_url}/models")
