"""Optional escape hatch: any provider LiteLLM supports, behind the same interface.

LiteLLM is not a dependency. Install it yourself (`uv add litellm`) to use adapter: litellm.
"""

from __future__ import annotations

import importlib
import math
import time
from typing import Any

from pydantic import BaseModel

from bookdrill.config import ProviderConfig
from bookdrill.llm.base import (
    Capabilities,
    CompletionRequest,
    CompletionResult,
    ProviderError,
    StructuredResult,
)
from bookdrill.llm.structured import structured_call


class LiteLLMAdapter:
    capabilities = Capabilities()

    def __init__(self, name: str, config: ProviderConfig, *, chars_per_token: float = 4.0) -> None:
        self.name = name
        self.config = config
        self.chars_per_token = chars_per_token
        try:
            self._litellm: Any = importlib.import_module("litellm")
        except ImportError as exc:
            raise ProviderError(
                f"{name}: adapter 'litellm' needs the litellm package (uv add litellm)."
            ) from exc

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        start = time.perf_counter()
        kwargs: dict[str, Any] = {
            "model": req.model,
            "messages": [{"role": m.role, "content": m.content} for m in req.messages],
            "max_tokens": req.max_tokens,
            "api_base": self.config.base_url,
            "api_key": self.config.api_key(),
        }
        if req.temperature is not None:
            kwargs["temperature"] = req.temperature
        try:
            resp = await self._litellm.acompletion(**kwargs)
        except Exception as exc:  # LiteLLM wraps vendor errors in many types
            status = getattr(exc, "status_code", None)
            retryable = status in {408, 429, 500, 502, 503, 504, 529} or status is None
            raise ProviderError(f"{self.name}: {exc}", status=status, retryable=retryable) from exc
        choice = resp.choices[0]
        usage = getattr(resp, "usage", None)
        return CompletionResult(
            text=choice.message.content or "",
            input_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
            model=getattr(resp, "model", req.model),
            latency_ms=int((time.perf_counter() - start) * 1000),
            truncated=getattr(choice, "finish_reason", None) == "length",
        )

    async def structured[T: BaseModel](
        self, req: CompletionRequest, schema: type[T]
    ) -> StructuredResult[T]:
        return await structured_call(self, self.complete, req, schema)

    def count_tokens(self, text: str) -> int:
        return math.ceil(len(text) / self.chars_per_token) if text else 0

    async def health(self) -> None:
        return None

    async def aclose(self) -> None:
        return None
