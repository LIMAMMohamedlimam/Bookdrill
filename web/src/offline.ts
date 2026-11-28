// Offline support: answers given without a connection wait in localStorage and are sent
// when the app is back online. The server ignores a client_id it has already stored.

import { useEffect, useState } from "react";
import { ApiError } from "./api/client";
import type { ReviewResult } from "./api/types";
import { type ReviewBody, submitOnline } from "./components/CardView";

const KEY = "bookdrill.pending";
const EVENT = "bookdrill-pending";

function read(): ReviewBody[] {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as ReviewBody[]) : [];
  } catch {
    return [];
  }
}

function write(items: ReviewBody[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(items));
  } catch {
    // Storage full or blocked: nothing more we can do offline.
  }
  window.dispatchEvent(new Event(EVENT));
}

export function pendingReviews(): ReviewBody[] {
  return read();
}

const offline = (e: unknown) => e instanceof ApiError && e.status === 0;

// Send now, or queue if the network is down. Returns null when queued.
export async function submitWithQueue(body: ReviewBody): Promise<ReviewResult | null> {
  try {
    return await submitOnline(body);
  } catch (e) {
    if (!offline(e)) throw e;
    write([...read(), body]);
    return null;
  }
}

let flushing = false;

// Send queued answers in order. Stops at the first network failure.
export async function flushPending(): Promise<number> {
  if (flushing) return 0;
  flushing = true;
  let sent = 0;
  try {
    for (const body of read()) {
      try {
        await submitOnline(body);
      } catch (e) {
        if (offline(e)) break;
        // The server refused it (e.g. the card was flagged meanwhile): drop it.
      }
      write(read().filter((b) => b.client_id !== body.client_id));
      sent++;
    }
  } finally {
    flushing = false;
  }
  return sent;
}

export function usePendingCount(): number {
  const [count, setCount] = useState(() => read().length);
  useEffect(() => {
    const update = () => setCount(read().length);
    const online = () => void flushPending();
    window.addEventListener(EVENT, update);
    window.addEventListener("online", online);
    void flushPending();
    return () => {
      window.removeEventListener(EVENT, update);
      window.removeEventListener("online", online);
    };
  }, []);
  return count;
}

// Remember the last Today response so reviews still work offline.
const TODAY_KEY = "bookdrill.today";

export function saveToday(dayStart: string, data: unknown): void {
  try {
    localStorage.setItem(TODAY_KEY, JSON.stringify({ dayStart, savedAt: Date.now(), data }));
  } catch {
    // Not fatal: the next load just won't have an offline copy.
  }
}

export function loadToday<T>(dayStart: string): { data: T; savedAt: number } | null {
  try {
    const raw = localStorage.getItem(TODAY_KEY);
    if (!raw) return null;
    const saved = JSON.parse(raw) as { dayStart: string; savedAt: number; data: T };
    return saved.dayStart === dayStart ? { data: saved.data, savedAt: saved.savedAt } : null;
  } catch {
    return null;
  }
}

export const isOffline = offline;
