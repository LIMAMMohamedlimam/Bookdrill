import { useCallback, useState } from "react";
import { api, json } from "../api/client";
import type { Book as BookT, Section } from "../api/types";
import { GeneratePanel } from "../components/GeneratePanel";
import { Roadmap } from "../components/Roadmap";
import { Badge, Button, Card, ErrorNote, Spinner, formatTokens } from "../components/ui";
import { go } from "../router";
import { useLoad } from "../useLoad";
import { SectionSheet } from "./SectionSheet";

export function Book({ id }: { id: number }) {
  const {
    data: book,
    setData,
    error,
    reload,
  } = useLoad(() => api<BookT>(`/books/${id}`), `book-${id}`);
  const [open, setOpen] = useState<Section | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function patch(section: Section, body: Record<string, unknown>) {
    setActionError(null);
    try {
      setData(await api<BookT>(`/sections/${section.id}`, { method: "PATCH", ...json(body) }));
      return true;
    } catch (e) {
      setActionError((e as Error).message);
      return false;
    }
  }

  async function remove() {
    if (!book || !window.confirm(`Delete "${book.title}" and everything generated from it?`))
      return;
    await api(`/books/${book.id}`, { method: "DELETE" });
    go("library");
  }

  const onFinished = useCallback(() => reload(), [reload]);

  if (!book) return error ? <ErrorNote message={error} /> : <Spinner label="Loading the book…" />;

  const enabled = book.sections.filter((s) => s.enabled);
  const enabledTokens = enabled.reduce((n, s) => n + s.token_count, 0);

  return (
    <section className="space-y-4">
      <div>
        <a href="#/library" className="text-sm text-brand">
          ← Library
        </a>
        <h1 className="mt-1 text-2xl font-semibold">{book.title}</h1>
        <p className="text-sm text-muted">{book.author ?? "Unknown author"}</p>
      </div>

      <Card>
        <p className="text-sm text-muted">
          {enabled.length} of {book.sections.length} sections on · {formatTokens(enabledTokens)}
        </p>
        <p className="mt-1 text-sm text-muted">
          Check the chapter split before generating: rename, turn off, merge or split sections.
        </p>
      </Card>

      <GeneratePanel bookId={book.id} activeJobId={book.active_job_id} onFinished={onFinished} />

      <Roadmap bookId={book.id} version={book.generated_count} />

      {book.generated_count > 0 && (
        <a href={`#/placement/${book.id}`} className="block text-sm text-brand">
          Already know some of this? Take a placement quiz to skip lessons.
        </a>
      )}

      <ErrorNote message={actionError} />

      <details open={book.generated_count === 0} className="space-y-2">
        <summary className="min-h-11 cursor-pointer py-2 font-semibold">Table of contents</summary>
        <ul
          className="divide-y divide-line rounded-2xl border border-line bg-card"
          data-testid="toc"
        >
          {book.sections.map((s) => (
            <li
              key={s.id}
              className="flex items-center gap-2 py-1 pr-2"
              style={{ paddingLeft: 8 + s.level * 16 }}
            >
              <input
                type="checkbox"
                aria-label={`Include ${s.title}`}
                checked={s.enabled}
                onChange={(e) => void patch(s, { enabled: e.target.checked })}
                className="size-5 shrink-0 accent-brand"
              />
              <button
                className={`min-h-11 flex-1 text-left ${s.enabled ? "" : "text-muted line-through"} ${s.level === 0 ? "font-medium" : ""}`}
                onClick={() => setOpen(s)}
              >
                {s.title}
              </button>
              <span className="flex shrink-0 gap-1">
                {s.lesson_count > 0 && <Badge tone="good">ready</Badge>}
                {s.enabled && s.too_short && <Badge tone="accent">short</Badge>}
                <Badge>{formatTokens(s.token_count)}</Badge>
              </span>
            </li>
          ))}
        </ul>
      </details>

      <Button variant="danger" onClick={() => void remove()}>
        Delete book
      </Button>

      {open && (
        <SectionSheet
          section={open}
          isLast={open.id === book.sections.at(-1)?.id}
          onPatch={async (body) => {
            const ok = await patch(open, body);
            if (ok) setOpen(null);
            return ok;
          }}
          onClose={() => {
            setOpen(null);
            reload();
          }}
        />
      )}
    </section>
  );
}
