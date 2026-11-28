# 06 — Learning loop and frontend

## Daily session logic
1. All due cards first, capped at 20 (oldest due first).
2. Then one new lesson in book order (or the next unskipped one after a placement quiz), followed by its questions. Lessons you already opened out of order are skipped.
3. After answering, you rate Again / Hard / Good / Easy; a wrong MCQ answer is forced to Again.
4. Scheduling uses FSRS via the `fsrs` Python package with default parameters; per-user optimisation is a v2 item once ~500 reviews exist.

**Roadmap and free access.** The Book screen shows the roadmap in book order, with each lesson marked new, seen or skipped. Tap any lesson to open it out of order; its questions get cards and enter FSRS like any other.

Incident scenarios score as Good (best path first try) or Hard (recovered after a wrong turn) and are rescheduled like cards. Each hidden-node diagram question is a normal card.

## Frontend
- React + Vite + Tailwind, built as a PWA (manifest + service worker) so you can "Add to home screen" on Android.
- Screens: Library · Book (roadmap, open any lesson, TOC editor, generate, progress) · Today (session) · Lesson · Quiz card · Diagram · Incident · Stats · Settings (providers health, costs).
- The service worker caches today's session so a review works offline on the train; answers sync when back online.
- Lesson text rendered as Markdown; every item has a "Source" button showing the original passage.

## Phone budgets
- Daily session load: < 2 s on a phone (cold start over home Wi-Fi or Tailscale).
- Tap targets ≥ 44 px; one-thumb reachable answer buttons; no horizontal scroll at 360 px width.
- Respect `prefers-reduced-motion` and `prefers-color-scheme`.
