"""Build provider instances from config."""

from __future__ import annotations

import httpx

from bookdrill.config import AppConfig
from bookdrill.llm.base import LLMProvider


def build_provider(
    name: str, config: AppConfig, transport: httpx.AsyncBaseTransport | None = None
) -> LLMProvider:
    pc = config.providers[name]
    kwargs = {
        "timeout_s": config.llm.timeout_s,
        "chars_per_token": config.llm.chars_per_token,
        "transport": transport,
    }
    if pc.adapter == "openai_compat":
        from bookdrill.llm.adapters.openai_compat import OpenAICompatAdapter

        return OpenAICompatAdapter(name, pc, **kwargs)
    if pc.adapter == "anthropic":
        from bookdrill.llm.adapters.anthropic import AnthropicAdapter

        return AnthropicAdapter(name, pc, **kwargs)  # type: ignore[arg-type]
    if pc.adapter == "gemini":
        from bookdrill.llm.adapters.gemini import GeminiAdapter

        return GeminiAdapter(name, pc, **kwargs)  # type: ignore[arg-type]
    if pc.adapter == "litellm":
        from bookdrill.llm.adapters.litellm_adapter import LiteLLMAdapter

        return LiteLLMAdapter(name, pc, chars_per_token=config.llm.chars_per_token)
    from bookdrill.llm.adapters.fake import FakeProvider

    return FakeProvider(name)


def build_providers(
    config: AppConfig, transport: httpx.AsyncBaseTransport | None = None
) -> dict[str, LLMProvider]:
    return {name: build_provider(name, config, transport) for name in config.providers}
