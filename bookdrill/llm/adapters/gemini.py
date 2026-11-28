"""Google Gemini generateContent. JSON via responseMimeType; schema in the prompt."""

from __future__ import annotations

from typing import Any

from bookdrill.llm.adapters.http import HttpAdapter
from bookdrill.llm.base import Capabilities, CompletionRequest, CompletionResult, ProviderError


class GeminiAdapter(HttpAdapter):
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"
    capabilities = Capabilities(json_object=True, max_context=1_000_000)

    def _headers(self) -> dict[str, str]:
        key = self._require_key()
        return {"x-goog-api-key": key} if key else {}

    def build_body(self, req: CompletionRequest) -> dict[str, Any]:
        contents = [
            {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
            for m in req.turns
        ]
        config: dict[str, Any] = {"maxOutputTokens": req.max_tokens}
        if req.temperature is not None:
            config["temperature"] = req.temperature
        if req.seed is not None:
            config["seed"] = req.seed
        if req.want_json:
            config["responseMimeType"] = "application/json"
        body: dict[str, Any] = {"contents": contents, "generationConfig": config}
        if req.system:
            body["systemInstruction"] = {"parts": [{"text": req.system}]}
        return body

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        start = self._now()
        url = f"{self.base_url}/models/{req.model}:generateContent"
        data = await self._post(url, self.build_body(req), req.timeout)
        try:
            candidate = data["candidates"][0]
        except (KeyError, IndexError, TypeError) as exc:
            reason = (data.get("promptFeedback") or {}).get("blockReason")
            raise ProviderError(
                f"{self.name}: no candidates ({reason or 'unexpected shape'})"
            ) from exc
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata") or {}
        return CompletionResult(
            text=text,
            input_tokens=int(usage.get("promptTokenCount") or 0),
            output_tokens=int(usage.get("candidatesTokenCount") or 0),
            model=data.get("modelVersion") or req.model,
            latency_ms=self._elapsed_ms(start),
            raw=data,
            truncated=candidate.get("finishReason") == "MAX_TOKENS",
        )

    async def health(self) -> None:
        await self._get(f"{self.base_url}/models")
