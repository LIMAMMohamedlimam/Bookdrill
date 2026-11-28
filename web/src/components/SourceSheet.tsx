import { useEffect, useRef } from "react";
import { api } from "../api/client";
import type { Source } from "../api/types";
import { useLoad } from "../useLoad";
import { ErrorNote, Sheet, Spinner } from "./ui";

const CONTEXT_CHARS = 1200; // text shown before and after the highlighted passage

export function SourceSheet({ itemId, onClose }: { itemId: number; onClose: () => void }) {
  const { data, error } = useLoad(() => api<Source>(`/items/${itemId}/source`), `src-${itemId}`);
  const mark = useRef<HTMLElement>(null);

  useEffect(() => {
    mark.current?.scrollIntoView({ block: "center" });
  }, [data]);

  let body = null;
  if (data) {
    const from = Math.max(0, data.start - CONTEXT_CHARS);
    const to = Math.min(data.text.length, data.end + CONTEXT_CHARS);
    const whole = data.start === 0 && data.end >= data.text.length - 1;
    body = (
      <div className="space-y-2">
        <p className="text-sm text-muted">
          {data.book_title} · {data.section_title}
          {data.ref ? ` · ${data.ref}` : ""}
        </p>
        <p className="whitespace-pre-wrap text-sm leading-relaxed" data-testid="source-text">
          {from > 0 && "… "}
          {data.text.slice(from, data.start)}
          {whole ? (
            data.text.slice(data.start, data.end)
          ) : (
            <mark ref={mark} className="rounded bg-accent/40 px-0.5 text-ink">
              {data.text.slice(data.start, data.end)}
            </mark>
          )}
          {data.text.slice(data.end, to)}
          {to < data.text.length && " …"}
        </p>
      </div>
    );
  }

  return (
    <Sheet title="Source" onClose={onClose}>
      <ErrorNote message={error} />
      {!data && !error && <Spinner label="Loading the passage…" />}
      {body}
    </Sheet>
  );
}
