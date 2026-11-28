"""The provider interface. Only llm/adapters/* knows a vendor's wire format."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Literal, Protocol

from pydantic import BaseModel


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class CompletionRequest:
    messages: list[Message]
    model: str
    max_tokens: int
    temperature: float | None = 0.0
    seed: int | None = None
    timeout: float | None = None
    # When set, the adapter asks the provider for JSON matching this schema natively.
    json_schema: dict[str, Any] | None = None
    schema_name: str = "output"
    want_json: bool = False  # ask for a JSON object (json_object mode / JSON mime type)

    def with_messages(self, messages: list[Message]) -> CompletionRequest:
        return replace(self, messages=messages)

    @property
    def system(self) -> str:
        return "\n\n".join(m.content for m in self.messages if m.role == "system")

    @property
    def turns(self) -> list[Message]:
        return [m for m in self.messages if m.role != "system"]


@dataclass
class CompletionResult:
    text: str
    input_tokens: int
    output_tokens: int
    model: str
    latency_ms: int
    raw: dict[str, Any] = field(default_factory=dict)
    truncated: bool = False  # stopped at max_tokens


@dataclass(frozen=True)
class Capabilities:
    json_schema: bool = False  # can constrain output to a JSON schema natively
    json_object: bool = False  # can force "some JSON object" (schema still goes in the prompt)
    tools: bool = False
    max_context: int = 128_000
    streaming: bool = False


@dataclass
class StructuredResult[T: BaseModel]:
    value: T | None
    results: list[CompletionResult]  # one per attempt
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.value is not None


class ProviderError(Exception):
    """A failed provider call. `retryable` errors are retried with backoff."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        retryable: bool = False,
        retry_after_s: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.retryable = retryable
        self.retry_after_s = retry_after_s


class LLMProvider(Protocol):
    name: str
    capabilities: Capabilities

    async def complete(self, req: CompletionRequest) -> CompletionResult: ...

    async def structured[T: BaseModel](
        self, req: CompletionRequest, schema: type[T]
    ) -> StructuredResult[T]: ...

    def count_tokens(self, text: str) -> int: ...

    async def health(self) -> None:
        """Raise ProviderError if the provider can't be reached or the key is refused."""
        ...
