import { useRef, useState } from "react";
import { api } from "../api/client";
import type { Book, BookSummary } from "../api/types";
import { Button, Card, ErrorNote, Spinner } from "../components/ui";
import { go } from "../router";
import { useLoad } from "../useLoad";

export function Library() {
  const { data: books, error, reload } = useLoad(() => api<BookSummary[]>("/books"), "books");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  async function onFile(file: File) {
    setUploading(true);
    setUploadError(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api<{ book: Book; created: boolean }>("/books", {
        method: "POST",
        body: form,
      });
      go(`book/${res.book.id}`);
    } catch (e) {
      setUploadError((e as Error).message);
      void reload();
    } finally {
      setUploading(false);
    }
  }

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Library</h1>
        <Button onClick={() => input.current?.click()} disabled={uploading}>
          {uploading ? "Reading the book…" : "Upload a book"}
        </Button>
        <input
          ref={input}
          type="file"
          accept=".pdf,.epub,application/pdf,application/epub+zip"
          className="hidden"
          data-testid="upload-input"
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) void onFile(file);
          }}
        />
      </div>
      <ErrorNote message={uploadError ?? error} />
      {!books && !error && <Spinner label="Loading your books…" />}
      {books?.length === 0 && (
        <Card>
          <p className="font-medium">No books yet.</p>
          <p className="mt-1 text-sm text-muted">
            Upload a PDF (with a text layer) or an EPUB you own. You can fix the chapter split
            before anything is generated.
          </p>
        </Card>
      )}
      <ul className="space-y-3">
        {books?.map((b) => (
          <li key={b.id}>
            <a href={`#/book/${b.id}`} className="block">
              <Card>
                <p className="font-medium">{b.title}</p>
                <p className="text-sm text-muted">
                  {b.author ?? "Unknown author"} · {b.format.toUpperCase()}
                </p>
                <p className="mt-2 text-sm text-muted">
                  {b.generated_count} of {b.enabled_count} sections generated
                </p>
              </Card>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
