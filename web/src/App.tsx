import { useEffect, useState } from "react";
import { api } from "./api/client";
import { useRoute } from "./router";
import { Book } from "./screens/Book";
import { Library } from "./screens/Library";

type Health = { status: string; version: string };

const tabs = [
  { path: "today", label: "Today" },
  { path: "library", label: "Library" },
  { path: "settings", label: "Settings" },
];

function Placeholder({ title, text }: { title: string; text: string }) {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-2 text-muted">{text}</p>
    </section>
  );
}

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
  else if (screen === "book" && param) body = <Book id={Number(param)} />;
  else if (screen === "settings")
    body = <Placeholder title="Settings" text="Provider health and costs arrive with M3." />;
  else
    body = (
      <Placeholder title="Today" text="Upload a book and generate a chapter to get a session." />
    );

  const active = screen === "book" ? "library" : screen;

  return (
    <div className="mx-auto flex min-h-dvh max-w-xl flex-col">
      <main className="flex-1 px-4 pt-6 pb-24">{body}</main>
      <p className="px-4 pb-20 text-xs text-muted" data-testid="health">
        {health}
      </p>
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
