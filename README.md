# BookDrill

BookDrill turns a technical book you own (PDF or EPUB) into daily 5–10 minute lessons, quizzes, flashcards, interactive diagrams and incident simulations, scheduled by spaced repetition (FSRS), using whichever LLM provider you configure.

Single-user, self-hosted: one FastAPI process plus a React PWA you can install on Android.

## Quick start

With Docker (laptop or small VPS):

```sh
cp config.example.yaml config.yaml   # pick providers and models per role
cp .env.example .env                 # API keys for the providers you use
docker compose up -d                 # http://localhost:8080, or your Tailscale IP from the phone
```

For development:

```sh
uv sync && pnpm --dir web install
make dev        # API on :8000, web on :5173 (prints a LAN URL for your phone)
make test       # Python + web unit tests;  make e2e for Playwright
```

Only a DeepSeek key? `cp config.deepseek.yaml config.yaml` (all three roles on `deepseek-chat`, about $0.50 for a 600-page book).

No keys yet? Point every role at a provider with `adapter: fake` in config.yaml to click through the app with generated placeholder content.

Then: Library → upload a book → fix the table of contents → Estimate cost → Start generating → Today.

## Docs

- Specs and decisions: [`docs/README.md`](docs/README.md)
- Rules for coding agents: [`AGENTS.md`](AGENTS.md)
- Status and what still needs checking: [`docs/PROGRESS.md`](docs/PROGRESS.md)

Personal use only, with your own copy of the book. Book files and generated content live in `data/` and are never committed.
