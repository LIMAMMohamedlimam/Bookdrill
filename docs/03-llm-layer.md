# 03 — Provider-agnostic LLM layer

The app never imports a vendor SDK outside `llm/adapters/`. Pipeline code asks for a *role* (`generate`, `verify`, `grade`), and config decides which provider and model serve it.

## Interface (`llm/base.py`)
```python
class LLMProvider(Protocol):
    name: str
    capabilities: Capabilities  # json_schema, tools, max_context, streaming

    async def complete(self, req: CompletionRequest) -> CompletionResult: ...
    async def structured(
        self, req: CompletionRequest, schema: type[BaseModel]
    ) -> StructuredResult[BaseModel]: ...
    def count_tokens(self, text: str) -> int: ...  # estimate is fine


# CompletionRequest: messages, max_tokens, temperature, seed?, timeout
# CompletionResult: text, input_tokens, output_tokens, model, latency_ms, raw
```

## Adapters in v1 (three cover nearly everything)
| Adapter | Covers |
|---|---|
| `openai_compat` | OpenAI, Mistral, Groq, DeepSeek, OpenRouter, Together, and local servers: Ollama, vLLM, LM Studio, llama.cpp |
| `anthropic` | Claude models (native messages API) |
| `gemini` | Google Gemini |
| `litellm` (optional) | Escape hatch for anything else, behind the same interface |

## Config (`config.yaml`, secrets from env vars only)
```yaml
providers:
  local:
    adapter: openai_compat
    base_url: http://localhost:11434/v1
    api_key_env: null
  claude:
    adapter: anthropic
    api_key_env: ANTHROPIC_API_KEY
  openai:
    adapter: openai_compat
    base_url: https://api.openai.com/v1
    api_key_env: OPENAI_API_KEY
  deepseek:
    adapter: openai_compat
    base_url: https://api.deepseek.com/v1
    api_key_env: DEEPSEEK_API_KEY

roles:
  generate: { provider: deepseek, model: "<any-model-id>", temperature: 0.4 }  # cheap drafts
  verify:   { provider: claude, model: "<any-model-id>", temperature: 0 }      # different model checks
  grade:    { provider: openai, model: "<any-model-id>", temperature: 0 }
  fallback: [openai, claude]   # tried in order on hard failure

pricing:  # USD per 1M tokens, used for estimates and the cost log
  "<any-model-id>": { input: 0.0, output: 0.0 }
```
These are the providers the owner has keys for (OpenAI, Anthropic, DeepSeek); `local` (Ollama) stays defined for offline use. Point every role at `local` to keep everything on the laptop.

Config is validated with Pydantic at startup; an unknown key, an unknown provider or a role pointing at a missing provider fails fast with a message naming the key. A missing API key env var does not stop the app: `/api/providers/health` reports it, and an estimate or job that needs that provider is refused with a message naming the variable.

## Structured output strategy (same Pydantic schema for every provider)
1. If the adapter reports `json_schema` support, pass the schema natively.
2. Otherwise, put the JSON schema in the prompt and ask for JSON only.
3. Parse with Pydantic; on failure, try a lenient repair (strip fences, trailing commas), then one retry that includes the validation error.
4. Still invalid: mark the item failed and move on; the job never crashes on one bad response.

## Reliability
- Retries with exponential backoff on 429 / 5xx / timeouts; a concurrency limit per provider (e.g. 4 for cloud, 1 for local).
- On repeated hard failure, move to the next provider in `fallback`.
- Every call is logged to `llm_calls` (role, provider, model, tokens, cost, latency, prompt hash).
- Contract tests: one shared test suite runs against each adapter with recorded responses, plus an opt-in live smoke test.

## Prompts
Prompts stay provider-neutral: plain system + user messages, with no vendor-specific features required. A provider-specific tweak goes in an optional `prompt_overrides` map in config, never in code.
