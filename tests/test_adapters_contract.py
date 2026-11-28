"""One contract suite, run against every adapter with recorded responses."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import BaseModel

from bookdrill.config import AppConfig, ProviderConfig
from bookdrill.llm.adapters.anthropic import AnthropicAdapter
from bookdrill.llm.adapters.fake import FakeProvider
from bookdrill.llm.adapters.gemini import GeminiAdapter
from bookdrill.llm.adapters.http import HttpAdapter
from bookdrill.llm.adapters.openai_compat import OpenAICompatAdapter
from bookdrill.llm.base import CompletionRequest, Message, ProviderError
from bookdrill.llm.router import CallRecord, LLMRouter
from tests.llm_fixtures import FixtureTransport

ADAPTERS = ["openai_compat", "anthropic", "gemini"]


class Answer(BaseModel):
    answer: str
    confidence: float


def make(
    adapter: str, case: str, monkeypatch: pytest.MonkeyPatch
) -> tuple[HttpAdapter, FixtureTransport]:
    monkeypatch.setenv("BD_TEST_KEY", "test-key")
    transport = FixtureTransport(adapter, case)
    cls: type[HttpAdapter]
    if adapter == "openai_compat":
        cfg = ProviderConfig(adapter="openai_compat", base_url="https://api.openai.com/v1",
                             api_key_env="BD_TEST_KEY")  # fmt: skip
        cls = OpenAICompatAdapter
    elif adapter == "anthropic":
        cfg = ProviderConfig(adapter="anthropic", api_key_env="BD_TEST_KEY")
        cls = AnthropicAdapter
    else:
        cfg = ProviderConfig(adapter="gemini", api_key_env="BD_TEST_KEY")
        cls = GeminiAdapter
    return cls(adapter, cfg, transport=transport), transport


REQ = CompletionRequest(
    messages=[Message("system", "Be brief."), Message("user", "Who takes writes?")],
    model="test-model",
    max_tokens=100,
    temperature=0.0,
)


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_complete(adapter: str, monkeypatch: pytest.MonkeyPatch) -> None:
    provider, transport = make(adapter, "complete", monkeypatch)
    res = await provider.complete(REQ)
    assert res.text == "Hello from the model."
    assert (res.input_tokens, res.output_tokens) == (42, 7)
    assert not res.truncated
    body = transport.bodies()[0]
    request = transport.requests[0]
    if adapter == "openai_compat":
        assert body["messages"][0] == {"role": "system", "content": "Be brief."}
        assert body["max_completion_tokens"] == 100  # official OpenAI host
        assert request.headers["authorization"] == "Bearer test-key"
    elif adapter == "anthropic":
        assert body["system"] == "Be brief."
        assert body["messages"] == [{"role": "user", "content": "Who takes writes?"}]
        assert request.headers["x-api-key"] == "test-key"
        assert request.headers["anthropic-version"]
    else:
        assert body["systemInstruction"]["parts"][0]["text"] == "Be brief."
        assert body["generationConfig"]["maxOutputTokens"] == 100
        assert str(request.url).endswith("/models/test-model:generateContent")
        assert request.headers["x-goog-api-key"] == "test-key"


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_structured_uses_native_schema_or_prompt(
    adapter: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, transport = make(adapter, "structured", monkeypatch)
    res = await provider.structured(REQ, Answer)
    assert res.value == Answer(answer="Leader", confidence=0.9)
    body = transport.bodies()[0]
    if adapter == "openai_compat":
        assert body["response_format"]["type"] == "json_schema"
        assert body["response_format"]["json_schema"]["schema"]["title"] == "Answer"
    elif adapter == "anthropic":
        assert body["tool_choice"] == {"type": "tool", "name": "Answer"}
        assert body["tools"][0]["input_schema"]["title"] == "Answer"
    else:
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert '"title": "Answer"' in body["systemInstruction"]["parts"][0]["text"].replace(
            '"title":"Answer"', '"title": "Answer"'
        )


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_lenient_repair(adapter: str, monkeypatch: pytest.MonkeyPatch) -> None:
    provider, transport = make(adapter, "repair", monkeypatch)
    res = await provider.structured(REQ, Answer)
    assert res.value == Answer(answer="Leader", confidence=0.9)
    assert len(transport.requests) == 1


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_one_retry_with_the_validation_error(
    adapter: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, transport = make(adapter, "retry_invalid", monkeypatch)
    res = await provider.structured(REQ, Answer)
    assert res.value is not None and len(res.results) == 2
    retry_body = str(transport.bodies()[1])
    assert "That JSON was invalid" in retry_body and "confidence" in retry_body


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_truncated_output_fails_without_retry(
    adapter: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, transport = make(adapter, "truncated", monkeypatch)
    res = await provider.structured(REQ, Answer)
    assert res.value is None and "max_tokens" in (res.error or "")
    assert len(transport.requests) == 1


def _router(adapter: str, provider: HttpAdapter, fallback: FakeProvider | None = None) -> LLMRouter:
    providers: dict[str, Any] = {adapter: provider}
    raw: dict[str, Any] = {
        "providers": {
            adapter: {"adapter": "fake"},
            "backup": {"adapter": "fake", "default_model": "b"},
        },
        "roles": {
            r: {"provider": adapter, "model": "test-model"} for r in ("generate", "verify", "grade")
        },
        "pricing": {"test-model": {"input": 1.0, "output": 2.0}},
        "llm": {"backoff_base_s": 0.5},
    }
    raw["roles"]["fallback"] = ["backup"]
    providers["backup"] = fallback or FakeProvider("backup")

    async def no_sleep(_s: float) -> None:
        return None

    return LLMRouter(AppConfig.model_validate(raw), providers, sleep=no_sleep)


@pytest.mark.parametrize("adapter", ADAPTERS)
@pytest.mark.parametrize("case", ["rate_limited", "server_error"])
async def test_router_retries_transient_errors(
    adapter: str, case: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, transport = make(adapter, case, monkeypatch)
    calls: list[CallRecord] = []
    res = await _router(adapter, provider).structured(
        "generate", REQ.messages, Answer, recorder=calls.append
    )
    assert res.value == Answer(answer="Leader", confidence=0.9)
    assert res.provider == adapter
    assert len(transport.requests) == 2
    assert calls[0].error and not calls[1].error
    assert calls[1].cost_usd == pytest.approx((42 * 1.0 + 7 * 2.0) / 1e6)


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_router_falls_back_on_hard_failure(
    adapter: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider, transport = make(adapter, "unauthorized", monkeypatch)
    backup = FakeProvider("backup", script=['{"answer": "Backup", "confidence": 1}'])
    res = await _router(adapter, provider, backup).structured("generate", REQ.messages, Answer)
    assert res.provider == "backup" and res.model == "b"
    assert res.value == Answer(answer="Backup", confidence=1)
    assert len(transport.requests) == 1  # 401 is not retried


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_health(adapter: str, monkeypatch: pytest.MonkeyPatch) -> None:
    provider, transport = make(adapter, "models", monkeypatch)
    await provider.health()
    assert transport.requests[0].method == "GET"


@pytest.mark.parametrize("adapter", ADAPTERS)
async def test_missing_key_is_a_clear_error(adapter: str, monkeypatch: pytest.MonkeyPatch) -> None:
    provider, _ = make(adapter, "complete", monkeypatch)
    monkeypatch.delenv("BD_TEST_KEY")
    with pytest.raises(ProviderError, match="BD_TEST_KEY is not set"):
        await provider.complete(REQ)
