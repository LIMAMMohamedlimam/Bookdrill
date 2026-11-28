import { useEffect, useState } from "react";
import { api } from "./api/client";
import { useRoute } from "./router";
import { Book } from "./screens/Book";
import { IncidentScreen } from "./screens/IncidentScreen";
import { LessonScreen } from "./screens/LessonScreen";
import { Library } from "./screens/Library";
import { Settings } from "./screens/Settings";
import { Today } from "./screens/Today";

type Health = { status: string; version: string };

const tabs = [
  { path: "today", label: "Today" },
  { path: "library", label: "Library" },
  { path: "settings", label: "Settings" },
];

export function App() {
  const route = useRoute();
  const [health, setHealth] = useState<string>("Checking the API…");

  useEffect(() => {
    api<Health>("/healthz").then(
      (h) => setHealth(`API ${h.status} · v${h.version}`),
      (e: Error) => setHealth(e.message),
    );
  }, []);

  const [screen, param] = route;
  let body;
  if (screen === "library") body = <Library />;
  else if (screen === "book" && param) body = <Book key={param} id={Number(param)} />;
  else if (screen === "lesson" && param) body = <LessonScreen key={param} id={Number(param)} />;
  else if (screen === "incident" && param) body = <IncidentScreen key={param} id={Number(param)} />;
  else if (screen === "settings") body = <Settings health={health} />;
  else body = <Today />;

  const active = ["book", "lesson", "incident"].includes(screen ?? "") ? "library" : screen;

  return (
    <div className="mx-auto flex min-h-dvh max-w-xl flex-col">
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
