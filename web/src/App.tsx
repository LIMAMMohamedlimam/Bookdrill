import { useEffect, useState } from "react";
import { api } from "./api/client";
import { usePendingCount } from "./offline";
import { useRoute } from "./router";
import { Book } from "./screens/Book";
import { IncidentScreen } from "./screens/IncidentScreen";
import { LessonScreen } from "./screens/LessonScreen";
import { Library } from "./screens/Library";
import { Placement } from "./screens/Placement";
import { Settings } from "./screens/Settings";
import { Stats } from "./screens/Stats";
import { Today } from "./screens/Today";

type Health = { status: string; version: string };

const tabs = [
  { path: "today", label: "Today" },
  { path: "library", label: "Library" },
  { path: "stats", label: "Stats" },
  { path: "settings", label: "Settings" },
];

export function App() {
  const route = useRoute();
  const [health, setHealth] = useState<string>("Checking the API…");
  const pending = usePendingCount();

  useEffect(() => {
    api<Health>("/healthz").then(
      (h) => setHealth(`API ${h.status} · v${h.version}`),
      (e: Error) => setHealth(e.message),
    );
  }, []);

  const [screen, param] = route;
  const id = Number(param);
  let body;
  if (screen === "library") body = <Library />;
  else if (screen === "book" && param) body = <Book key={param} id={id} />;
  else if (screen === "lesson" && param) body = <LessonScreen key={param} id={id} />;
  else if (screen === "incident" && param) body = <IncidentScreen key={param} id={id} />;
  else if (screen === "placement" && param) body = <Placement key={param} bookId={id} />;
  else if (screen === "stats") body = <Stats />;
  else if (screen === "settings") body = <Settings health={health} />;
  else body = <Today />;

  const inLibrary = ["book", "lesson", "incident", "placement"].includes(screen ?? "");
  const active = inLibrary ? "library" : screen;

  return (
    <div className="mx-auto flex min-h-dvh max-w-xl flex-col">
      {pending > 0 && (
        <p className="bg-accent/20 px-4 py-2 text-center text-sm" data-testid="pending-banner">
          {pending} {pending === 1 ? "answer" : "answers"} waiting to sync
        </p>
      )}
      <main className="flex-1 px-4 pt-6 pb-24">{body}</main>
      <nav className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-card pb-[env(safe-area-inset-bottom)]">
        <ul className="mx-auto flex max-w-xl">
          {tabs.map((t) => (
            <li key={t.path} className="flex-1">
              <a
                href={`#/${t.path}`}
                aria-current={active === t.path ? "page" : undefined}
                className={`flex min-h-14 items-center justify-center text-sm ${active === t.path ? "font-semibold text-brand" : "text-muted"}`}
              >
                {t.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
