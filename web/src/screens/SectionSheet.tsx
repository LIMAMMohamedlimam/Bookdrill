import { useState } from "react";
import { api } from "../api/client";
import type { Section, SectionDetail } from "../api/types";
import { Button, ErrorNote, Sheet, Spinner } from "../components/ui";
import { useLoad } from "../useLoad";

// Paragraph start offsets in a section's text (paragraphs are separated by blank lines).
export function paragraphStarts(text: string): number[] {
  const starts: number[] = [];
  const re = /(^|\n\n)(?=\S)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    starts.push(m.index + m[1]!.length);
    if (re.lastIndex === m.index) re.lastIndex++;
  }
  return starts;
}

export function SectionSheet({
  section,
  isLast,
  onPatch,
  onClose,
}: {
  section: Section;
  isLast: boolean;
  onPatch: (body: Record<string, unknown>) => Promise<boolean>;
  onClose: () => void;
}) {
  const { data, error } = useLoad(
    () => api<SectionDetail>(`/sections/${section.id}`),
    `section-${section.id}`,
  );
  const [title, setTitle] = useState(section.title);
  const [busy, setBusy] = useState(false);

  const run = async (body: Record<string, unknown>) => {
    setBusy(true);
    await onPatch(body);
    setBusy(false);
  };

  const starts = data ? paragraphStarts(data.text) : [];

  return (
    <Sheet title="Edit section" onClose={onClose}>
      <div className="space-y-4">
        <label className="block text-sm">
          <span className="text-muted">Title</span>
          <div className="mt-1 flex gap-2">
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="min-h-11 flex-1 rounded-xl border border-line bg-card px-3"
            />
            <Button
              disabled={busy || !title.trim() || title === section.title}
              onClick={() => void run({ title })}
            >
              Rename
            </Button>
          </div>
        </label>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => void run({ enabled: !section.enabled })}
          >
            {section.enabled ? "Turn off" : "Turn on"}
          </Button>
          <Button
            variant="secondary"
            disabled={busy || isLast}
            onClick={() => void run({ action: "merge_next" })}
          >
            Merge with next
          </Button>
        </div>

        <ErrorNote message={error} />
        {!data && !error && <Spinner label="Loading text…" />}
        {data && (
          <div className="space-y-2">
            <p className="text-sm text-muted">
              To split, tap "Split here" above the paragraph that should start the new section.
            </p>
            {starts.map((start, i) => {
              const end = starts[i + 1] ?? data.text.length;
              const para = data.text.slice(start, end).trim();
              return (
                <div key={start} className="rounded-xl border border-line bg-card p-3">
                  {i > 0 && (
                    <Button
                      variant="ghost"
                      className="-mt-2 mb-1 px-0"
                      disabled={busy}
                      onClick={() => void run({ action: "split", split_at: start })}
                    >
                      Split here
                    </Button>
                  )}
                  <p className="line-clamp-4 text-sm">{para}</p>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </Sheet>
  );
}
