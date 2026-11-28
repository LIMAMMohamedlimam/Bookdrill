import { useState } from "react";
import type { QueueItem, ReviewResult } from "../api/types";
import { submitWithQueue } from "../offline";
import { CardView, type Submit } from "./CardView";

// A card answered "Again" whose next review is this soon comes back once at the end.
const REQUEUE_WITHIN_DAYS = 30 / (24 * 60);

export function QueueRunner({
  queue: initial,
  onDone,
  submit = submitWithQueue,
}: {
  queue: QueueItem[];
  onDone: () => void;
  submit?: Submit;
}) {
  const [queue, setQueue] = useState(initial);
  const [index, setIndex] = useState(0);
  const [requeued, setRequeued] = useState<Set<number>>(() => new Set());

  const entry = queue[index];
  if (!entry) return null;

  function next(result: ReviewResult | null) {
    let q = queue;
    if (
      result &&
      result.rating === 1 &&
      result.interval_days < REQUEUE_WITHIN_DAYS &&
      entry &&
      !requeued.has(entry.card_id)
    ) {
      q = [...queue, entry];
      setQueue(q);
      setRequeued(new Set(requeued).add(entry.card_id));
    }
    if (index + 1 >= q.length) onDone();
    else setIndex(index + 1);
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3 text-sm text-muted">
        <span>
          {index + 1} / {queue.length}
        </span>
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-line">
          <div
            className="h-full bg-brand transition-all"
            style={{ width: `${(index / queue.length) * 100}%` }}
          />
        </div>
      </div>
      <CardView key={`${entry.card_id}-${index}`} entry={entry} onReviewed={next} submit={submit} />
    </div>
  );
}
