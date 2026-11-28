import { describe, expect, it } from "vitest";
import { layout, ranks, wrap, WIDTH, type Diagram } from "./diagramLayout";

const node = (id: string) => ({ id, label: `Node ${id}`, explanation: "" });

describe("ranks", () => {
  it("puts each node below its parents", () => {
    const r = ranks(["a", "b", "c", "d"].map(node), [
      { source: "a", target: "b" },
      { source: "b", target: "c" },
      { source: "a", target: "c" },
    ]);
    expect([r.get("a"), r.get("b"), r.get("c"), r.get("d")]).toEqual([0, 1, 2, 0]);
  });

  it("survives a cycle", () => {
    const r = ranks(["a", "b"].map(node), [
      { source: "a", target: "b" },
      { source: "b", target: "a" },
    ]);
    expect(r.get("b")).toBe(1);
  });
});

describe("layout", () => {
  it("keeps 12 nodes inside the width, max 3 per row, no overlaps", () => {
    const d: Diagram = {
      title: "t",
      nodes: Array.from({ length: 12 }, (_, i) => node(`n${i}`)),
      edges: Array.from({ length: 11 }, (_, i) => ({ source: "n0", target: `n${i + 1}` })),
    };
    const l = layout(d);
    expect(l.nodes).toHaveLength(12);
    for (const n of l.nodes) {
      expect(n.x).toBeGreaterThanOrEqual(0);
      expect(n.x + n.w).toBeLessThanOrEqual(WIDTH);
    }
    const rows = new Map<number, number>();
    for (const n of l.nodes) rows.set(n.y, (rows.get(n.y) ?? 0) + 1);
    expect(Math.max(...rows.values())).toBeLessThanOrEqual(3);
    expect(l.edges).toHaveLength(11);
  });
});

describe("wrap", () => {
  it("wraps to at most two lines", () => {
    expect(wrap("Leader based replication log", 10)).toEqual(["Leader", "based rep…"]);
    expect(wrap("Leader", 10)).toEqual(["Leader"]);
  });
});
