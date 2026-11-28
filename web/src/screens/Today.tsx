import { useState } from "react";
import { api } from "../api/client";
import type { Lesson, OpenLesson, QueueItem, Today as TodayT } from "../api/types";
import { LessonReader } from "../components/LessonReader";
import { QueueRunner } from "../components/QueueRunner";
import { Button, Card, ErrorNote, Spinner } from "../components/ui";
import { isOffline, loadToday, saveToday } from "../offline";
import { useLoad } from "../useLoad";

type Phase =
  | { name: "overview" }
  | { name: "reviews" }
  | { name: "lesson"; lesson: Lesson }
  | { name: "questions"; queue: QueueItem[] }
  | { name: "done" };

export function localDayStart(now = new Date()): string {
  const d = new Date(now);
  d.setHours(0, 0, 0, 0);
  return d.toISOString();
}

export function Today() {
  const dayStart = localDayStart();
  const [extra, setExtra] = useState(false);
  const [phase, setPhase] = useState<Phase>({ name: "overview" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const { data, error: loadError } = useLoad(async () => {
    try {
      const fresh = await api<TodayT>(
        `/session/today?day_start=${encodeURIComponent(dayStart)}&extra=${extra}`,
      );
      saveToday(dayStart, fresh);
      setSavedAt(null);
      return fresh;
    } catch (e) {
      const saved = isOffline(e) ? loadToday<TodayT>(dayStart) : null;
      if (!saved) throw e;
      setSavedAt(saved.savedAt);
      return { ...saved.data, new_lesson: null }; // new lessons need a connection
    }
  }, `today-${dayStart}-${extra}`);

  async function startLesson() {
    if (!data?.new_lesson) return setPhase({ name: "done" });
    setBusy(true);
    try {
      setPhase({ name: "lesson", lesson: await api<Lesson>(`/lessons/${data.new_lesson.id}`) });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function startQuestions(lesson: Lesson) {
    setBusy(true);
    try {
      const opened = await api<OpenLesson>(`/lessons/${lesson.id}/open`, { method: "POST" });
      setPhase(opened.queue.length ? { name: "questions", queue: opened.queue } : { name: "done" });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!data)
    return loadError ? <ErrorNote message={loadError} /> : <Spinner label="Loading today…" />;

  const header = (
    <div>
      <h1 className="text-2xl font-semibold">Today</h1>
      <p className="text-sm text-muted">
        {data.due_total} due · {data.reviewed_today} reviewed today
      </p>
    </div>
  );

  let body;
  if (phase.name === "overview") {
    const nothing = data.due.length === 0 && !data.new_lesson;
    body = nothing ? (
      <Card data-testid="today-empty">
        {data.lessons_left === 0 && data.opened_today === 0 ? (
          <p>
            Nothing to study yet. Upload a book in{" "}
            <a className="text-brand underline" href="#/library">
              Library
            </a>{" "}
            and generate a chapter.
          </p>
        ) : (
          <p>All done for today. Come back tomorrow.</p>
        )}
        {data.lessons_left > 0 && (
          <Button className="mt-3" variant="secondary" onClick={() => setExtra(true)}>
            Learn another lesson
          </Button>
        )}
      </Card>
    ) : (
      <Card className="space-y-3" data-testid="today-plan">
        {data.due.length > 0 && <p>{data.due.length} reviews first</p>}
        {data.new_lesson && (
          <p>
            {data.due.length ? "Then a new lesson: " : "New lesson: "}
            <span className="font-medium">{data.new_lesson.title}</span>
            <span className="block text-sm text-muted">
              {data.new_lesson.book_title} · {data.new_lesson.section_title} ·{" "}
              {data.new_lesson.question_count} questions
            </span>
          </p>
        )}
        <Button
          disabled={busy}
          onClick={() => (data.due.length ? setPhase({ name: "reviews" }) : void startLesson())}
        >
          Start
        </Button>
      </Card>
    );
  } else if (phase.name === "reviews") {
    body = <QueueRunner queue={data.due} onDone={() => void startLesson()} />;
  } else if (phase.name === "lesson") {
    body = (
      <div className="space-y-3">
        <LessonReader lesson={phase.lesson} />
        <Button disabled={busy} onClick={() => void startQuestions(phase.lesson)}>
          Start questions
        </Button>
      </div>
    );
  } else if (phase.name === "questions") {
    body = <QueueRunner queue={phase.queue} onDone={() => setPhase({ name: "done" })} />;
  } else {
    body = (
      <Card className="space-y-3" data-testid="today-done">
        <p className="text-lg font-medium">Session done.</p>
        <p className="text-sm text-muted">Missed cards come back sooner; known ones later.</p>
        {data.lessons_left > 0 && (
          <Button
            variant="secondary"
            onClick={() => {
              setExtra(true);
              setPhase({ name: "overview" });
            }}
          >
            Learn another lesson
          </Button>
        )}
      </Card>
    );
  }

  return (
    <section className="space-y-4">
      {header}
      {savedAt && (
        <p className="rounded-xl border border-accent px-3 py-2 text-sm" data-testid="offline-note">
          Offline: showing the reviews saved at{" "}
          {new Date(savedAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}.
          Answers are sent when you're back online.
        </p>
      )}
      <ErrorNote message={error} />
      {body}
    </section>
  );
}
