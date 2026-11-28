import { useState } from "react";
import { api } from "../api/client";
import type { Lesson, OpenLesson, QueueItem } from "../api/types";
import { LessonReader } from "../components/LessonReader";
import { QueueRunner } from "../components/QueueRunner";
import { Button, Card, ErrorNote, Spinner } from "../components/ui";
import { useLoad } from "../useLoad";

// A lesson opened from the roadmap, in any order.
export function LessonScreen({ id }: { id: number }) {
  const { data: lesson, error } = useLoad(() => api<Lesson>(`/lessons/${id}`), `lesson-${id}`);
  const [queue, setQueue] = useState<QueueItem[] | null>(null);
  const [done, setDone] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  async function practice() {
    try {
      const opened = await api<OpenLesson>(`/lessons/${id}/open`, { method: "POST" });
      if (opened.queue.length) setQueue(opened.queue);
      else setDone(true);
    } catch (e) {
      setActionError((e as Error).message);
    }
  }

  if (!lesson)
    return error ? <ErrorNote message={error} /> : <Spinner label="Loading the lesson…" />;

  return (
    <section className="space-y-4">
      <a href={`#/book/${lesson.book_id}`} className="text-sm text-brand">
        ← {lesson.book_title}
      </a>
      <ErrorNote message={actionError} />
      {done ? (
        <Card className="space-y-2" data-testid="lesson-done">
          <p className="font-medium">Questions done.</p>
          <p className="text-sm text-muted">They'll come back in your daily reviews.</p>
          <a className="text-brand" href={`#/book/${lesson.book_id}`}>
            Back to the book
          </a>
        </Card>
      ) : queue ? (
        <QueueRunner queue={queue} onDone={() => setDone(true)} />
      ) : (
        <>
          <LessonReader lesson={lesson} />
          <Button onClick={() => void practice()}>
            {lesson.opened_at
              ? "Practice due questions"
              : `Practice ${lesson.question_count} questions`}
          </Button>
        </>
      )}
    </section>
  );
}
