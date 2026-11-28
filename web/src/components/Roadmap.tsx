import { api } from "../api/client";
import type { RoadmapSection } from "../api/types";
import { useLoad } from "../useLoad";
import { Badge, ErrorNote } from "./ui";

// Lessons in book order; tap any one to open it out of order.
export function Roadmap({ bookId, version }: { bookId: number; version: number }) {
  const { data, error } = useLoad(
    () => api<RoadmapSection[]>(`/books/${bookId}/roadmap`),
    `roadmap-${bookId}-${version}`,
  );
  if (error) return <ErrorNote message={error} />;
  if (!data || data.length === 0) return null;

  return (
    <div className="space-y-2">
      <h2 className="font-semibold">Roadmap</h2>
      <ol
        className="divide-y divide-line rounded-2xl border border-line bg-card"
        data-testid="roadmap"
      >
        {data.flatMap((s) =>
          s.lessons.map((l, i) => (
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
            </li>
          )),
        )}
      </ol>
    </div>
  );
}
