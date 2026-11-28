import { useState } from "react";
import { api, json } from "../api/client";
import type { QueueItem, ReviewResult } from "../api/types";
import { DiagramView } from "./DiagramView";
import { FlagSheet } from "./FlagSheet";
import type { Diagram } from "./diagramLayout";
import { IncidentPlayer, type Scenario } from "./IncidentPlayer";
import { SourceSheet } from "./SourceSheet";
import { Button, Card, ErrorNote } from "./ui";

export const RATINGS = [
  { value: 1, label: "Again" },
  { value: 2, label: "Hard" },
  { value: 3, label: "Good" },
  { value: 4, label: "Easy" },
] as const;

export function newClientId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
}

export type ReviewBody = {
  card_id: number;
  rating?: number;
  answer?: string;
  duration_ms: number;
  client_id: string;
  reviewed_at: string;
};

export type Submit = (body: ReviewBody) => Promise<ReviewResult | null>;

export const submitOnline: Submit = (body) =>
  api<ReviewResult>("/reviews", { method: "POST", ...json(body) });

const str = (v: unknown) => (typeof v === "string" ? v : "");

type Grade = {
  verdict: "correct" | "partial" | "wrong";
  feedback: string;
  missing: string[];
  suggested_rating: number;
};

function RatingRow({
  onRate,
  disabled,
  only,
  suggested = 3,
}: {
  onRate: (r: number) => void;
  disabled: boolean;
  only?: number[];
  suggested?: number;
}) {
  return (
    <div className="grid grid-cols-4 gap-2" role="group" aria-label="How well did you know it?">
      {RATINGS.filter((r) => !only || only.includes(r.value)).map((r) => (
        <Button
          key={r.value}
          variant={r.value === suggested ? "primary" : "secondary"}
          disabled={disabled}
          onClick={() => onRate(r.value)}
          className="px-1"
        >
          {r.label}
        </Button>
      ))}
    </div>
  );
}

export function CardView({
  entry,
  onReviewed,
  submit = submitOnline,
}: {
  entry: QueueItem;
  onReviewed: (result: ReviewResult | null) => void;
  submit?: Submit;
}) {
  const { item } = entry;
  const p = item.payload;
  const [started] = useState(() => Date.now());
  const [picked, setPicked] = useState<number | null>(null);
  const [revealed, setRevealed] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSource, setShowSource] = useState(false);
  const [showFlag, setShowFlag] = useState(false);
  const [grade, setGrade] = useState<Grade | null>(null);
  const [gradeNote, setGradeNote] = useState<string | null>(null);

  async function checkAnswer() {
    setBusy(true);
    try {
      setGrade(
        await api<Grade>(`/items/${item.id}/grade`, { method: "POST", ...json({ answer: text }) }),
      );
    } catch (e) {
      setGradeNote((e as Error).message || "Grading isn't available. Rate yourself.");
    } finally {
      setBusy(false);
      setRevealed(true);
    }
  }

  async function send(rating?: number, answer?: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await submit({
        card_id: entry.card_id,
        rating,
        answer,
        duration_ms: Date.now() - started,
        client_id: newClientId(),
        reviewed_at: new Date().toISOString(),
      });
      onReviewed(result);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  let body;
  if (item.type === "mcq" || item.type === "diagram_q" || item.type === "placement") {
    const options = (p.options as string[]) ?? [];
    const correct = Number(p.correct_index);
    const answered = picked !== null;
    const right = picked === correct;
    body = (
      <>
        {item.type === "diagram_q" && Boolean(p.diagram) && (
          <DiagramView
            diagram={p.diagram as Diagram}
            hidden={str(p.hidden)}
            revealHidden={answered}
          />
        )}
        <p className="text-lg font-medium">{str(p.question)}</p>
        <ul className="space-y-2">
          {options.map((opt, i) => {
            let tone = "border-line bg-card";
            if (answered && i === correct) tone = "border-good bg-good/10";
            else if (answered && i === picked) tone = "border-bad bg-bad/10";
            return (
              <li key={i}>
                <button
                  disabled={answered}
                  onClick={() => setPicked(i)}
                  className={`min-h-12 w-full rounded-xl border px-3 py-2 text-left ${tone}`}
                >
                  {opt}
                </button>
              </li>
            );
          })}
        </ul>
        {answered && (
          <div className="space-y-3">
            <p className={right ? "font-medium text-good" : "font-medium text-bad"}>
              {right ? "Correct." : "Not quite."}
            </p>
            <p className="text-sm">{str(p.explanation)}</p>
            {right ? (
              <RatingRow
                only={[2, 3, 4]}
                disabled={busy}
                onRate={(r) => void send(r, String(picked))}
              />
            ) : (
              <Button disabled={busy} onClick={() => void send(1, String(picked))}>
                Next
              </Button>
            )}
          </div>
        )}
      </>
    );
  } else if (item.type === "flashcard") {
    body = (
      <>
        <p className="text-lg font-medium">{str(p.front)}</p>
        {revealed ? (
          <div className="space-y-3">
            <p className="rounded-xl bg-paper p-3">{str(p.back)}</p>
            <RatingRow disabled={busy} onRate={(r) => void send(r)} />
          </div>
        ) : (
          <Button onClick={() => setRevealed(true)}>Show answer</Button>
        )}
      </>
    );
  } else if (item.type === "incident") {
    body = (
      <IncidentPlayer
        scenario={p as unknown as Scenario}
        busy={busy}
        onComplete={(answer) => void send(undefined, JSON.stringify(answer))}
      />
    );
  } else if (item.type === "open") {
    const points = (p.key_points as string[]) ?? [];
    const toneFor = { correct: "text-good", partial: "text-accent", wrong: "text-bad" };
    body = (
      <>
        <p className="text-lg font-medium">{str(p.prompt)}</p>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={revealed}
          rows={4}
          placeholder="Explain in a few sentences…"
          aria-label="Your answer"
          className="w-full rounded-xl border border-line bg-card p-3"
        />
        {revealed ? (
          <div className="space-y-3">
            {grade && (
              <div className="rounded-xl border border-line p-3 text-sm" data-testid="grade">
                <p className={`font-medium capitalize ${toneFor[grade.verdict]}`}>
                  {grade.verdict}
                </p>
                <p className="mt-1">{grade.feedback}</p>
                {grade.missing.length > 0 && (
                  <p className="mt-1 text-muted">Missed: {grade.missing.join("; ")}</p>
                )}
              </div>
            )}
            {gradeNote && <p className="text-sm text-muted">{gradeNote}</p>}
            <p className="rounded-xl bg-paper p-3 text-sm">{str(p.model_answer)}</p>
            <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
              {points.map((k) => (
                <li key={k}>{k}</li>
              ))}
            </ul>
            <RatingRow
              disabled={busy}
              suggested={grade?.suggested_rating}
              onRate={(r) => void send(r, text)}
            />
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy || !text.trim()} onClick={() => void checkAnswer()}>
              {busy ? "Checking…" : "Check my answer"}
            </Button>
            <Button variant="secondary" onClick={() => setRevealed(true)}>
              Show model answer
            </Button>
          </div>
        )}
      </>
    );
  } else {
    body = <p className="text-muted">This card type ({item.type}) can't be shown yet.</p>;
  }

  return (
    <Card className="space-y-4" data-testid="card">
      <div className="flex items-center justify-between gap-2 text-xs text-muted">
        <span className="truncate">{entry.section_title}</span>
        <span className="flex shrink-0 gap-3">
          <button className="min-h-9 text-muted" onClick={() => setShowFlag(true)}>
            Flag
          </button>
          <button className="min-h-9 text-brand" onClick={() => setShowSource(true)}>
            Source
          </button>
        </span>
      </div>
      {body}
      <ErrorNote message={error} />
      {showSource && <SourceSheet itemId={item.id} onClose={() => setShowSource(false)} />}
      {showFlag && (
        <FlagSheet
          itemId={item.id}
          onClose={() => setShowFlag(false)}
          onFlagged={() => {
            setShowFlag(false);
            onReviewed(null); // move on; a flagged card is never shown again
          }}
        />
      )}
    </Card>
  );
}
