# CLAUDE.md

@AGENTS.md

Claude Code specifics:
- One milestone per session; finish by updating `docs/PROGRESS.md`.
- While iterating, run the narrowest test (`uv run pytest -k <pattern>` or `pnpm --dir web test -- <pattern>`); run the full suite before you finish.
- Use plan mode for anything touching `bookdrill/llm/base.py`, the router, the item schemas or the database schema.
