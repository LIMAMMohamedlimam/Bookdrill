# 01 — Product brief

## Problem
Dense books like *Designing Data-Intensive Applications* are read once and mostly forgotten. Apps like Devmaxx package the daily-lesson format, but only for their own curriculum, behind a subscription, with no control over sources or models.

## Product
A single-user, self-hosted web app, installable as a PWA on Android. Upload a book once; the app splits it by chapter, generates a learning path, and serves a short daily session that resurfaces what you got wrong.

## Goals for v1
- Go from book file to a usable first lesson in under 15 minutes of processing.
- Swap LLM providers (cloud or local) by changing config only, with no code changes.
- Every generated question is traceable to the source passage it came from.
- Daily review works on a phone.

## Non-goals for v1
- Multi-user accounts, sharing or publishing generated content.
- Scanned or image-only PDFs (OCR).
- Native Android app or Play Store release.

## User
The only user is you: an engineer learning from technical books, reviewing on your phone in short sessions and setting things up on your laptop.

## Core user stories
1. I upload a PDF or EPUB and see its chapters detected, so I can fix the split before generating anything.
2. I pick which chapters to generate, see an estimated cost first, then watch progress.
3. Each day I open the app and get one session: due reviews first, then one new lesson, following the book's order.
4. I can also open any lesson directly from the book's table of contents, out of order.
5. A lesson is a short read (300–500 words), then 3–5 questions with explanations and a link to the source passage.
6. Questions I miss come back sooner; ones I know come back later.
7. I can flag a bad question; flagged items are hidden and can be regenerated.
8. I can switch the model used for generation (e.g. a cheap model for drafts, a strong one for checking) in a config file.

## v1 scope
| Priority | Feature |
|---|---|
| Must | PDF (text layer) and EPUB ingestion with chapter/section detection |
| Must | Editable table of contents before generation |
| Must | Generation per section: lesson, multiple-choice questions, flashcards |
| Must | Grounding check that rejects items not supported by the source |
| Must | Provider-agnostic LLM layer with config-based routing |
| Must | Daily session with FSRS scheduling |
| Must | Mobile-friendly PWA, works on Android Chrome |
| Must | Flag / regenerate an item |
| Must | Interactive diagrams per section (tap-to-reveal nodes, fill-the-missing-box questions) |
| Must | Incident simulations per chapter: branching on-call scenarios built from the chapter's concepts |
| Should | Placement quiz per chapter to skip known material |
| Should | Cost estimate before generation and running cost log |
| Should | Free-text "explain why" questions graded by the LLM |
| Should | Streak and simple stats (due today, retention %) |
| Won't (v1) | OCR, multi-user auth, sharing, native app |

## Success metrics
v1 is done when DDIA is fully ingested and you use it daily for two weeks without editing code.

| Metric | Target |
|---|---|
| Chapter detection accuracy (DDIA) | ≥ 95% of sections correct before manual edits |
| Items passing grounding check | ≥ 85% on first generation |
| Items you flag as wrong | < 5% of items seen |
| Full-book generation cost | < $7 with a cheap generate model and a mid-tier verify model |
| Daily session load time on phone | < 2 s |
| Provider switch | Change `config.yaml`, restart, generation works; tested on 3 providers |
| Usage | 14 of 14 days with a completed session |

## Acceptance criteria (v1)
- [ ] Upload DDIA EPUB → TOC shown → generate chapter 5 → lesson and quiz playable on phone.
- [ ] Same pipeline runs with OpenAI, Anthropic and a local Ollama model, with config changes only.
- [ ] Every question shows a "source" link that opens the exact passage.
- [ ] Re-running generation on an unchanged section makes zero LLM calls (cache hit).
- [ ] A wrong answer reschedules the card within 1 day; a correct "easy" answer pushes it out several days.

## Originality rules
- Devmaxx is a reference for the format only. Don't copy its curriculum, text, questions, UI, art or branding.
- Generated content paraphrases the book: at most one short quote (≤ 25 words) per item.

## Glossary
- **Section:** a node in the book's TOC (chapter or sub-section) after your edits.
- **Chunk:** one generation unit, 1,500–4,000 tokens, cut from a section.
- **Item:** one generated thing: lesson, mcq, flashcard, open ("explain why"), diagram or incident.
- **Card:** an item's FSRS scheduling state.
- **Role:** what an LLM call is for (`generate`, `verify`, `grade`); config maps each to a provider and model.
