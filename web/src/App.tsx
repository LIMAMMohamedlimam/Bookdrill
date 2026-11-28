import { useEffect, useState } from "react";
import { api } from "./api/client";

type Health = { status: string; version: string };

export function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Health>("/healthz").then(setHealth, (e: Error) => setError(e.message));
  }, []);

  return (
    <main className="mx-auto max-w-xl px-4 py-8">
      <h1 className="text-2xl font-semibold text-brand">BookDrill</h1>
      <p className="mt-2 text-muted" data-testid="health">
        {health ? `API ${health.status} · v${health.version}` : (error ?? "Checking the API…")}
      </p>
    </main>
  );
}
