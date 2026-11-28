"""OpenAI-compatible chat completions: OpenAI, DeepSeek, Mistral, Groq, OpenRouter,
Together, and local servers (Ollama, vLLM, LM Studio, llama.cpp)."""

from __future__ import annotations

from typing import Any

from bookdrill.llm.adapters.http import HttpAdapter
from bookdrill.llm.base import Capabilities, CompletionRequest, CompletionResult, ProviderError


class OpenAICompatAdapter(HttpAdapter):
    default_base_url = "https://api.openai.com/v1"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        official = "api.openai.com" in self.base_url
        self.json_mode = self.config.json_mode or ("schema" if official else "none")
        self.token_param = self.config.token_param or (
            "max_completion_tokens" if official else "max_tokens"
        )
        self.capabilities = Capabilities(
            json_schema=self.json_mode == "schema", json_object=self.json_mode == "object"
        )

    def _headers(self) -> dict[str, str]:
        key = self._require_key()
        return {"Authorization": f"Bearer {key}"} if key else {}

    def build_body(self, req: CompletionRequest) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": req.model,
            "messages": [{"role": m.role, "content": m.content} for m in req.messages],
            self.token_param: req.max_tokens,
        }
        if req.temperature is not None:
            body["temperature"] = req.temperature
        if req.seed is not None:
            body["seed"] = req.seed
        if req.json_schema is not None and self.json_mode == "schema":
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": req.schema_name,
                    "schema": req.json_schema,
                    "strict": False,
                },
            }
        elif req.want_json and self.json_mode in {"schema", "object"}:
            body["response_format"] = {"type": "json_object"}
        return body

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        start = self._now()
        data = await self._post(
            f"{self.base_url}/chat/completions", self.build_body(req), req.timeout
        )
        try:
            choice = data["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"{self.name}: unexpected response shape", retryable=True) from exc
        text = message.get("content")
        if text is None:
            refusal = message.get("refusal") or "empty content"
            raise ProviderError(f"{self.name}: no content ({refusal})")
        usage = data.get("usage") or {}
        return CompletionResult(
            text=text,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            model=data.get("model") or req.model,
            latency_ms=self._elapsed_ms(start),
            raw=data,
            truncated=choice.get("finish_reason") == "length",
        )

    async def health(self) -> None:
        await self._get(f"{self.base_url}/models")
