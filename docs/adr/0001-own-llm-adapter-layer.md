# ADR-0001 — Own LLM adapter layer, routed by role

- Status: Accepted
- Date: 2026-11-28

## Context
A v1 goal is swapping cloud or local providers by config only, tested on 3 providers. Vendor SDKs differ in structured output, errors and token accounting, and drift over time.

## Decision
A small `LLMProvider` protocol (`complete`, `structured`, `count_tokens`) with three adapters: `openai_compat`, `anthropic`, `gemini`, over httpx. Pipeline code asks a router for a role; config maps roles to provider and model. LiteLLM is an optional fourth adapter behind the same interface, never a direct dependency of `core/`.

## Consequences
- One shared contract test suite covers every adapter; provider drift is contained in one file.
- `openai_compat` alone covers OpenAI, Mistral, Groq, DeepSeek, OpenRouter, Together, Ollama, vLLM, LM Studio, llama.cpp.
- We own retries, backoff, fallback and cost logging.

## Alternatives considered
- LiteLLM as the core layer: broad, but a large dependency surface and less control over structured-output fallbacks.
- Vendor SDKs directly in pipeline code: fastest to start, breaks the config-only switch goal.
