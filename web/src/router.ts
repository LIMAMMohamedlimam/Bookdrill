import { useEffect, useState } from "react";

// Hash routes keep the PWA working from any static host: #/book/3, #/today.
export function useRoute(): string[] {
  const read = () =>
    (window.location.hash.replace(/^#\/?/, "") || "today").split("/").filter(Boolean);
  const [route, setRoute] = useState<string[]>(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export function go(path: string): void {
  window.location.hash = `#/${path.replace(/^\//, "")}`;
}
