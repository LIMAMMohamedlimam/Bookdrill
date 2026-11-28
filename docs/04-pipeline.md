# 04 — Ingestion and generation pipeline

Generation runs once per section as a background job, is cached by content hash, and only keeps items that pass a grounding check against the source text.

## Stages
1. **Parse.** EPUB via ebooklib + BeautifulSoup (uses the book's own TOC/nav). PDF via PyMuPDF: use the embedded outline if present; else detect headings from font size and bold runs. Output: Book → Chapter → Section with clean text, page/anchor refs.
2. **Review TOC.** You merge, split or rename sections in the UI before any LLM call. Drop front matter, index and references by default (titles such as Preface, Contents, Acknowledgments, Index, References, Bibliography, and their children). A section's span runs from its heading to the next heading at any level. Merging or splitting a section that already has generated items is refused.
3. **Chunk.** One section = one generation unit, target 1,500–4,000 tokens. Longer sections split on sub-headings, then paragraphs, with 10% overlap. Each chunk keeps `section_id` and character offsets so items can link back. Sections under `chunking.min_section_tokens` (default 150) are marked "short" in the TOC and skipped by generation; merge them into a neighbour to include them.
4. **Estimate.** Token count × config pricing → cost shown before you confirm.
5. **Generate** (role `generate`). One structured call per chunk returns: a lesson (300–500 words, own words), 3–5 MCQs (one correct, plausible distractors, explanation, `source_quote` ≤ 25 words), 3–6 flashcards, 1 optional "explain why" prompt, and 1 diagram spec. Once per chapter, a separate call builds 1–2 incident scenarios from all its sections.
6. **Verify** (role `verify`, ideally a different model). For each item: is the answer supported by the chunk? Is exactly one option correct? Output `pass | fix | reject` + reason. `fix` gets one regeneration; `reject` is dropped.
7. **Store.** Items saved with `prompt_version`, `model`, `cache_key`. Cache key = hash(chunk_text + prompt_version + generate model): same key, no call (a `cache_hit` row is still logged).

Details settled in M2:
- Before verify, each `source_quote` is located in the chunk word by word (case, quotes and dashes ignored); one that isn't found is sent to fix even if verify passed it. The located span is stored as `payload.source` (offsets in the section text), which the "Source" button opens.
- Verify sees every item of a chunk in one call. Items marked `fix` get one batched fix call (role `generate`, `prompts/fix.md`) and one more verify; anything not passing then is stored as `rejected` (hidden, kept for the pass-rate metric). `payload.verify` records the first and final verdict.
- If the lesson itself does not pass, nothing from that chunk is stored and the chunk counts as failed; a later run retries it.
- `insufficient: true` from generate stores a hidden marker so the chunk is a cache hit next time.
- All items of a chunk are written in one transaction.

## Prompt rules (in `prompts/*.md`, versioned)
- Paraphrase; never copy more than one short quote per item.
- Test understanding and trade-offs ("why would leader-based replication fail here?"), not trivia like page numbers or author names.
- Distractors must be wrong for a reason stated in the explanation.
- Use only the provided text; say `INSUFFICIENT` rather than invent.

## Diagrams and incident simulations
- **Diagram spec.** The LLM returns a small graph as JSON (nodes with id, label, explanation; edges with label), not free-form Mermaid, so every provider can produce it and Pydantic can validate it. Max 12 nodes. The frontend lays it out with Mermaid (or React Flow) from that JSON.
- **Diagram interactions.** Tap a node to reveal its explanation; "what goes here?" questions hide one node and offer 4 options. Each hidden-node question becomes a normal card in FSRS.
- **Incident scenario.** A branching JSON tree: alert and symptoms (e.g. "reads return stale data after failover"), then 3–4 decision steps with 2–4 choices each, each choice leading to an outcome and an explanation tied to a chapter concept. Depth ≤ 4, every path ends in a resolution.
- **Verification.** `verify` checks each node, edge and choice against the chapter text, checks the tree has exactly one best path, and rejects scenarios that need facts outside the book.
- **Scoring.** Picking the best path first try = Good; recovering after a wrong turn = Hard; the scenario is rescheduled like a card.

How it works in code (M4):
- The diagram is part of the per-chunk generate call (`prompts/generate.md` v2). Its spec also names 1–2 key nodes with 3 wrong labels each (`quiz`). Verify checks it with the other items; if it passes, code turns each quiz node into a `diagram_q` card (options shuffled deterministically, answer checked by the server). The diagram itself is shown under the lesson and is not a card.
- The frontend draws diagrams with a small built-in layered SVG layout (≤ 3 boxes per row for phone width), not Mermaid or React Flow.
- Incidents (`prompts/incident.md`, `prompts/incident_verify.md`) run once per chapter after the job's chunks, on the chapter's enabled sections joined and trimmed to `incidents.max_input_tokens` (default 24k). Chapters under `incidents.min_chapter_tokens` (default 1,500) get none. The schema rejects loops, unreachable steps, depth > 4 and steps without exactly one best choice before verify sees it. `fix` gets one regeneration and one more verify.
- An incident becomes a card when every lesson in its chapter has been opened (it is appended to the queue of the lesson that completes the chapter). The roadmap can play it earlier, which also makes it a card.
- Scoring is done by the server from the choices sent: the best path first try = Good; finishing on a best ending after any wrong turn (a recovery step, or "Try again" after a bad ending) = Hard; giving up or finishing on a bad ending = Again.

## Job runner
No Redis or Celery in v1: an asyncio worker inside the API process reads a `jobs` table (status, progress, error) and survives restarts by resuming `pending` chunks. The UI polls progress every 2 s. See ADR-0003. Chunks run `jobs.concurrency` at a time in a TaskGroup; before each chunk its expected cost is reserved against the job's cap, and a chunk that would cross the cap stops the job (`stopped`, with the reason). `POST /api/jobs/{id}/stop` stops after the chunks in flight.
