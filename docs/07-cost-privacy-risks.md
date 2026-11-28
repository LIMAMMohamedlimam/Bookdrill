# 07 — Cost, privacy and risks

## Cost (approximate)
A ~600-page book is roughly 330k tokens of text. With prompts, generation is ~450k input / ~250k output tokens, and verification ~700k input / ~100k output. Using a cheap model for `generate` and a mid-tier one for `verify` lands around $4–5 for the whole book, plus roughly $1–2 for diagrams and incident scenarios; fully local costs $0 but runs slower and gives weaker checks.

Guards: a mandatory estimate before each job, a per-job spend cap in config, and a running cost log from `llm_calls`.

## Privacy and copyright
Personal use only, with your own copy of the book. Book files and generated items never leave your machine except as prompts to the provider you choose; set `generate` and `verify` to a local model to keep everything offline. No export or sharing features in v1, and prompts require paraphrase with at most one short quote per item. Book files, extracted text and generated items are never committed to git.

## Risks
| Risk | Mitigation |
|---|---|
| Hallucinated or wrong answers | Separate verify role, `source_quote` on every item, flag button |
| Messy PDF structure | Prefer EPUB; editable TOC before generation |
| Weak JSON from small/local models | Schema-in-prompt, repair + one retry, mark failed, never crash |
| Shallow trivia questions | Prompt rules favour "why" and trade-offs; flag rate tracked |
| Provider API drift | Adapters isolated; contract tests per adapter |
| Cost surprise | Mandatory estimate before each job; per-job spend cap in config |
