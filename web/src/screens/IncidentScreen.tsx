import { useState } from "react";
import { api } from "../api/client";
import type { QueueItem } from "../api/types";
import { CardView } from "../components/CardView";
import { Button, Card, ErrorNote, Spinner } from "../components/ui";
import { useLoad } from "../useLoad";

// Play an incident from the roadmap. Playing it makes it a review card.
export function IncidentScreen({ id }: { id: number }) {
  const { data: entry, error } = useLoad(
    () => api<QueueItem>(`/incidents/${id}/play`, { method: "POST" }),
    `incident-${id}`,
  );
  const [done, setDone] = useState<number | null>(null);

  if (!entry)
    return error ? <ErrorNote message={error} /> : <Spinner label="Loading the incident…" />;

  return (
    <section className="space-y-4">
      <button className="min-h-9 text-sm text-brand" onClick={() => history.back()}>
        ← Back
      </button>
      <h1 className="text-2xl font-semibold">{String(entry.item.payload.title ?? "Incident")}</h1>
      {done ? (
        <Card className="space-y-2" data-testid="incident-saved">
          <p className="font-medium">
            Saved. Next review in {done < 1 ? "less than a day" : `${Math.round(done)} days`}.
          </p>
          <Button variant="secondary" onClick={() => history.back()}>
            Back
          </Button>
        </Card>
      ) : (
        <CardView entry={entry} onReviewed={(r) => setDone(r?.interval_days ?? 0)} />
      )}
    </section>
  );
}
