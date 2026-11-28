import type { ReactNode } from "react";
import { api } from "../api/client";
import type { RoadmapSection } from "../api/types";
import { useLoad } from "../useLoad";
import { Badge, ErrorNote } from "./ui";

type Incident = RoadmapSection["incidents"][number];

const incidentLabel = { locked: "after the chapter", ready: "ready", played: "played" };

// Lessons in book order; tap any one to open it out of order. A chapter's incidents
// come after its last lesson.
export function Roadmap({ bookId, version }: { bookId: number; version: number }) {
  const { data, error } = useLoad(
    () => api<RoadmapSection[]>(`/books/${bookId}/roadmap`),
    `roadmap-${bookId}-${version}`,
  );
  if (error) return <ErrorNote message={error} />;
  if (!data || data.length === 0) return null;

  const rows: ReactNode[] = [];
  const pending: { level: number; chapter: string; incidents: Incident[] }[] = [];
  const flush = (untilLevel: number) => {
    while (pending.length && pending.at(-1)!.level >= untilLevel) {
      const p = pending.pop()!;
      for (const inc of p.incidents) {
        rows.push(
          <li key={`i${inc.id}`}>
            <a
              href={`#/incident/${inc.id}`}
              className="flex min-h-12 items-center gap-2 bg-bad/5 px-3 py-2"
            >
              <span className="flex-1">
                <span className="block">Incident: {inc.title}</span>
                <span className="block text-xs text-muted">{p.chapter}</span>
              </span>
              <Badge tone={inc.status === "played" ? "good" : "muted"}>
                {incidentLabel[inc.status]}
              </Badge>
            </a>
          </li>,
        );
      }
    }
  };

  for (const s of data) {
    flush(s.level);
    s.lessons.forEach((l, i) =>
      rows.push(
        <li key={l.id}>
          <a href={`#/lesson/${l.id}`} className="flex min-h-12 items-center gap-2 px-3 py-2">
            <span className="flex-1">
              <span className="block">{l.title}</span>
              <span className="block text-xs text-muted">
                {s.title}
                {s.lessons.length > 1 ? ` · part ${i + 1}` : ""}
              </span>
            </span>
            {l.due > 0 && <Badge tone="accent">{l.due} due</Badge>}
            <Badge tone={l.status === "seen" ? "good" : "muted"}>{l.status}</Badge>
          </a>
        </li>,
      ),
    );
    if (s.incidents.length)
      pending.push({ level: s.level, chapter: s.title, incidents: s.incidents });
  }
  flush(-1);

  return (
    <div className="space-y-2">
      <h2 className="font-semibold">Roadmap</h2>
      <ol
        className="divide-y divide-line rounded-2xl border border-line bg-card"
        data-testid="roadmap"
      >
        {rows}
      </ol>
    </div>
  );
}
