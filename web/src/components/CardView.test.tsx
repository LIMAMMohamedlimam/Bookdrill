import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { QueueItem } from "../api/types";
import { CardView, type Submit } from "./CardView";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const diagramCard: QueueItem = {
  card_id: 7,
  section_title: "Leaders",
  book_title: "Book",
  item: {
    id: 7,
    type: "diagram_q",
    source_quote: null,
    status: "active",
    card: null,
    payload: {
      question: "What goes in the highlighted box?",
      options: ["Cache", "Leader", "Queue", "Load balancer"],
      correct_index: 1,
      explanation: "The leader takes every write.",
      hidden: "n1",
      diagram: {
        title: "Writes",
        nodes: [
          { id: "n0", label: "Client", explanation: "Sends writes." },
          { id: "n1", label: "Leader", explanation: "Takes writes." },
          { id: "n2", label: "Follower", explanation: "Copies the log." },
        ],
        edges: [
          { source: "n0", target: "n1" },
          { source: "n1", target: "n2" },
        ],
      },
    },
  },
};

describe("CardView diagram question", () => {
  it("hides the box until answered and sends the picked index", async () => {
    const submit: Submit = vi.fn().mockResolvedValue(null);
    render(<CardView entry={diagramCard} onReviewed={() => {}} submit={submit} />);
    expect(screen.getByLabelText("Hidden box")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Leader" }));
    expect(screen.getByText("Correct.")).toBeTruthy();
    expect(screen.queryByLabelText("Hidden box")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Good" }));
    await vi.waitFor(() => expect(submit).toHaveBeenCalled());
    expect(vi.mocked(submit).mock.calls[0]![0]).toMatchObject({
      card_id: 7,
      rating: 3,
      answer: "1",
    });
  });
});

const openCard: QueueItem = {
  card_id: 9,
  section_title: "S",
  book_title: "B",
  item: {
    id: 9,
    type: "open",
    source_quote: null,
    status: "active",
    card: null,
    payload: {
      prompt: "Why does one slow follower stall writes?",
      model_answer: "Because the leader waits for a synchronous follower.",
      key_points: ["The leader waits for the synchronous follower"],
    },
  },
};

describe("CardView explain-why", () => {
  it("shows the grade and suggests its rating", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          verdict: "partial",
          feedback: "Close.",
          missing: ["waiting"],
          suggested_rating: 2,
        }),
        { status: 200 },
      ),
    );
    render(<CardView entry={openCard} onReviewed={() => {}} submit={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your answer"), {
      target: { value: "The leader waits" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Check my answer" }));
    expect((await screen.findByTestId("grade")).textContent).toContain("Close.");
    expect(screen.getByRole("button", { name: "Hard" }).className).toContain("bg-brand");
  });

  it("falls back to self-rating when grading fails", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Grading failed this time. Rate yourself." }), {
        status: 503,
      }),
    );
    render(<CardView entry={openCard} onReviewed={() => {}} submit={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(await screen.findByText(/Rate yourself/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Good" })).toBeTruthy();
  });
});
