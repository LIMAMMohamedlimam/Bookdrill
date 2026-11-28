# 06 — Learning loop and frontend

## Daily session logic
1. All due cards first, capped at 20 (oldest due first).
2. Then one new lesson in book order (or the next unskipped one after a placement quiz), followed by its questions. Lessons you already opened out of order are skipped.
3. After answering, you rate Again / Hard / Good / Easy; a wrong MCQ answer is forced to Again.
4. Scheduling uses FSRS via the `fsrs` Python package with default parameters; per-user optimisation is a v2 item once ~500 reviews exist.

How it works in code (M3):
- A lesson's questions get cards only when the lesson is opened (`POST /api/lessons/{id}/open`), all due at once, so they follow the lesson in the same session and never show up before it.
- "Today" is the client's local day: the app sends its local midnight as `day_start`. `session.new_lessons_per_day` (default 1) new lessons are offered per day; "Learn another lesson" asks for one more (`extra=true`).
- The server grades MCQs from the stored `correct_index`; a wrong answer is always Again. A right one is rated Hard/Good/Easy.
- A card answered Again comes back once at the end of the current session; everything else waits for its due date.
- Reviews carry a `client_id`; the same id twice is stored once (offline sync, M5). A `reviewed_at` up to 7 days old is kept, otherwise the review is dated now.

**Roadmap and free access.** The Book screen shows the roadmap in book order, with each lesson marked new, seen or skipped. Tap any lesson to open it out of order; its questions get cards and enter FSRS like any other.

Incident scenarios score as Good (best path first try) or Hard (recovered after a wrong turn) and are rescheduled like cards. Each hidden-node diagram question is a normal card.

## Frontend
- React + Vite + Tailwind, built as a PWA (manifest + service worker) so you can "Add to home screen" on Android.
- Screens: Library · Book (roadmap, open any lesson, TOC editor, generate, progress) · Today (session) · Lesson · Quiz card · Diagram · Incident · Stats · Settings (providers health, costs).
- The service worker caches today's session so a review works offline on the train; answers sync when back online.
  How (M5): the app also keeps the last Today response in localStorage; offline it shows those due reviews with an "Offline" note (a new lesson needs a connection, because opening it creates its cards). Answers given offline wait in localStorage with their `client_id` and are sent in order when the browser reports it is back online; a banner shows how many are waiting. In production builds the service worker serves `session/today`, lessons, items, sources and the roadmap network-first with a cached fallback.
- Every card has a Flag button (hidden at once, optionally regenerated in the background). Explain-why answers get "Check my answer" (LLM grading with feedback; its rating is pre-selected and you can override it, or rate yourself if grading is unavailable).
- Placement quiz (Book → "take a placement quiz"): one existing MCQ per unopened lesson of a chapter (up to 8); lessons whose questions you all get right are skipped by Today and marked "skipped" in the roadmap, where they can still be opened.
- Screens added in M5: Stats (streak, due, 30-day retention, lessons, flag rate against the < 5% target, first-pass verify rate against ≥ 85%, spend) and Placement.
- Lesson text rendered as Markdown (a small built-in renderer: headings, lists, code, bold/italic; never raw HTML); every item has a "Source" button showing the original passage with the quote highlighted.
- Open ("explain why") questions are self-rated against the model answer and key points until LLM grading arrives in M5.

## Phone budgets
- Daily session load: < 2 s on a phone (cold start over home Wi-Fi or Tailscale).
- Tap targets ≥ 44 px; one-thumb reachable answer buttons; no horizontal scroll at 360 px width.
- Respect `prefers-reduced-motion` and `prefers-color-scheme`.
