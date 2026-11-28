import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { QueueItem } from "../api/types";
import { CardView, type Submit } from "./CardView";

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
