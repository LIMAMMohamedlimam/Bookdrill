import { useState } from "react";
import { api, json } from "../api/client";
import type { Item } from "../api/types";
import { Button, Card, ErrorNote, Spinner } from "../components/ui";
import { useLoad } from "../useLoad";

type Chapter = { chapter_id: number; title: string; lessons_left: number; questions: number };
type Quiz = { chapter_id: number; title: string; questions: Item[] };
type Result = { correct: number; total: number; skipped_lessons: number[] };

// #/placement/<bookId>: pick a chapter, answer a few questions, skip lessons you already know.
export function Placement({ bookId }: { bookId: number }) {
  const chapters = useLoad(() => api<Chapter[]>(`/books/${bookId}/placement`), `pl-${bookId}`);
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function start(chapterId: number) {
    setError(null);
    try {
      setQuiz(await api<Quiz>(`/chapters/${chapterId}/placement`));
      setAnswers({});
      setResult(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function submit() {
    if (!quiz) return;
    try {
      const body = {
        answers: Object.entries(answers).map(([id, a]) => ({
          item_id: Number(id),
          answer: String(a),
        })),
      };
      setResult(
        await api<Result>(`/chapters/${quiz.chapter_id}/placement`, {
          method: "POST",
          ...json(body),
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const back = (
    <a href={`#/book/${bookId}`} className="text-sm text-brand">
      ← Back to the book
    </a>
  );

  if (result && quiz) {
    return (
      <section className="space-y-4">
        {back}
        <Card className="space-y-2" data-testid="placement-result">
          <p className="text-lg font-medium">
            {result.correct} of {result.total} right
          </p>
          <p>
            {result.skipped_lessons.length
              ? `${result.skipped_lessons.length} lesson(s) in ${quiz.title} will be skipped. You can still open them from the roadmap.`
              : "Nothing skipped: the daily lessons will cover this chapter."}
          </p>
        </Card>
      </section>
    );
  }

  if (quiz) {
    const options = (q: Item) => (q.payload.options as string[]) ?? [];
    return (
      <section className="space-y-4">
        {back}
        <h1 className="text-2xl font-semibold">Placement: {quiz.title}</h1>
        <p className="text-sm text-muted">
          Answer what you can. Lessons whose questions you all get right are skipped.
        </p>
        {quiz.questions.map((q, n) => (
          <Card key={q.id} className="space-y-2">
            <p className="font-medium">
              {n + 1}. {String(q.payload.question ?? "")}
            </p>
            {options(q).map((opt, i) => (
              <label
                key={i}
                className="flex min-h-11 items-center gap-2 rounded-xl border border-line px-3"
              >
                <input
                  type="radio"
                  name={`q${q.id}`}
                  checked={answers[q.id] === i}
                  onChange={() => setAnswers({ ...answers, [q.id]: i })}
                  className="size-5 shrink-0 accent-brand"
                />
                <span className="py-2">{opt}</span>
              </label>
            ))}
          </Card>
        ))}
        <ErrorNote message={error} />
        <Button onClick={() => void submit()}>See what I can skip</Button>
      </section>
    );
  }

  return (
    <section className="space-y-4">
      {back}
      <h1 className="text-2xl font-semibold">Skip what you know</h1>
      <ErrorNote message={error ?? chapters.error} />
      {!chapters.data && !chapters.error && <Spinner label="Loading chapters…" />}
      {chapters.data?.length === 0 && (
        <Card>No chapters with unopened lessons. Generate a chapter first.</Card>
      )}
      <ul className="space-y-2" data-testid="placement-chapters">
        {chapters.data?.map((c) => (
          <li key={c.chapter_id}>
            <button
              onClick={() => void start(c.chapter_id)}
              className="min-h-12 w-full rounded-2xl border border-line bg-card px-4 py-3 text-left"
            >
              <span className="block font-medium">{c.title}</span>
              <span className="block text-sm text-muted">
                {c.questions} questions · {c.lessons_left} lessons you could skip
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
