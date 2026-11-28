import { useState } from "react";
import { api, getToken, setToken } from "../api/client";
import { usd } from "../components/GeneratePanel";
import { Badge, Button, Card, ErrorNote, Spinner } from "../components/ui";
import { useLoad } from "../useLoad";

type Health = {
  name: string;
  adapter: string;
  roles: string[];
  ok: boolean;
  latency_ms: number | null;
  error: string | null;
  missing_key: string | null;
};

type CostLine = {
  key: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
};
type Costs = {
  total_usd: number;
  last_30_days_usd: number;
  calls: number;
  cache_hits: number;
  failed_calls: number;
  by_role: CostLine[];
  by_model: CostLine[];
};

export function Settings({ health }: { health: string }) {
  const providers = useLoad(() => api<Health[]>("/providers/health"), "health");
  const costs = useLoad(() => api<Costs>("/costs"), "costs");
  const [token, setTokenInput] = useState(getToken() ?? "");
  const [saved, setSaved] = useState(false);

  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-semibold">Settings</h1>

      <Card className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Providers</h2>
          <Button variant="ghost" onClick={providers.reload}>
            Check again
          </Button>
        </div>
        <ErrorNote message={providers.error} />
        {!providers.data && !providers.error && <Spinner label="Checking providers…" />}
        <ul className="divide-y divide-line" data-testid="providers">
          {providers.data?.map((p) => (
            <li key={p.name} className="py-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">{p.name}</span>
                <Badge tone={p.ok ? "good" : p.roles.length ? "bad" : "muted"}>
                  {p.ok ? `ok · ${p.latency_ms} ms` : p.missing_key ? "no key" : "unreachable"}
                </Badge>
              </div>
              <p className="text-xs text-muted">
                {p.adapter} · {p.roles.length ? p.roles.join(", ") : "not used by a role"}
              </p>
              {!p.ok && (
                <p className="text-xs text-bad">
                  {p.missing_key ? `Set ${p.missing_key} and restart the server.` : p.error}
                </p>
              )}
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted">Models and roles are set in config.yaml.</p>
      </Card>

      <Card className="space-y-2" data-testid="costs">
        <h2 className="font-semibold">Spending</h2>
        <ErrorNote message={costs.error} />
        {costs.data && (
          <>
            <p>
              {usd(costs.data.total_usd)} in total · {usd(costs.data.last_30_days_usd)} in the last
              30 days
            </p>
            <p className="text-sm text-muted">
              {costs.data.calls} calls · {costs.data.cache_hits} cache hits ·{" "}
              {costs.data.failed_calls} failed
            </p>
            <ul className="text-sm">
              {costs.data.by_model.map((m) => (
                <li key={m.key} className="flex justify-between border-t border-line py-1">
                  <span className="truncate">{m.key}</span>
                  <span>{usd(m.cost_usd)}</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>

      <Card className="space-y-2">
        <h2 className="font-semibold">Access token</h2>
        <p className="text-sm text-muted">
          Only needed if the server sets auth_token_env. Stored on this device.
        </p>
        <div className="flex gap-2">
          <input
            type="password"
            value={token}
            onChange={(e) => {
              setTokenInput(e.target.value);
              setSaved(false);
            }}
            className="min-h-11 flex-1 rounded-xl border border-line bg-card px-3"
            aria-label="Access token"
          />
          <Button
            onClick={() => {
              setToken(token.trim() || null);
              setSaved(true);
            }}
          >
            {saved ? "Saved" : "Save"}
          </Button>
        </div>
      </Card>

      <p className="text-xs text-muted" data-testid="health">
        {health}
      </p>
    </section>
  );
}
