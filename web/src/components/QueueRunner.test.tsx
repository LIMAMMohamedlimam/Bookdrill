import { fireEvent, render, screen } from "@testing-library/react";
import { cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { QueueItem, ReviewResult } from "../api/types";
import type { Submit } from "./CardView";
import { QueueRunner } from "./QueueRunner";

const card = (id: number): QueueItem => ({
  card_id: id,
  section_title: "S",
  book_title: "B",
  item: {
    id,
    type: "flashcard",
    payload: { front: `Front ${id}`, back: "Back" },
    source_quote: null,
    status: "active",
    card: null,
  },
});

const result = (rating: number, interval_days: number): ReviewResult => ({
  card: { id: 1, due: "", state: 1, reps: 1, lapses: 0 },
  rating,
  correct: null,
  interval_days,
});

async function answer(label: string) {
  fireEvent.click(screen.getByRole("button", { name: "Show answer" }));
  fireEvent.click(screen.getByRole("button", { name: label }));
  await Promise.resolve();
}

afterEach(cleanup);

describe("QueueRunner", () => {
  it("brings an Again card back once at the end", async () => {
    const submit: Submit = vi
      .fn()
      .mockResolvedValueOnce(result(1, 0.001))
      .mockResolvedValueOnce(result(3, 0.007))
      .mockResolvedValue(result(3, 3));
    const onDone = vi.fn();
    render(<QueueRunner queue={[card(1), card(2)]} onDone={onDone} submit={submit} />);
    await answer("Again");
    expect(await screen.findByText("Front 2")).toBeTruthy();
    await answer("Good"); // a short learning step after Good is not re-queued
    expect(await screen.findByText("Front 1")).toBeTruthy();
    expect(screen.getByText("3 / 3")).toBeTruthy();
    await answer("Good");
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
  });
});
