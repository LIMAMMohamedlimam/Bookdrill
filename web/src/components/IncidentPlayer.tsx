import { useState } from "react";
import { Button } from "./ui";

export type Choice = {
  id: string;
  text: string;
  outcome: string;
  explanation: string;
  best: boolean;
  next: string | null;
};
export type Step = { id: string; prompt: string; choices: Choice[] };
export type Scenario = {
  title: string;
  alert: string;
  symptoms: string[];
  start: string;
  steps: Step[];
  resolution: string;
  concepts: string[];
  best_path: string[];
};

export type IncidentAnswer = { choices: string[]; gave_up: boolean };

// Plays a branching incident. A wrong choice that ends the incident can be retried.
export function IncidentPlayer({
  scenario,
  onComplete,
  busy = false,
}: {
  scenario: Scenario;
  onComplete: (answer: IncidentAnswer) => void;
  busy?: boolean;
}) {
  const steps = new Map(scenario.steps.map((s) => [s.id, s]));
  const [stepId, setStepId] = useState(scenario.start);
  const [picks, setPicks] = useState<string[]>([]);
  const [picked, setPicked] = useState<Choice | null>(null);
  const [finished, setFinished] = useState<"good" | "recovered" | null>(null);

  const step = steps.get(stepId);
  if (!step) return <p className="text-bad">This scenario is broken (missing step {stepId}).</p>;

  function choose(c: Choice) {
    setPicks([...picks, c.id]);
    setPicked(c);
  }

  function proceed() {
    if (!picked) return;
    if (picked.next) {
      setStepId(picked.next);
      setPicked(null);
    } else if (picked.best) {
      const firstTry = [...picks].join() === scenario.best_path.join();
      setFinished(firstTry ? "good" : "recovered");
    } else {
      setPicked(null); // a bad ending: try this step again
    }
  }

  if (finished) {
    return (
      <div className="space-y-3" data-testid="incident-done">
        <p className={`text-lg font-medium ${finished === "good" ? "text-good" : "text-accent"}`}>
          {finished === "good" ? "Resolved on the best path." : "Resolved after a wrong turn."}
        </p>
        <p className="text-sm">{scenario.resolution}</p>
        <p className="text-xs text-muted">Concepts: {scenario.concepts.join(", ")}</p>
        <Button disabled={busy} onClick={() => onComplete({ choices: picks, gave_up: false })}>
          Done
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4" data-testid="incident">
      <div className="rounded-xl border border-bad/50 bg-bad/5 p-3">
        <p className="text-xs font-semibold tracking-wide text-bad uppercase">Alert</p>
        <p className="font-medium">{scenario.alert}</p>
        <ul className="mt-1 list-disc pl-5 text-sm text-muted">
          {scenario.symptoms.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </div>
      <p className="text-lg font-medium">{step.prompt}</p>
      {!picked ? (
        <ul className="space-y-2">
          {step.choices.map((c) => (
            <li key={c.id}>
              <button
                onClick={() => choose(c)}
                className="min-h-12 w-full rounded-xl border border-line bg-card px-3 py-2 text-left"
              >
                {c.text}
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <div className="space-y-3">
          <div
            className={`rounded-xl border p-3 ${picked.best ? "border-good bg-good/10" : "border-bad bg-bad/10"}`}
          >
            <p className="font-medium">{picked.text}</p>
            <p className="mt-1 text-sm">{picked.outcome}</p>
            <p className="mt-2 text-sm text-muted">{picked.explanation}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={proceed}>
              {picked.next ? "Continue" : picked.best ? "Finish" : "Try again"}
            </Button>
            {!picked.best && !picked.next && (
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() => onComplete({ choices: picks, gave_up: true })}
              >
                Give up
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
