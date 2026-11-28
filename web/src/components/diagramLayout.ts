// Layered top-to-bottom layout for small diagrams (≤ 12 nodes), sized for a phone.

export type DNode = { id: string; label: string; explanation: string };
export type DEdge = { source: string; target: string; label?: string };
export type Diagram = { title: string; nodes: DNode[]; edges: DEdge[] };

export type PlacedNode = DNode & { x: number; y: number; w: number; h: number; lines: string[] };
export type PlacedEdge = DEdge & { path: string; lx: number; ly: number };
export type Layout = { width: number; height: number; nodes: PlacedNode[]; edges: PlacedEdge[] };

export const WIDTH = 340; // viewBox width
const MAX_PER_ROW = 3;
const GAP_X = 12;
const ROW_GAP = 46;
const NODE_H = 46;
const PAD = 8;
const CHAR_W = 6.6; // average glyph width at 12px

// Longest-path ranks from the sources; edges that close a cycle are ignored.
export function ranks(nodes: DNode[], edges: DEdge[]): Map<string, number> {
  const out = new Map<string, string[]>();
  for (const n of nodes) out.set(n.id, []);
  for (const e of edges) out.get(e.source)?.push(e.target);
  const rank = new Map<string, number>(nodes.map((n) => [n.id, 0]));
  const state = new Map<string, "visiting" | "done">();
  const order: string[] = [];
  const visit = (id: string) => {
    if (state.get(id) === "done" || state.get(id) === "visiting") return;
    state.set(id, "visiting");
    for (const t of out.get(id) ?? []) visit(t);
    state.set(id, "done");
    order.push(id);
  };
  for (const n of nodes) visit(n.id);
  order.reverse(); // topological order, ignoring back edges
  const pos = new Map(order.map((id, i) => [id, i]));
  for (const id of order) {
    for (const t of out.get(id) ?? []) {
      if ((pos.get(t) ?? 0) > (pos.get(id) ?? 0)) {
        rank.set(t, Math.max(rank.get(t) ?? 0, (rank.get(id) ?? 0) + 1));
      }
    }
  }
  return rank;
}

export function wrap(label: string, maxChars: number): string[] {
  const words = label.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = "";
  for (const w of words) {
    if (!line) line = w;
    else if ((line + " " + w).length <= maxChars) line += " " + w;
    else {
      lines.push(line);
      line = w;
    }
  }
  if (line) lines.push(line);
  if (lines.length > 2)
    return [
      lines[0]!,
      `${lines
        .slice(1)
        .join(" ")
        .slice(0, maxChars - 1)}…`,
    ];
  return lines;
}

export function layout(d: Diagram): Layout {
  const rank = ranks(d.nodes, d.edges);
  const byRank = new Map<number, DNode[]>();
  for (const n of d.nodes) {
    const r = rank.get(n.id) ?? 0;
    byRank.set(r, [...(byRank.get(r) ?? []), n]);
  }
  // Order each rank by the average x of its parents to reduce crossings, then wrap long rows.
  const xOf = new Map<string, number>();
  const rows: DNode[][] = [];
  for (const r of [...byRank.keys()].sort((a, b) => a - b)) {
    const parents = (id: string) =>
      d.edges.filter((e) => e.target === id && xOf.has(e.source)).map((e) => xOf.get(e.source)!);
    const sorted = [...byRank.get(r)!].sort((a, b) => {
      const avg = (xs: number[]) => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : 0);
      return avg(parents(a.id)) - avg(parents(b.id));
    });
    for (let i = 0; i < sorted.length; i += MAX_PER_ROW) {
      const row = sorted.slice(i, i + MAX_PER_ROW);
      row.forEach((n, j) => xOf.set(n.id, (j + 0.5) / row.length));
      rows.push(row);
    }
  }

  const placed = new Map<string, PlacedNode>();
  rows.forEach((row, ri) => {
    const w = Math.min(150, (WIDTH - PAD * 2 - GAP_X * (row.length - 1)) / row.length);
    const total = w * row.length + GAP_X * (row.length - 1);
    const left = (WIDTH - total) / 2;
    row.forEach((n, j) => {
      placed.set(n.id, {
        ...n,
        x: left + j * (w + GAP_X),
        y: PAD + ri * (NODE_H + ROW_GAP),
        w,
        h: NODE_H,
        lines: wrap(n.label, Math.max(6, Math.floor((w - 12) / CHAR_W))),
      });
    });
  });

  const edges: PlacedEdge[] = [];
  for (const e of d.edges) {
    const a = placed.get(e.source);
    const b = placed.get(e.target);
    if (!a || !b) continue;
    const ax = a.x + a.w / 2;
    const bx = b.x + b.w / 2;
    if (b.y > a.y) {
      const ay = a.y + a.h;
      const by = b.y - 4;
      const my = (ay + by) / 2;
      edges.push({
        ...e,
        path: `M${ax},${ay} C${ax},${my} ${bx},${my} ${bx},${by}`,
        lx: (ax + bx) / 2,
        ly: my,
      });
    } else {
      // Same row or pointing up: loop around the right-hand side.
      const ay = a.y + a.h / 2;
      const by = b.y + b.h / 2;
      const side = Math.max(a.x + a.w, b.x + b.w) + 16;
      edges.push({
        ...e,
        path: `M${a.x + a.w},${ay} C${side},${ay} ${side},${by} ${b.x + b.w + 4},${by}`,
        lx: side - 4,
        ly: (ay + by) / 2,
      });
    }
  }

  const height = PAD * 2 + rows.length * NODE_H + Math.max(0, rows.length - 1) * ROW_GAP;
  return { width: WIDTH, height, nodes: [...placed.values()], edges };
}
