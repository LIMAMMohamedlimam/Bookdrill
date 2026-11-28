import { api } from "../api/client";
import { usd } from "../components/GeneratePanel";
import { Card, ErrorNote, Spinner } from "../components/ui";
import { useLoad } from "../useLoad";

type StatsT = {
  streak_days: number;
  reviewed_today: boolean;
  due_now: number;
  reviews_today: number;
  reviews_total: number;
  retention_pct: number | null;
  lessons_opened: number;
  lessons_total: number;
  items_seen: number;
  flagged: number;
  flag_rate_pct: number | null;
  verify_first_pass_pct: number | null;
  spend_total_usd: number;
};

const pct = (v: number | null) => (v === null ? "—" : `${v}%`);

function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <Card className="space-y-1">
      <p className="text-xs text-muted">{label}</p>
      <p className="text-2xl font-semibold">{value}</p>
      {note && <p className="text-xs text-muted">{note}</p>}
    </Card>
  );
}

export function Stats() {
  const offset = -new Date().getTimezoneOffset();
  const { data, error } = useLoad(() => api<StatsT>(`/stats?tz_offset_min=${offset}`), "stats");
  if (!data) return error ? <ErrorNote message={error} /> : <Spinner label="Loading stats…" />;

  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-semibold">Stats</h1>
      <div className="grid grid-cols-2 gap-3" data-testid="stats">
        <Tile
          label="Streak"
          value={`${data.streak_days} ${data.streak_days === 1 ? "day" : "days"}`}
          note={data.reviewed_today ? "Done today" : "Review today to keep it"}
        />
        <Tile
          label="Due now"
          value={String(data.due_now)}
          note={`${data.reviews_today} reviewed today`}
        />
        <Tile
          label="Retention (30 days)"
          value={pct(data.retention_pct)}
          note="Reviews not rated Again"
        />
        <Tile
          label="Lessons"
          value={`${data.lessons_opened} / ${data.lessons_total}`}
          note={`${data.reviews_total} reviews in total`}
        />
        <Tile
          label="Flagged as wrong"
          value={pct(data.flag_rate_pct)}
          note={`${data.flagged} of ${data.items_seen} seen · target < 5%`}
        />
        <Tile
          label="Passed the check first time"
          value={pct(data.verify_first_pass_pct)}
          note="Target ≥ 85%"
        />
      </div>
      <p className="text-sm text-muted">Spent on generation so far: {usd(data.spend_total_usd)}</p>
    </section>
  );
}
