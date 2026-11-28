import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { flushPending, loadToday, pendingReviews, saveToday, submitWithQueue } from "./offline";

const body = (id: string) => ({
  card_id: 1,
  rating: 3,
  duration_ms: 10,
  client_id: id,
  reviewed_at: "2026-11-28T10:00:00Z",
});

const ok = () =>
  new Response(
    JSON.stringify({
      card: { id: 1, due: "", state: 2, reps: 1, lapses: 0 },
      rating: 3,
      correct: null,
      interval_days: 2,
    }),
    { status: 200 },
  );

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("offline queue", () => {
  it("queues an answer when the network is down and sends it later", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new TypeError("offline"));
    expect(await submitWithQueue(body("a"))).toBeNull();
    expect(pendingReviews().map((b) => b.client_id)).toEqual(["a"]);

    fetchMock.mockResolvedValue(ok());
    expect(await flushPending()).toBe(1);
    expect(pendingReviews()).toEqual([]);
    const sent = JSON.parse(String(fetchMock.mock.calls.at(-1)![1]!.body));
    expect(sent.client_id).toBe("a");
  });

  it("stops flushing at the first network failure and keeps the rest", async () => {
    localStorage.setItem("bookdrill.pending", JSON.stringify([body("a"), body("b")]));
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(ok())
      .mockRejectedValueOnce(new TypeError("offline"));
    expect(await flushPending()).toBe(1);
    expect(pendingReviews().map((b) => b.client_id)).toEqual(["b"]);
  });

  it("drops an answer the server refuses", async () => {
    localStorage.setItem("bookdrill.pending", JSON.stringify([body("a")]));
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Card not found." }), { status: 404 }),
    );
    await flushPending();
    expect(pendingReviews()).toEqual([]);
  });
});

describe("today cache", () => {
  it("returns the saved session only for the same day", () => {
    saveToday("day-1", { due: [] });
    expect(loadToday("day-1")?.data).toEqual({ due: [] });
    expect(loadToday("day-2")).toBeNull();
  });
});
