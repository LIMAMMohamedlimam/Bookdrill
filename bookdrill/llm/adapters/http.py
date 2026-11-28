"""Shared HTTP plumbing for adapters: one httpx client, error mapping."""

from __future__ import annotations

import math
import time
from typing import Any

import httpx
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

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None


class HttpAdapter:
    name: str
    capabilities: Capabilities = Capabilities()
    default_base_url: str = ""

    def __init__(
        self,
        name: str,
        config: ProviderConfig,
        *,
        timeout_s: float = 120.0,
        chars_per_token: float = 4.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.name = name
        self.config = config
        self.base_url = (config.base_url or self.default_base_url).rstrip("/")
        self.chars_per_token = chars_per_token
        self._client = httpx.AsyncClient(timeout=timeout_s, transport=transport)

    # -- adapter-specific -------------------------------------------------
    def _headers(self) -> dict[str, str]:
        return {}

    def _require_key(self) -> str | None:
        key = self.config.api_key()
        if self.config.api_key_env and not key:
            raise ProviderError(
                f"{self.name}: env var {self.config.api_key_env} is not set.", status=401
            )
        return key

    # -- shared -------------------------------------------------------------
    async def _post(
        self, url: str, body: dict[str, Any], timeout_s: float | None
    ) -> dict[str, Any]:
        try:
            response = await self._client.post(
                url,
                json=body,
                headers=self._headers(),
                timeout=timeout_s or httpx.USE_CLIENT_DEFAULT,
            )
        except httpx.TimeoutException as exc:
            raise ProviderError(f"{self.name}: request timed out", retryable=True) from exc
        except httpx.TransportError as exc:
            raise ProviderError(f"{self.name}: connection failed ({exc})", retryable=True) from exc
        return self._check(response)

    async def _get(self, url: str) -> dict[str, Any]:
        try:
            response = await self._client.get(url, headers=self._headers())
        except httpx.TimeoutException as exc:
            raise ProviderError(f"{self.name}: request timed out", retryable=True) from exc
        except httpx.TransportError as exc:
            raise ProviderError(f"{self.name}: connection failed ({exc})", retryable=True) from exc
        return self._check(response)

    def _check(self, response: httpx.Response) -> dict[str, Any]:
        if response.status_code >= 400:
            detail = response.text[:300]
            raise ProviderError(
                f"{self.name}: HTTP {response.status_code}: {detail}",
                status=response.status_code,
                retryable=response.status_code in RETRYABLE_STATUS,
                retry_after_s=_retry_after(response),
            )
        try:
            data: dict[str, Any] = response.json()
        except ValueError as exc:
            raise ProviderError(f"{self.name}: response was not JSON", retryable=True) from exc
        return data

    def count_tokens(self, text: str) -> int:
        return math.ceil(len(text) / self.chars_per_token) if text else 0

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        raise NotImplementedError

    async def structured[T: BaseModel](
        self, req: CompletionRequest, schema: type[T]
    ) -> StructuredResult[T]:
        return await structured_call(self, self.complete, req, schema)

    async def health(self) -> None:
        raise NotImplementedError

    async def aclose(self) -> None:
        await self._client.aclose()

    @staticmethod
    def _now() -> float:
        return time.perf_counter()

    def _elapsed_ms(self, start: float) -> int:
        return int((self._now() - start) * 1000)
