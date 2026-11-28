import { useEffect, useState } from "react";
import { api, json } from "../api/client";
import type { Estimate, Job } from "../api/types";
import { Button, Card, ErrorNote, formatTokens } from "./ui";

export const usd = (n: number) => (n < 0.01 && n > 0 ? "< $0.01" : `$${n.toFixed(2)}`);

const POLL_MS = 2000;

export function GeneratePanel({
  bookId,
  activeJobId,
  onFinished,
}: {
  bookId: number;
  activeJobId: number | null;
  onFinished: () => void;
}) {
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [jobId, setJobId] = useState<number | null>(activeJobId);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (jobId === null) return;
    let cancelled = false;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const j = await api<Job>(`/jobs/${jobId}`);
        if (cancelled) return;
        setJob(j);
        if (j.status === "pending" || j.status === "running") {
          timer = window.setTimeout(poll, POLL_MS);
        } else {
          onFinished();
        }
      } catch (e) {
        if (!cancelled) setError((e as Error).message);
      }
    };
    void poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [jobId, onFinished]);

  async function runEstimate() {
    setBusy(true);
    setError(null);
    try {
      setEstimate(
        await api<Estimate>(`/books/${bookId}/estimate`, { method: "POST", ...json({}) }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const j = await api<Job>(`/books/${bookId}/generate`, { method: "POST", ...json({}) });
      setJob(j);
      setJobId(j.id);
      setEstimate(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function stopJob() {
    if (jobId === null) return;
    setJob(await api<Job>(`/jobs/${jobId}/stop`, { method: "POST" }));
  }

  const running = job !== null && (job.status === "pending" || job.status === "running");
  const pct = job && job.total ? Math.round((job.progress / job.total) * 100) : 0;
  const checked = job?.stats.checked ?? 0;
  const passRate = checked ? Math.round((100 * (job?.stats.passed_first ?? 0)) / checked) : null;

  return (
    <Card className="space-y-3">
      <h2 className="font-semibold">Generate lessons</h2>
      <ErrorNote message={error} />

      {running && job && (
        <div className="space-y-2" data-testid="job-progress">
          <p className="text-sm">
            Generating… {job.progress} of {job.total} chunks · {usd(job.spent_usd)} spent
          </p>
          <div
            className="h-2 overflow-hidden rounded-full bg-line"
            role="progressbar"
            aria-valuenow={pct}
          >
            <div className="h-full bg-brand transition-all" style={{ width: `${pct}%` }} />
          </div>
          <Button variant="secondary" onClick={() => void stopJob()}>
            Stop
          </Button>
        </div>
      )}

      {job && !running && (
        <div className="text-sm" data-testid="job-result">
          <p className={job.status === "done" ? "text-good" : "text-bad"}>
            {job.status === "done" ? "Done." : job.status === "stopped" ? "Stopped." : "Failed."}{" "}
            {job.stats.items ?? 0} items · {usd(job.spent_usd)}
            {passRate !== null && ` · ${passRate}% passed the check first time`}
          </p>
          {job.error && <p className="mt-1 text-muted">{job.error}</p>}
        </div>
      )}

      {!running && !estimate && (
        <Button onClick={() => void runEstimate()} disabled={busy}>
          {busy ? "Estimating…" : "Estimate cost"}
        </Button>
      )}

      {!running && estimate && (
        <div className="space-y-2 text-sm" data-testid="estimate">
          <p>
            {estimate.sections} sections · {estimate.chunks} chunks
            {estimate.cached_chunks > 0 && ` (${estimate.cached_chunks} already done, free)`}
          </p>
          <ul className="divide-y divide-line border-y border-line">
            {estimate.roles.map((r) => (
              <li key={r.role} className="flex items-baseline justify-between gap-2 py-1">
                <span>
                  <span className="capitalize">{r.role}</span>
                  <span className="block text-xs text-muted">
                    {r.provider} · {r.model} · {formatTokens(r.input_tokens)} in /{" "}
                    {formatTokens(r.output_tokens)} out
                  </span>
                </span>
                <span>{r.price_known ? usd(r.cost_usd) : "?"}</span>
              </li>
            ))}
          </ul>
          <p className="font-medium">
            About {usd(estimate.total_usd)} (cap {usd(estimate.cap_usd)})
          </p>
          {estimate.warnings.map((w) => (
            <p key={w} className="text-muted">
              {w}
            </p>
          ))}
          <div className="flex gap-2">
            <Button onClick={() => void start()} disabled={busy || !estimate.can_start}>
              Start generating
            </Button>
            <Button variant="secondary" onClick={() => setEstimate(null)}>
              Cancel
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
