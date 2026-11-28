# Recorded LLM responses

One folder per adapter, one JSON file per contract-test case: `{"responses": [{status, headers?, json}, ...]}`,
served in order by `tests/llm_fixtures.py`.

These were written by hand to each provider's documented response format. To replace a case with a
real recording, set the provider's API key and run `RECORD_LLM=1 uv run pytest tests/test_adapters_contract.py -k <case>`.
Only record from fixture text; never commit book content.
