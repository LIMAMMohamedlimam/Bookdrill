import { useState } from "react";
import type { Lesson } from "../api/types";
import { Markdown } from "./Markdown";
import { SourceSheet } from "./SourceSheet";
import { Card } from "./ui";

export function LessonReader({ lesson }: { lesson: Lesson }) {
  const [showSource, setShowSource] = useState(false);
  return (
    <Card className="space-y-3" data-testid="lesson">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs text-muted">
            {lesson.book_title} · {lesson.section_title}
          </p>
          <h2 className="mt-1 text-xl font-semibold">{lesson.title}</h2>
        </div>
        <button className="min-h-9 shrink-0 text-sm text-brand" onClick={() => setShowSource(true)}>
          Source
        </button>
      </div>
      <Markdown source={lesson.body} />
      {showSource && <SourceSheet itemId={lesson.id} onClose={() => setShowSource(false)} />}
    </Card>
  );
}
