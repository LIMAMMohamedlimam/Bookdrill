"""Role → provider routing with retries, per-provider concurrency, fallback and cost logging.

Pipeline code calls `router.structured("generate", messages, Schema)` and never sees a vendor.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel

from bookdrill.config import AppConfig, RoleName
from bookdrill.llm.base import (
    CompletionRequest,
    CompletionResult,
    LLMProvider,
    Message,
    ProviderError,
)
from bookdrill.llm.registry import build_providers
from bookdrill.llm.structured import structured_call

log = logging.getLogger("bookdrill.llm")


@dataclass
class CallRecord:
    role: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    cache_hit: bool = False
    prompt_hash: str = ""
    error: str | None = None


Recorder = Callable[[CallRecord], None]


@dataclass
class RoutedResult[T: BaseModel]:
    value: T | None
    error: str | None
    provider: str
    model: str
    cost_usd: float
    calls: int

    @property
    def ok(self) -> bool:
        return self.value is not None


@dataclass
class Route:
    provider: str
    model: str
    temperature: float | None
    max_tokens: int


@dataclass
class ProviderHealth:
    name: str
    adapter: str
    roles: list[str]
    ok: bool
    latency_ms: int | None
    error: str | None
    missing_key: str | None


def prompt_hash(messages: list[Message]) -> str:
    h = hashlib.sha256()
    for m in messages:
        h.update(m.role.encode())
        h.update(m.content.encode())
    return h.hexdigest()[:16]


class AllProvidersFailed(Exception):
    pass


class LLMRouter:
    def __init__(
        self,
        config: AppConfig,
        providers: dict[str, LLMProvider] | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.config = config
        self.providers = providers if providers is not None else build_providers(config, transport)
        self._sleep = sleep
        self._sems: dict[str, asyncio.Semaphore] = {}

    # -- routing ------------------------------------------------------------
    def routes(self, role: RoleName) -> list[Route]:
        rc = self.config.roles.get(role)
        routes = [Route(rc.provider, rc.model, rc.temperature, rc.max_tokens)]
        for name in self.config.roles.fallback:
            pc = self.config.providers[name]
            if name == rc.provider or not pc.default_model:
                continue
            routes.append(Route(name, pc.default_model, rc.temperature, rc.max_tokens))
        return routes

    def cost(self, model: str, input_tokens: int, output_tokens: int) -> tuple[float, bool]:
        price = self.config.price(model)
        if price is None:
            return 0.0, False
        return (input_tokens * price.input + output_tokens * price.output) / 1_000_000, True

    def _sem(self, name: str) -> asyncio.Semaphore:
        if name not in self._sems:
            pc = self.config.providers[name]
            default = (
                self.config.llm.local_concurrency
                if pc.is_local
                else self.config.llm.cloud_concurrency
            )
            self._sems[name] = asyncio.Semaphore(pc.concurrency or default)
        return self._sems[name]

    def _apply_overrides(
        self, provider: str, prompt_name: str | None, messages: list[Message]
    ) -> list[Message]:
        extra = self.config.prompt_overrides.get(provider, {}).get(prompt_name or "")
        if not extra:
            return messages
        out = list(messages)
        if out and out[0].role == "system":
            out[0] = Message("system", f"{out[0].content}\n\n{extra}")
        else:
            out.insert(0, Message("system", extra))
        return out

    # -- calls ----------------------------------------------------------------
    def _retrying(
        self, role: str, route: Route, recorder: Recorder | None, totals: dict[str, float]
    ) -> Callable[[CompletionRequest], Awaitable[CompletionResult]]:
        provider = self.providers[route.provider]
        llm = self.config.llm

        async def call(req: CompletionRequest) -> CompletionResult:
            attempt = 0
            phash = prompt_hash(req.messages)
            while True:
                start = time.perf_counter()
                try:
                    async with self._sem(route.provider):
                        result = await provider.complete(req)
                except ProviderError as exc:
                    if recorder:
                        recorder(
                            CallRecord(
                                role, route.provider, route.model,
                                latency_ms=int((time.perf_counter() - start) * 1000),
                                prompt_hash=phash, error=str(exc)[:500],
                            )
                        )  # fmt: skip
                    totals["calls"] += 1
                    if exc.retryable and attempt < llm.max_retries:
                        delay = exc.retry_after_s
                        if delay is None:
                            delay = llm.backoff_base_s * (2**attempt)
                        await self._sleep(min(delay, llm.backoff_max_s))
                        attempt += 1
                        continue
                    raise
                cost, _known = self.cost(route.model, result.input_tokens, result.output_tokens)
                totals["cost"] += cost
                totals["calls"] += 1
                if recorder:
                    recorder(
                        CallRecord(
                            role, route.provider, route.model, result.input_tokens,
                            result.output_tokens, cost, result.latency_ms, prompt_hash=phash,
                        )
                    )  # fmt: skip
                return result

        return call

    async def structured[T: BaseModel](
        self,
        role: RoleName,
        messages: list[Message],
        schema: type[T],
        *,
        prompt_name: str | None = None,
        recorder: Recorder | None = None,
        seed: int | None = None,
    ) -> RoutedResult[T]:
        last_error: str | None = None
        for route in self.routes(role):
            provider = self.providers[route.provider]
            totals = {"cost": 0.0, "calls": 0.0}
            req = CompletionRequest(
                messages=self._apply_overrides(route.provider, prompt_name, messages),
                model=route.model,
                max_tokens=route.max_tokens,
                temperature=route.temperature,
                seed=seed,
                timeout=self.config.llm.timeout_s,
            )
            try:
                res = await structured_call(
                    provider, self._retrying(role, route, recorder, totals), req, schema
                )
            except ProviderError as exc:
                last_error = str(exc)
                log.warning("%s failed for role %s: %s", route.provider, role, exc)
                continue
            return RoutedResult(
                res.value,
                res.error,
                route.provider,
                route.model,
                totals["cost"],
                int(totals["calls"]),
            )
        return RoutedResult(None, f"All providers failed. Last error: {last_error}", "", "", 0.0, 0)

    async def complete(
        self,
        role: RoleName,
        messages: list[Message],
        *,
        prompt_name: str | None = None,
        recorder: Recorder | None = None,
    ) -> tuple[CompletionResult, Route]:
        last: ProviderError | None = None
        for route in self.routes(role):
            totals = {"cost": 0.0, "calls": 0.0}
            req = CompletionRequest(
                messages=self._apply_overrides(route.provider, prompt_name, messages),
                model=route.model,
                max_tokens=route.max_tokens,
                temperature=route.temperature,
                timeout=self.config.llm.timeout_s,
            )
            try:
                return await self._retrying(role, route, recorder, totals)(req), route
            except ProviderError as exc:
                last = exc
        raise AllProvidersFailed(str(last))

    # -- health ---------------------------------------------------------------
    def missing_keys(self, roles: list[RoleName]) -> list[str]:
        """Env vars that a role's primary provider needs but are not set."""
        out = []
        for role in roles:
            pc = self.config.providers[self.config.roles.get(role).provider]
            if pc.missing_key() and pc.api_key_env not in out:
                out.append(pc.api_key_env or "")
        return out

    async def health(self, timeout_s: float = 10.0) -> list[ProviderHealth]:
        role_map: dict[str, list[str]] = {}
        for role in ("generate", "verify", "grade"):
            role_map.setdefault(self.config.roles.get(role).provider, []).append(role)
        for name in self.config.roles.fallback:
            role_map.setdefault(name, []).append("fallback")

        async def check(name: str) -> ProviderHealth:
            pc = self.config.providers[name]
            roles = role_map.get(name, [])
            if pc.missing_key():
                return ProviderHealth(name, pc.adapter, roles, False, None, "API key not set",
                                      pc.api_key_env)  # fmt: skip
            start = time.perf_counter()
            try:
                await asyncio.wait_for(self.providers[name].health(), timeout_s)
            except (ProviderError, TimeoutError) as exc:
                msg = str(exc) or "timed out"
                return ProviderHealth(name, pc.adapter, roles, False, None, msg[:300], None)
            ms = int((time.perf_counter() - start) * 1000)
            return ProviderHealth(name, pc.adapter, roles, True, ms, None, None)

        return list(await asyncio.gather(*(check(n) for n in self.config.providers)))

    async def aclose(self) -> None:
        for p in self.providers.values():
            closer: Any = getattr(p, "aclose", None)
            if closer:
                await closer()
