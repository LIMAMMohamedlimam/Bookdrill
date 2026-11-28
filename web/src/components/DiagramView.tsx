import { useMemo, useState } from "react";
import { layout, type Diagram } from "./diagramLayout";

// Draws a diagram spec. Tap a box to read its explanation. `hidden` shows one box as "?".
export function DiagramView({
  diagram,
  hidden,
  revealHidden = false,
}: {
  diagram: Diagram;
  hidden?: string;
  revealHidden?: boolean;
}) {
  const l = useMemo(() => layout(diagram), [diagram]);
  const [selected, setSelected] = useState<string | null>(null);
  const current = l.nodes.find((n) => n.id === selected);
  const markerId = `arrow-${diagram.title.replace(/\W/g, "")}`;

  return (
    <figure className="space-y-2" data-testid="diagram">
      <figcaption className="text-sm font-medium">{diagram.title}</figcaption>
      <svg
        viewBox={`0 0 ${l.width} ${l.height}`}
        className="w-full"
        role="img"
        aria-label={`Diagram: ${diagram.title}`}
      >
        <defs>
          <marker
            id={markerId}
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M0,0 L10,5 L0,10 z" className="fill-muted" />
          </marker>
        </defs>
        {l.edges.map((e, i) => (
          <g key={i}>
            <path
              d={e.path}
              fill="none"
              className="stroke-muted"
              strokeWidth={1.4}
              markerEnd={`url(#${markerId})`}
            />
            {e.label && (
              <text
                x={e.lx + 4}
                y={e.ly}
                fontSize={10}
                className="fill-muted stroke-paper"
                strokeWidth={3}
                paintOrder="stroke"
                dominantBaseline="middle"
              >
                {e.label}
              </text>
            )}
          </g>
        ))}
        {l.nodes.map((n) => {
          const isHidden = n.id === hidden && !revealHidden;
          const isSel = n.id === selected;
          return (
            <g
              key={n.id}
              role="button"
              tabIndex={isHidden ? -1 : 0}
              aria-label={isHidden ? "Hidden box" : n.label}
              onClick={() => !isHidden && setSelected(isSel ? null : n.id)}
              onKeyDown={(ev) => ev.key === "Enter" && !isHidden && setSelected(n.id)}
              className={isHidden ? "" : "cursor-pointer"}
            >
              <rect
                x={n.x}
                y={n.y}
                width={n.w}
                height={n.h}
                rx={10}
                strokeWidth={isSel || n.id === hidden ? 2.2 : 1.2}
                strokeDasharray={isHidden ? "5 4" : undefined}
                className={
                  isHidden
                    ? "fill-accent/15 stroke-accent"
                    : isSel
                      ? "fill-brand/10 stroke-brand"
                      : "fill-card stroke-line"
                }
              />
              <text
                x={n.x + n.w / 2}
                y={n.y + n.h / 2 - (isHidden ? 0 : (n.lines.length - 1) * 7)}
                fontSize={isHidden ? 20 : 12}
                textAnchor="middle"
                dominantBaseline="middle"
                className="fill-ink"
              >
                {isHidden
                  ? "?"
                  : n.lines.map((line, i) => (
                      <tspan key={i} x={n.x + n.w / 2} dy={i === 0 ? 0 : 14}>
                        {line}
                      </tspan>
                    ))}
              </text>
            </g>
          );
        })}
      </svg>
      {current ? (
        <p className="rounded-xl bg-paper p-3 text-sm" data-testid="diagram-explanation">
          <span className="font-medium">{current.label}: </span>
          {current.explanation}
        </p>
      ) : (
        !hidden && <p className="text-xs text-muted">Tap a box to see what it does.</p>
      )}
    </figure>
  );
}
